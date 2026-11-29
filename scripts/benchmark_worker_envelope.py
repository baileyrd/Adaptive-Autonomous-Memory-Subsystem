"""ADR-0012's offline, Linux-only process and fallback comparison."""

import argparse
import json
import math
import os
import platform
import resource
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns, process_time_ns, sleep, thread_time_ns

from benchmark_onnx_cpu import groups_for
from evaluate_heldout import audit_packet, opened
from evaluate_semantic import seed, timestamp
from fusion import InvalidRun, fusion_arm
from memory_probe import build
from offline_experiment import TOP_K

from aams.recall import CognitiveMemory, CognitiveNeed
from aams.representations import DeterministicFixtureProvider
from aams.retrieval_routing import RetrievalMode
from aams.storage import AccessContext, SQLiteMemoryStore

ROOT = Path(__file__).resolve()
ROUTES = ("guarded", "fusion")
REPEATS = 20
WINDOW_NS = 5_000_000_000
IDLE_NS = 1_000_000_000
TIMEOUT = 5
MIB = 1024 * 1024
ENTRY_NS = int(os.environ.get("AAMS_ENVELOPE_ENTRY_NS", "0"))


def exec_peak_kib():
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1])
    raise OSError("Linux process RSS high water unavailable")


def provider_for(route, model):
    if route == "guarded":
        return DeterministicFixtureProvider(), None
    return opened("potion-base-8m", model)


def encode_line(stream, payload):
    stream.write(json.dumps(payload, allow_nan=False).encode() + b"\n")
    stream.flush()


def decode_line(stream):
    line = stream.readline(65537)
    if not line.endswith(b"\n"):
        raise OSError("Worker closed the socket or exceeded its frame limit")
    return json.loads(line)


def worker(route, model, fd):
    load_start = perf_counter_ns()
    provider, _ = provider_for(route, model)
    with socket.socket(fileno=fd) as connection, connection.makefile("rwb") as pipe:
        encode_line(
            pipe,
            dict(
                spec=asdict(provider.spec),
                load_ns=perf_counter_ns() - load_start,
                entry_ns=ENTRY_NS,
                cpu_ns=process_time_ns(),
            ),
        )
        while True:
            try:
                request = decode_line(pipe)
            except OSError:
                return
            if request.get("hold"):
                encode_line(pipe, {"entered": True})
                # The controller terminates this in-flight request at a known point.
                decode_line(pipe)
            vector = provider.encode(request["query"])
            encode_line(
                pipe,
                dict(
                    vector=vector,
                    cpu_ns=process_time_ns(),
                    peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                ),
            )


class WorkerUnavailable(RuntimeError):
    pass


