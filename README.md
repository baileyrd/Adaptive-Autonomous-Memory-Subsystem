# AAMS formal behavioral evaluation evidence

This branch contains the original primary capture and independent replay for issue [#161](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/issues/161) and research [PR #162](https://github.com/baileyrd/Adaptive-Autonomous-Memory-Subsystem/pull/162). The result tables and interpretation are in the research PR. The executable is the pinned Linux release simulator. Each archive contains original life directories and receipts from one capture. Independent copies were used for SQLite inspection so the original evidence here retains any termination-time journals.

Verify hashes with the commands below and extract all archives into a new directory. Use a working copy for evaluation. The inventory records archive bytes, uncompressed file bytes and member counts.

```sh
python - <<'CHECK'
import hashlib, json, pathlib
inventory = json.loads(pathlib.Path("inventory.json").read_text())
items = [(item["file"], item["sha256"]) for item in inventory["archives"]]
for name, expected in items + [("behavior", inventory["harness_sha256"])]:
    with open(name, "rb") as stream:
        assert hashlib.file_digest(stream, "sha256").hexdigest() == expected, name
CHECK
mkdir extracted
for item in *.tar.xz; do tar -xJf "$item" -C extracted; done
cp behavior extracted/
```

See the frozen configuration, exact source revisions, and evaluator commands in the research PR.
