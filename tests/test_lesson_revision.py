"""The published offline replay must follow from a fresh, disposable ledger."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from evaluate_lesson_revision import AUDIT, evaluate


class LessonRevisionTests(unittest.TestCase):
    def test_viewer_embeds_the_recorded_events(self):
        replay = json.loads((AUDIT / "lesson-revision-replay.json").read_bytes())
        html = (AUDIT / "AAMS-Memory-in-Motion.html").read_text(encoding="utf-8")
        marker = '<script id="revision-events" type="application/json">'
        events = html.split(marker, 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(events), replay["events"])

    def test_reproduce_recorded_revision(self):
        archive = (AUDIT / "lesson-revision-replay.json").read_text()
        with tempfile.TemporaryDirectory() as directory:
            observed = evaluate(Path(directory) / "memory.db")
        self.assertEqual(json.dumps(observed, indent=2, sort_keys=True) + "\n", archive)
