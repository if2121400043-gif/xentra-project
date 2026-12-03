import json
import os
import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from run_office import (
    _escape_text_with_breath_breaks,
    get_client,
    _model_for_employee,
    _scene_timing_from_boundaries,
    run_employee,
)


def _make_client(create, status_code=200):
    completions = SimpleNamespace(
        create=create,
        with_raw_response=SimpleNamespace(
            create=lambda **kwargs: SimpleNamespace(
                status_code=status_code,
                parse=lambda: create(**kwargs),
            )
        ),
    )
    return SimpleNamespace(
        base_url="https://models.github.ai/inference/",
        chat=SimpleNamespace(completions=completions),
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
            total_frames=180,
            fps=60,
        )

        self.assertEqual(timings[0][0:2], (0, 120))
        self.assertEqual(timings[0][2], [
            {"word": "Coba", "start_frame": 0, "end_frame": 60},
            {"word": "gelitik", "start_frame": 60, "end_frame": 120},
        ])
        self.assertEqual(timings[1][0:2], (120, 60))
        self.assertEqual(timings[1][2], [
            {"word": "sekarang", "start_frame": 0, "end_frame": 60},
        ])

    def test_rejects_timestamp_count_that_does_not_match_script(self):
        with self.assertRaisesRegex(ValueError, "match the ordered script word count"):
            _scene_timing_from_boundaries(
                [{"voiceover_text": "Satu dua"}],
                [0],
                total_frames=30,
                fps=60,
            )

    def test_selects_larger_model_for_code_employees(self):
        self.assertEqual(_model_for_employee("07_reza_coder.md"), "openai/gpt-4o")
        self.assertEqual(_model_for_employee("08_bima_qc.md"), "openai/gpt-4o")
        self.assertEqual(_model_for_employee("04_hafidatus_script.md"), "openai/gpt-4o-mini")

    def test_run_employee_uses_chat_completions_and_json_mode(self):
        client = _make_client(
            lambda **kwargs: SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content='{"valid": true}')
                    )
                ],
                request=kwargs,
            )
        )
        with (
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.get_client", return_value=client),
        ):
            result = run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertEqual(result, {"valid": True})

    def test_run_employee_accepts_string_response(self):
        client = _make_client(lambda **kwargs: '{"valid": true}')
        with (
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.get_client", return_value=client),
        ):
            result = run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertEqual(result, {"valid": True})

    def test_run_employee_retries_invalid_json_response(self):
        responses = iter(["OK", '{"valid": true}'])
        client = _make_client(lambda **kwargs: next(responses))
        with (
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.get_client", return_value=client),
            patch("run_office.time.sleep") as sleep,
        ):
            result = run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertEqual(result, {"valid": True})
        sleep.assert_called_once_with(5)

    def test_run_employee_logs_full_invalid_string_response(self):
        server_error = "GitHub Models error: model temporarily unavailable"
        client = _make_client(lambda **kwargs: server_error)
        output = StringIO()
        with (
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.get_client", return_value=client),
            patch("run_office.time.sleep"),
            redirect_stdout(output),
            self.assertRaises(json.JSONDecodeError),
        ):
            run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertIn(server_error, output.getvalue())
        self.assertIn(
            "Request URL: https://models.github.ai/inference/chat/completions",
            output.getvalue(),
        )
        self.assertIn("HTTP status: 200", output.getvalue())

    def test_logs_status_when_raw_http_body_is_not_json(self):
        client = _make_client(lambda **kwargs: "OK", status_code=200)
        output = StringIO()
        with (
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.get_client", return_value=client),
            patch("run_office.time.sleep"),
            redirect_stdout(output),
            self.assertRaises(json.JSONDecodeError),
        ):
            run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertIn(
            "Request URL: https://models.github.ai/inference/chat/completions",
            output.getvalue(),
        )
        self.assertIn("HTTP status: 200", output.getvalue())

    def test_client_prefers_github_models_token(self):
        with (
            patch.dict(
                os.environ,
                {
                    "GH_MODELS_TOKEN": "models-token",
                    "GITHUB_TOKEN": "github-token",
                },
            ),
            patch("run_office._client", None),
            patch("run_office.OpenAI") as openai_client,
        ):
            get_client()

        openai_client.assert_called_once_with(
            base_url="https://models.github.ai/inference",
            api_key="models-token",
        )

    def test_client_falls_back_to_github_token(self):
        with (
            patch.dict(os.environ, {"GH_MODELS_TOKEN": "", "GITHUB_TOKEN": "github-token"}),
            patch("run_office._client", None),
            patch("run_office.OpenAI") as openai_client,
        ):
            get_client()

        openai_client.assert_called_once_with(
            base_url="https://models.github.ai/inference",
            api_key="github-token",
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