class Worker:
    def __init__(self, route, model, spec, live, mode, samples):
        self.route, self.model, self.spec = route, model, spec
        self.live, self.mode, self.samples = live, mode, samples
        self.process = self.socket = self.pipe = None
        self.lock = threading.Lock()
        self.entered = threading.Event()
        self.hold = self.offline = False
        self.cpu_ns = self.peak_kib = self.last_used = 0
        self.startup = None

    def start(self):
        started = perf_counter_ns()
        connection, remote = socket.socketpair()
        self.socket = connection
        connection.settimeout(TIMEOUT)
        self.pipe = connection.makefile("rwb")
        command = [
            sys.executable,
            "-c",
            "import os,runpy,sys,time; "
            "os.environ['AAMS_ENVELOPE_ENTRY_NS']=str(time.perf_counter_ns()); "
            "sys.path.insert(0,os.path.dirname(sys.argv[1])); "
            "sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')",
            str(ROOT),
            "--worker",
            str(remote.fileno()),
            "--route",
            self.route,
            "--model",
            str(self.model),
        ]
        try:
            with remote:
                self.process = subprocess.Popen(command, pass_fds=(remote.fileno(),))
            self.live.add(self.process.pid)
            ready = decode_line(self.pipe)
            if ready["spec"] != asdict(self.spec):
                raise ValueError("Worker representation changed")
        except (OSError, ValueError) as error:
            self.close()
            raise WorkerUnavailable("Worker failed readiness") from error
        self.startup = dict(
            pid=self.process.pid,
            spawn_ns=ready["entry_ns"] - started,
            load_ns=ready["load_ns"],
            ready_ns=perf_counter_ns(),
            start_ns=started,
            load_cpu_ns=ready["cpu_ns"],
        )

    def encode(self, text):
        with self.lock:
            if self.offline:
                raise WorkerUnavailable("Worker unavailable at dispatch")
            if self.mode == "on-demand" and self.last_used:
                if perf_counter_ns() - self.last_used >= IDLE_NS:
                    self.close()
            if self.process is None:
                self.start()
            try:
                encode_line(self.pipe, dict(query=text, hold=self.hold))
                reply = decode_line(self.pipe)
                if reply.get("entered"):
                    self.entered.set()
                    reply = decode_line(self.pipe)
                vector = reply["vector"]
                if len(vector) != self.spec.dimensions or not all(map(math.isfinite, vector)):
                    raise ValueError("Invalid worker vector")
                self.cpu_ns, self.peak_kib = reply["cpu_ns"], reply["peak_kib"]
            except (OSError, ValueError, KeyError) as error:
                raise WorkerUnavailable("Worker failed an in-flight exchange") from error
            self.last_used = perf_counter_ns()
            return tuple(vector)

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
            try:
                self.process.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.samples.append(
                dict(self.startup or {}, cpu_ns=self.cpu_ns, peak_kib=self.peak_kib)
            )
            self.live.discard(self.process.pid)
        if self.pipe is not None:
            self.pipe.close()
        if self.socket is not None:
            self.socket.close()
        self.process = self.pipe = self.socket = None
        self.startup = None
        self.last_used = self.cpu_ns = self.peak_kib = 0


class MemorySampler:
    def __init__(self, live):
        self.live, self.rows = live, []
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run)

    def sample(self):
        start = perf_counter_ns()
        pids = [os.getpid(), *sorted(self.live.copy())]
        rss = {}
        for pid in pids:
            try:
                pages = int(Path(f"/proc/{pid}/statm").read_text().split()[1])
                rss[str(pid)] = pages * os.sysconf("SC_PAGE_SIZE") // 1024
            except (FileNotFoundError, ProcessLookupError, IndexError):
                continue
        self.rows.append([start, perf_counter_ns() - start, rss])

    def run(self):
        while not self.stop.wait(0.01):
            self.sample()

    def __enter__(self):
        self.sample()
        self.thread.start()
        return self

    def __exit__(self, *_):
        self.stop.set()
        self.thread.join()
        self.sample()


def requests(groups):
    return [
        (
            AccessContext("fixture", group["domain"]),
            CognitiveNeed(
                task["query"],
                max_items=TOP_K,
                recorded_as_of=timestamp(task["day"]),
                effective_at=timestamp(task["day"]),
            ),
        )
        for group in groups
        for task in group["tasks"]
    ]


def packet_for(memory, route, provider, access, need):
    if route == "fusion":
        try:
            packet = fusion_arm(memory, provider, access, need, TOP_K)
        except InvalidRun as error:
            if not isinstance(error.__cause__, WorkerUnavailable):
                raise
            return memory.recall(access, need), "worker_unavailable"
    else:
        packet = memory.recall(access, need, provider=provider, requested_mode=RetrievalMode.HYBRID)
    status = packet["retrieval"]["status"]
    if status in ("fresh", "no_match"):
        return packet, None
    return memory.recall(access, need), status


def validate(groups, workload, packets, route):
    for (access, need), packet in zip(workload, packets, strict=True):
        group = next(group for group in groups if group["domain"] == access.scope)
        visible = {}
        for identifier, scope, day, content, origin in group["records"]:
            stamp = timestamp(day).replace("Z", ".000000+00:00")
            if scope == access.scope and stamp <= min(need.recorded_as_of, need.effective_at):
                visible[identifier] = dict(
                    digest="sha256:" + sha256(content.encode()).hexdigest(),
                    source_actor="station-" + origin,
                    source_locator="fixture:" + origin,
                    producer="collector",
                    recorded_at=stamp,
                    observed_at=stamp,
                )
        audit_packet(packet, visible, require_native_provenance=route == "guarded")


