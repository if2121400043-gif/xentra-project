import unittest

from run_office import (
    _escape_text_with_breath_breaks,
    _scene_timing_from_boundaries,
)


class SceneTimingTests(unittest.TestCase):
    def test_uses_azure_word_offsets_for_contiguous_scene_and_word_timings(self):
        scenes = [
            {"voiceover_text": "Coba gelitik"},
            {"voiceover_text": "sekarang"},
        ]
        boundary_ticks = [0, 10_000_000, 20_000_000]

        timings = _scene_timing_from_boundaries(
            scenes,
            boundary_ticks,
            total_frames=90,
            fps=30,
        )

        self.assertEqual(timings[0][0:2], (0, 60))
        self.assertEqual(timings[0][2], [
            {"word": "Coba", "start_frame": 0, "end_frame": 30},
            {"word": "gelitik", "start_frame": 30, "end_frame": 60},
        ])
        self.assertEqual(timings[1][0:2], (60, 30))
        self.assertEqual(timings[1][2], [
            {"word": "sekarang", "start_frame": 0, "end_frame": 30},
        ])

    def test_rejects_timestamp_count_that_does_not_match_script(self):
        with self.assertRaisesRegex(ValueError, "match the ordered script word count"):
            _scene_timing_from_boundaries(
                [{"voiceover_text": "Satu dua"}],
                [0],
                total_frames=30,
                fps=30,
            )


class SsmlFormattingTests(unittest.TestCase):
    def test_escapes_text_and_adds_breaths_after_sentence_endings(self):
        formatted = _escape_text_with_breath_breaks(
            "Halo & teman. Benar? Ya..."
        )

        self.assertEqual(
            formatted,
            'Halo &amp; teman.<break time="300ms"/> Benar?'
            '<break time="300ms"/> Ya...<break time="300ms"/>',
        )

    def test_adds_breath_after_clause_comma(self):
        self.assertEqual(
            _escape_text_with_breath_breaks("Satu, dua"),
            'Satu,<break time="300ms"/> dua',
        )


if __name__ == "__main__":
    unittest.main()
