"""Regression coverage for both historical and current memory files."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "memory-pipeline"))
import memory_search as search
import doctor


class ReaderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "_runtime/candidates").mkdir(parents=True)
        (self.root / "_runtime/events").mkdir()

    def test_yaml_styles_rejection_and_multiline(self):
        directory = self.root / "_runtime/candidates"
        (directory / "old.yaml").write_text("candidates:\n  - id: original\n    status: rejected\n    proposed_change: secretariat\n")
        (directory / "new.yaml").write_text(
            "candidates:\n- status: approved\n  id: new\n  proposed_change: |\n"
            "    first: secretariat\n    second # retained\n  confidence: 0.7\n")
        rows = search.collect_records(self.root, "candidates")
        self.assertEqual(len(rows), 2)
        hits = search.score_keyword_candidates(rows, ["secretariat"], False)
        self.assertEqual([x.id for x in hits], ["new"])
        self.assertIn("second # retained", hits[0].text)
        self.assertEqual(hits[0].confidence, 0.7)

    def test_malformed_yaml_does_not_echo_content(self):
        f = self.root / "_runtime/candidates/broken.yaml"
        f.write_text("candidates: [private-example")
        with self.assertRaisesRegex(ValueError, "^Invalid candidate data in broken.yaml$"):
            search.parse_candidate_file(f, self.root)

    def test_repeatable_unique_ids_and_telemetry_filter(self):
        events = [{"type": t} for t in search.TELEMETRY_TYPES]
        events += [{"summary": "repeat"}] * 3 + [{"id": "original", "summary": "other"}]
        f = self.root / "_runtime/events/2026-01-01.ndjson"
        f.write_text("\n".join(map(json.dumps, events)))
        (self.root / "doc.md").write_text("# Same\nalpha\n# Same\nbeta\n")
        ids = [r.id for r in search.collect_records(self.root, "all")]
        self.assertIn("original", ids)
        self.assertTrue(all(ids))
        self.assertEqual(len(set(ids)), 6)
        self.assertEqual(ids, [r.id for r in search.collect_records(self.root, "all")])

    def test_explicit_hybrid_cannot_silently_fall_back(self):
        with patch.object(search, "semantic_backend_available", return_value=False), \
             patch.object(sys, "argv", ["search", "--mode", "hybrid", "--query", "demo", "--json"]):
            with self.assertRaisesRegex(SystemExit, "unavailable"):
                search.main()

    def test_yaml_dependency_check(self):
        self.assertEqual(doctor.check_pipeline_dependencies().status, doctor.OK)
        with patch.dict(sys.modules, {"yaml": None}):
            self.assertEqual(doctor.check_pipeline_dependencies().status, doctor.FAIL)