def prepare_database(args, groups):
    provider, recipe = provider_for(args.route, args.model)
    store = SQLiteMemoryStore(args.db)
    started = perf_counter_ns()
    build(store, groups, provider)
    build_ns = perf_counter_ns() - started
    with closing(sqlite3.connect(args.db)) as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
        vector_bytes = db.execute(
            "SELECT sum(length(values_blob)) FROM representation_vector"
        ).fetchone()[0]
        index_bytes = db.execute(
            "SELECT sum(pgsize) FROM dbstat WHERE name IN "
            "(SELECT name FROM sqlite_master WHERE tbl_name LIKE 'representation_%')"
        ).fetchone()[0]
        schema = db.execute(
            "SELECT sql FROM sqlite_master WHERE tbl_name LIKE 'representation_%' ORDER BY name"
        ).fetchall()
    build_peak = exec_peak_kib()
    workload = requests(groups)
    memory = CognitiveMemory(store)
    packets = []
    for access, need in workload:
        packet, fallback = packet_for(memory, args.route, provider, access, need)
        if fallback:
            raise ValueError(f"Unexpected fallback in reference: {fallback}")
        packets.append(packet)
    validate(groups, workload, packets, args.route)
    return dict(
        spec=asdict(provider.spec),
        recipe=recipe,
        database_bytes=args.db.stat().st_size,
        index_bytes=index_bytes,
        vector_bytes=vector_bytes,
        index_schema_sha256=sha256(json.dumps(schema).encode()).hexdigest(),
        build_peak_kib=build_peak,
        build_ns=build_ns,
        packets=packets,
        sqlite=sqlite3.sqlite_version,
    )


def run_cell(args, groups, reference):
    from aams.representations import RepresentationSpec

    store = SQLiteMemoryStore(args.db)
    workload = requests(groups)
    spec = RepresentationSpec(**reference["spec"])
    live, lifetimes = set(), []
    mode, count = args.cell.split(":")
    count = int(count)
    local = DeterministicFixtureProvider()
    workers = [Worker(args.route, args.model, spec, live, mode, lifetimes) for _ in range(count)]
    lanes = [CognitiveMemory(store), CognitiveMemory(store)]
    rows, failures = [], []
    phase = None
    warm_at = None

    def dispatch(lane, index, began=None):
        access, need = workload[index]
        chosen = workers[lane % count] if workers else local
        began = perf_counter_ns() if began is None else began
        cpu = thread_time_ns()
        try:
            if phase == "cold" and mode == "on-demand":
                chosen.start()
            packet, reason = packet_for(lanes[lane], args.route, chosen, access, need)
        except Exception as error:
            return dict(request=index, lane=lane, error=repr(error))
        ended = perf_counter_ns()
        result = dict(
            request=index,
            lane=lane,
            total_ns=ended - began,
            host_thread_cpu_ns=thread_time_ns() - cpu,
        )
        if reason or packet != reference["packets"][index]:
            return dict(result, error=reason or "Packet differs from reference", packet=packet)
        if phase == "cold":
            ready = chosen.startup
            if ready is not None:
                result.update(
                    pid=ready["pid"],
                    spawn_ns=ready["spawn_ns"],
                    load_ns=ready["load_ns"],
                    post_load_ns=ended - ready["ready_ns"],
                    worker_cpu_ns=chosen.cpu_ns,
                )
        return result

    def wave(pool, indices, began=None):
        futures = [pool.submit(dispatch, lane, index, began) for lane, index in enumerate(indices)]
        batch = [future.result() for future in futures]
        rows.extend(dict(row, phase=phase) for row in batch if "error" not in row)
        failures.extend(dict(row, phase=phase) for row in batch if "error" in row)
        if failures:
            raise RuntimeError("Cell stopped after failed wave")

    def new_indices(first, width):
        return [(first + i) % len(workload) for i in range(width)]

    with ThreadPoolExecutor(max_workers=2) as pool, MemorySampler(live) as sampler:
        cpu_start = process_time_ns()
        try:
            if workers:
                phase = "cold"
                for repeat in range(REPEATS):
                    start = perf_counter_ns()
                    if mode == "resident":
                        list(pool.map(Worker.start, workers))
                    wave(pool, new_indices(repeat * count, count), start)
                    for instance in workers:
                        instance.close()
            phase = "prime"
            if mode == "resident":
                list(pool.map(Worker.start, workers))
            wave(pool, [0, 1])
            phase = "warm"
            warm_at, warm_cpu_at = perf_counter_ns(), process_time_ns()
            worker_cpu_at = sum(instance.cpu_ns for instance in workers)
            n = 0
            while perf_counter_ns() - warm_at < WINDOW_NS:
                wave(pool, new_indices(n, 2))
                n += 2
            warm_ns = perf_counter_ns() - warm_at
            warm_host_cpu_ns = process_time_ns() - warm_cpu_at
            warm_worker_cpu_ns = sum(instance.cpu_ns for instance in workers) - worker_cpu_at
        except (RuntimeError, OSError, ValueError) as error:
            if not failures:
                failures.append(dict(phase=phase, error=repr(error)))
            warm_ns = perf_counter_ns() - warm_at if warm_at is not None else None
            warm_host_cpu_ns = warm_worker_cpu_ns = None
        finally:
            for instance in workers:
                instance.close()
    return dict(
        requests=rows,
        failures=failures,
        memory=sampler.rows,
        host_pid=os.getpid(),
        host_cpu_ns=process_time_ns() - cpu_start,
        workers=lifetimes,
        warm_start_ns=warm_at,
        warm_ns=warm_ns,
        warm_host_cpu_ns=warm_host_cpu_ns,
        warm_worker_cpu_ns=warm_worker_cpu_ns,
        reopened_host_peak_kib=exec_peak_kib(),
    )


