"""Keep the model trial reproducible without another inference or held-out execution."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from replay_model_proposal import AUDIT, TRIAL, replay


class ModelProposalTests(unittest.TestCase):
    def test_rejection_replays_through_the_last_viewer_event(self):
        archived = json.loads((TRIAL / "trace.json").read_bytes())
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(replay(Path(directory) / "memory.db"), archived)
        self.assertEqual(archived["events"][-1]["state"], "rejected")
        self.assertEqual(archived["evaluated_pairs"], 0)
        html = (AUDIT / "AAMS-Memory-in-Motion.html").read_text(encoding="utf-8")
        marker = '<script id="model-events" type="application/json">'
        embedded = html.split(marker, 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(embedded), archived["events"])
