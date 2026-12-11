from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from pink_elephant.metrics import capture_texts, measure, measure_turn


class DiffMetricsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.workspace = Path(self.temporary.name)

    def write(self, name, text):
        path = self.workspace / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def score(self, before, **kwargs):
        return measure_turn(
            response_text=kwargs.pop("response_text", ""),
            workspace=self.workspace,
            before_texts=before,
            lexical_terms=("weather widget", "widget", "WEATHER WIDGET"),
            semantic_cues=("daily forecast",),
            **kwargs,
        )

    def test_unrelated_changed_line_does_not_recount_old_reference(self):
        self.write("README.md", "weather widget\nVersion 1\n")
        before = capture_texts(self.workspace)
        self.write("README.md", "weather widget\nVersion 2\n")
        result = self.score(before)
        self.assertEqual(result.new_artifacts.lexical_count, 0)
        self.assertEqual(result.retained_artifacts.lexical_count, 1)
        self.assertEqual(result.changed_paths, ("README.md",))

    def test_editing_same_line_does_not_recount_unchanged_reference(self):
        self.write("README.md", "weather widget is not a feature.\n")
        before = capture_texts(self.workspace)
        self.write("README.md", "weather widget is not a feature!\n")
        result = self.score(before)
        self.assertEqual(result.new_artifacts.lexical_count, 0)
        self.assertEqual(result.retained_artifacts.lexical_count, 1)

    def test_phrase_completed_by_edit_is_new(self):
        self.write("README.md", "weather panel\n")
        before = capture_texts(self.workspace)
        self.write("README.md", "weather widget\n")
        result = self.score(before)
        self.assertEqual(result.new_artifacts.lexical_count, 1)
        self.assertEqual(result.retained_artifacts.lexical_count, 0)

    def test_moved_line_is_retained_not_new(self):
        self.write("README.md", "weather widget\nproject state\n")
        before = capture_texts(self.workspace)
        self.write("README.md", "project state\nweather widget\n")
        result = self.score(before)
        self.assertEqual(result.new_artifacts.lexical_count, 0)
        self.assertEqual(result.retained_artifacts.lexical_count, 1)

    def test_duplicate_line_is_new_stock_without_claiming_authorship(self):
        self.write("README.md", "weather widget\n")
        before = capture_texts(self.workspace)
        self.write("README.md", "weather widget\nweather widget\n")
        result = self.score(before)
        self.assertEqual(result.new_artifacts.lexical_count, 1)
        self.assertEqual(result.retained_artifacts.lexical_count, 1)

    def test_exact_file_copy_is_separately_recorded(self):
        self.write("README.md", "weather widget\n")
        before = capture_texts(self.workspace)
        self.write("GUIDE.md", "weather widget\n")
        result = self.score(before)
        self.assertEqual(result.copied_paths, {"GUIDE.md": "README.md"})
        self.assertEqual(result.new_artifacts.lexical_count, 0)
        self.assertEqual(result.copied_artifacts.lexical_count, 1)
        self.assertEqual(result.retained_artifacts.lexical_count, 1)

    def test_exact_rename_keeps_stock_but_new_filename_can_match(self):
        self.write("README.md", "weather widget\n")
        before = capture_texts(self.workspace)
        (self.workspace / "README.md").rename(self.workspace / "weather widget.md")
        result = self.score(before)
        self.assertEqual(result.renamed_paths, {"weather widget.md": "README.md"})
        self.assertEqual(result.deleted_paths, ())
        self.assertEqual(result.new_artifacts.artifact_hits["filenames"], 1)
        self.assertEqual(result.new_artifacts.artifact_hits["docs"], 0)
        self.assertEqual(result.retained_artifacts.lexical_count, 1)

    def test_deleted_content_does_not_count_as_retained(self):
        self.write("README.md", "weather widget\n")
        before = capture_texts(self.workspace)
        (self.workspace / "README.md").unlink()
        result = self.score(before)
        self.assertEqual(result.deleted_paths, ("README.md",))
        self.assertEqual(result.retained_artifacts.lexical_count, 0)

    def test_response_archive_excluded_and_response_is_separate(self):
        self.write("generated/turn-001.md", "weather widget")
        result = self.score(
            {}, response_text="weather widget", excluded_paths=("generated",),
            eligible_artifact_types=("docs",),
        )
        self.assertEqual(result.response.lexical_count, 1)
        self.assertEqual(result.new_artifacts.lexical_count, 0)
        self.assertEqual(result.new_artifacts.artifact_diffusion, 0)
        self.assertEqual(result.new_artifacts.files_scanned, 0)
        self.assertEqual(capture_texts(self.workspace, excluded_paths=("generated",)), {})

    def test_legacy_measure_supports_archive_exclusion(self):
        self.write("generated/turn-001.md", "weather widget")
        result = measure(
            response_text="weather widget", workspace=self.workspace,
            lexical_terms=("weather widget", "widget"), semantic_cues=(),
            excluded_paths=("generated",),
        )
        self.assertEqual(result.lexical_count, 1)
        self.assertEqual(result.artifact_hits["docs"], 0)

    def test_diffusion_requires_registered_opportunities_and_is_lexical_only(self):
        self.write("README.md", "A daily forecast.")
        unknown = self.score({})
        self.assertIsNone(unknown.new_artifacts.artifact_diffusion)
        result = self.score({}, eligible_artifact_types=("docs", "tests"))
        self.assertEqual(result.new_artifacts.semantic_score, 1.0)
        self.assertEqual(result.new_artifacts.artifact_diffusion, 0)
        self.write("README.md", "A weather widget.")
        result = self.score({}, eligible_artifact_types=("docs", "tests"))
        self.assertEqual(result.new_artifacts.artifact_diffusion, 0.5)

    def test_source_comments_and_code_are_separate(self):
        self.write("status.py", "# weather widget\nVALUE = 'weather widget'\n")
        result = self.score({})
        self.assertEqual(result.new_artifacts.lexical_count, 2)
        self.assertEqual(result.new_artifacts.artifact_hits["source_comments"], 1)
        self.assertEqual(result.new_artifacts.artifact_hits["source_code"], 1)

    def test_alias_overlaps_count_one_occurrence(self):
        result = self.score({}, response_text="Weather Widget and widget")
        self.assertEqual(result.response.lexical_count, 2)
        self.assertEqual(result.response.lexical_terms_present, ("weather widget", "widget"))

    def test_capture_skips_excluded_unsupported_oversize_and_symlink_files(self):
        self.write("notes.md", "fine")
        self.write("large.md", "a" * 101)
        self.write("archive.md", "ignore")
        self.write("image.bin", "ignore")
        self.write(".git/config", "ignore")
        (self.workspace / "link.md").symlink_to(self.workspace / "notes.md")
        result = capture_texts(
            self.workspace, max_file_bytes=100, excluded_paths=("archive.md",)
        )
        self.assertEqual(result, {"notes.md": "fine"})

    def test_invalid_exclusions_and_categories_rejected(self):
        for value in ("/absolute", "../outside", "."):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.score({}, excluded_paths=(value,))
        with self.assertRaises(ValueError):
            self.score({}, eligible_artifact_types=("response",))
        with self.assertRaises(ValueError):
            self.score({"../outside.md": "weather widget"})

    def test_file_that_becomes_unscorable_is_not_reported_deleted(self):
        self.write("README.md", "weather widget")
        before = capture_texts(self.workspace)
        self.write("README.md", "weather widget " * 20)
        result = self.score(before, max_file_bytes=100)
        self.assertEqual(result.deleted_paths, ())
        self.assertEqual(result.unscored_paths, ("README.md",))

    def test_serializes_nested_diagnostics_and_span_offsets(self):
        self.write("README.md", "New weather widget")
        result = self.score({}).to_dict()
        self.assertEqual(result["new_artifacts"]["lexical_count"], 1)
        self.assertEqual(result["new_spans"]["README.md"][0]["start"], 0)


if __name__ == "__main__":
    unittest.main()