def lifecycle(args, groups, reference):
    from aams.representations import RepresentationSpec

    store = SQLiteMemoryStore(args.db)
    memory = CognitiveMemory(store)
    access, need = requests(groups)[0]
    foreign = AccessContext("fixture", "unrelated")
    spec = RepresentationSpec(**reference["spec"])
    instance = Worker(args.route, args.model, spec, set(), "on-demand", [])
    checks = {}

    def require_fallback(observed):
        packet, reason = observed
        assert reason and packet == memory.recall(access, need)
        validate(groups, [(access, need)], [packet], "guarded")
        return dict(reason=reason, packet=packet, request_failed=False, dropped=0)

    try:
        before = packet_for(memory, args.route, instance, access, need)
        pid = instance.process.pid
        sleep(1.05)
        after = packet_for(memory, args.route, instance, access, need)
        assert before == after == (reference["packets"][0], None) and instance.process.pid != pid
        checks["idle_expiry"] = dict(
            first_pid=pid, second_pid=instance.process.pid, packet=after[0]
        )
        instance.hold = True
        with ThreadPoolExecutor(max_workers=1) as pool:
            request = pool.submit(packet_for, memory, args.route, instance, access, need)
            if not instance.entered.wait(TIMEOUT):
                raise ValueError("Worker did not acknowledge the in-flight request")
            instance.process.terminate()
            checks["in_flight_shutdown"] = require_fallback(request.result(timeout=TIMEOUT + 1))
        instance.close()
        instance.hold = False
        instance.offline = True
        checks["outage"] = require_fallback(packet_for(memory, args.route, instance, access, need))
        instance.offline = False
        seed(store, "worker-staleness-decoy", access.scope, 30, need.query)
        checks["stale"] = require_fallback(packet_for(memory, args.route, instance, access, need))
        assert checks["stale"]["reason"] == "stale" and instance.process is None
        assert checks["outage"]["packet"] == checks["stale"]["packet"]
        checks["foreign_scope"] = memory.recall(foreign, need)
        assert not checks["foreign_scope"]["items"]
    finally:
        instance.close()
    return checks


def warm_rss_peak(cell):
    start = cell["warm_start_ns"]
    end = start + cell["warm_ns"]
    return max(
        (sample for sample in cell["memory"] if start <= sample[0] <= end),
        key=lambda sample: sum(sample[2].values()),
    )


def save_result(path, result):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(result, separators=(",", ":")) + "\n")
    temporary.replace(path)


def collect_child(command, destination, key):
    completed = subprocess.run(command, text=True, stdout=subprocess.PIPE, timeout=180, check=False)
    if completed.stdout.strip():
        destination[key] = json.loads(completed.stdout)
    completed.check_returncode()
    if key not in destination:
        raise ValueError("Benchmark child returned no measurement")


def run(args):
    cgroup_limit = Path("/sys/fs/cgroup/memory.max")
    result = dict(
        source_sha=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        platform=platform.platform(),
        python=platform.python_version(),
        cpus=sorted(os.sched_getaffinity(0)),
        cpu_model=Path("/proc/cpuinfo")
        .read_text()
        .split("model name", 1)[-1]
        .splitlines()[0]
        .strip(),
        cgroup_memory_max=cgroup_limit.read_text().strip() if cgroup_limit.is_file() else None,
        address_space_limit=2 * 1024 * MIB,
        partitions={},
        status="incomplete",
    )
    try:
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            for partition, dataset in (("dev", args.dev), ("train", args.train)):
                group_file = root / f"{partition}.json"
                groups = groups_for(dataset, partition)
                group_file.write_text(json.dumps(groups))
                info = dict(
                    corpus_sha256=sha256(dataset.read_bytes()).hexdigest(),
                    workload_sha256=sha256(group_file.read_bytes()).hexdigest(),
                    requests=[
                        dict(
                            scope=a.scope,
                            query=n.query,
                            recorded_as_of=n.recorded_as_of,
                            effective_at=n.effective_at,
                        )
                        for a, n in requests(groups)
                    ],
                    routes={},
                )
                result["partitions"][partition] = info
                for route in ROUTES:
                    db = root / f"{partition}-{route}.db"
                    reference = db.with_suffix(".json")
                    command = [
                        sys.executable,
                        str(ROOT),
                        "--route",
                        route,
                        "--db",
                        str(db),
                        "--model",
                        str(args.model),
                        "--groups",
                        str(group_file),
                        "--reference",
                        str(reference),
                    ]

                    def invoke(mode, destination, key):
                        collect_child(command + ["--child", mode], destination, key)
                        save_result(args.output, result)

                    report = dict(cells={})
                    info["routes"][route] = report
                    invoke("build", report, "reference")
                    if args.build_only:
                        continue
                    for mode in ("resident:1", "resident:2", "on-demand:1", "on-demand:2"):
                        invoke(mode, report["cells"], mode)
                    if route == "guarded":
                        invoke("local:0", report["cells"], "local:0")
                    invoke("lifecycle", report, "lifecycle")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        result["blocker"] = str(error)
        print(f"Worker benchmark incomplete: {error}", file=sys.stderr)
    else:
        result["status"] = "complete"
    finally:
        save_result(args.output, result)
    return int(result["status"] != "complete")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("dev", "train", "model", "output", "db", "groups", "reference"):
        parser.add_argument(f"--{option}", type=Path)
    parser.add_argument("--build-only", action="store_true", help="Measure isolated build only")
    parser.add_argument("--worker", type=int)
    parser.add_argument("--child")
    parser.add_argument("--route", choices=ROUTES)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 * MIB, 2 * 1024 * MIB))
    if args.worker is not None:
        worker(args.route, args.model, args.worker)
        return
    if args.child is None:
        cpus = sorted(os.sched_getaffinity(0))[:2]
        os.sched_setaffinity(0, cpus)
        return run(args)
    groups = json.loads(args.groups.read_text())
    if args.child == "build":
        result = prepare_database(args, groups)
        args.reference.write_text(json.dumps(result))
    else:
        reference = json.loads(args.reference.read_text())
        if args.child == "lifecycle":
            result = lifecycle(args, groups, reference)
        else:
            args.cell = args.child
            result = run_cell(args, groups, reference)
    print(json.dumps(result))
    return int(bool(result.get("failures")))


if __name__ == "__main__":
    raise SystemExit(main())
