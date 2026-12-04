import json
import io
import math
import os
import tempfile
import urllib.error
import unittest
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest.mock import Mock, mock_open, patch

from run_office import (
    REMOTION_DIR,
    _build_hafidatus_revision_prompt,
    _compact_dimas_scenes,
    _compact_kevin_context,
    _compact_tara_input,
    _drop_empty_voiceover_scenes,
    _find_missing_voiceover_scene_ids,
    _lint_script,
    _normalize_scene_voiceover_fields,
    _normalize_storyboard,
    _snap_storyboard_to_word_timings,
    _escape_text_with_breath_breaks,
    _generate_voiceover_with_revisions,
    _rate_limit_wait_seconds,
    _sanitize_remotion_tsx,
    _sanitize_remotion_spring_fps,
    _repair_remotion_visual_engine,
    _validate_remotion_visual_engine,
    _sanitize_missing_local_json_imports,
    _sanitize_workspace_public_asset_references,
    _sync_scene_phonetic_texts,
    _sync_remotion_json_assets,
    _scene_timing_from_boundaries,
    _synthesize_tts_file,
    _typecheck_remotion_project,
    generate_scene_voiceovers,
    log_token_source,
    render_final_video,
    run_employee,
)


class _FakeHTTPResponse:
    def __init__(self, body, status=200, headers=None):
        self.body = body.encode("utf-8") if isinstance(body, str) else body
        self.status = status
        self.headers = headers or {"Content-Type": "application/json"}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def getcode(self):
        return self.status

    def read(self):
        return self.body


def _completion_body(content):
    return json.dumps({
        "choices": [{"message": {"content": content}}],
    })


class SceneTimingTests(unittest.TestCase):
    def setUp(self):
        self.employee_calls_patch = patch("run_office._employee_calls_started", 0)
        self.employee_calls_patch.start()
        self.addCleanup(self.employee_calls_patch.stop)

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

    def test_generate_scene_voiceovers_rebuilds_full_script_before_synthesis(self):
        script_data = {
            "full_tts_script": "Stale generated script",
            "scenes": [
                {"voiceover_text": "  Halo dunia!  "},
                {"voiceover_text": ""},
                {"voiceover_text": "Ini fakta."},
            ],
        }

        def stop_after_synchronizing(script, pending_path):
            self.assertEqual(
                script["full_tts_script"],
                "Halo dunia! Ini fakta.",
            )
            raise RuntimeError("stop after verifying synchronization")

        with (
            patch("run_office.os.makedirs"),
            patch("run_office.os.path.exists", return_value=False),
            patch(
                "run_office._synthesize_tts_file",
                side_effect=stop_after_synchronizing,
            ),
            self.assertRaisesRegex(RuntimeError, "stop after verifying"),
        ):
            generate_scene_voiceovers(script_data)

        self.assertEqual(script_data["full_tts_script"], "Halo dunia! Ini fakta.")

    def test_generate_scene_voiceovers_accepts_relaxed_duration_bounds(self):
        script_data = {
            "scenes": [{"scene_id": 1, "voiceover_text": "Halo dunia"}],
        }

        def fake_synthesize(script, pending_path):
            with open(pending_path, "wb") as audio_file:
                audio_file.write(b"mock voiceover")
            return 110.0, [0, 10_000_000]

        with tempfile.TemporaryDirectory() as temp_dir:
            with (
                patch("run_office.REMOTION_DIR", temp_dir),
                patch(
                    "run_office._synthesize_tts_file",
                    side_effect=fake_synthesize,
                ),
            ):
                result = generate_scene_voiceovers(script_data, fps=60)

            root_voiceover = os.path.join(
                temp_dir,
                "public",
                "voiceover.mp3",
            )
            audio_alias = os.path.join(
                temp_dir,
                "public",
                "audio",
                "voiceover.mp3",
            )
            with open(root_voiceover, "rb") as audio_file:
                root_bytes = audio_file.read()
            with open(audio_alias, "rb") as audio_file:
                alias_bytes = audio_file.read()

        self.assertEqual(result["audio_duration_seconds"], 110.0)
        self.assertEqual(result["total_frames"], 6600)
        self.assertEqual(root_bytes, b"mock voiceover")
        self.assertEqual(alias_bytes, root_bytes)

    def test_duration_within_target_does_not_trigger_a_revision(self):
        script_data = {
            "scenes": [{"scene_id": 1, "voiceover_text": "Naskah singkat."}],
        }

        def fake_generate(script, **kwargs):
            script["audio_duration_seconds"] = 110.0
            script["total_frames"] = 6600
            return script

        revise_script = Mock()
        with patch(
            "run_office.generate_scene_voiceovers",
            side_effect=fake_generate,
        ) as generate:
            result = _generate_voiceover_with_revisions(
                script_data,
                revise_script,
                fps=60,
            )

        generate.assert_called_once()
        revise_script.assert_not_called()
        self.assertEqual(result["audio_duration_seconds"], 110.0)

    def test_duration_above_target_revises_and_120_seconds_is_accepted(self):
        script_data = {
            "scenes": [{"scene_id": 1, "voiceover_text": "Naskah awal."}],
        }
        durations = iter((120.01, 120.0))

        def fake_generate(script, **kwargs):
            script["audio_duration_seconds"] = next(durations)
            script["total_frames"] = math.ceil(script["audio_duration_seconds"] * 60)
            return script

        revised_script = {
            "scenes": [{"scene_id": 1, "voiceover_text": "Naskah revisi."}],
        }
        revise_script = Mock(return_value=revised_script)
        with patch(
            "run_office.generate_scene_voiceovers",
            side_effect=fake_generate,
        ):
            result = _generate_voiceover_with_revisions(
                script_data,
                revise_script,
                fps=60,
            )

        revise_script.assert_called_once()
        self.assertEqual(result["audio_duration_seconds"], 120.0)
        self.assertEqual(result["total_frames"], 7200)

    def test_duration_revisions_retry_three_times_until_target(self):
        script_data = {
            "full_tts_script": "Outdated script.",
            "scenes": [{
                "scene_id": 1,
                "voiceover_text": "Naskah awal singkat.",
                "tts_phonetic_text": "Tidak sejajar tokennya",
            }],
        }
        durations = iter((109.0, 109.5, 109.9, 110.0))
        revision_calls = []

        def fake_generate(script, **kwargs):
            self.assertFalse(kwargs["validate_duration"])
            self.assertEqual(
                script["full_tts_script"],
                " ".join(
                    scene["voiceover_text"].strip()
                    for scene in script["scenes"]
                    if scene.get("voiceover_text")
                ),
            )
            for scene in script["scenes"]:
                self.assertEqual(
                    len(scene["tts_phonetic_text"].split()),
                    len(scene["voiceover_text"].split()),
                )
            script["audio_duration_seconds"] = next(durations)
            script["total_frames"] = math.ceil(
                script["audio_duration_seconds"] * 60
            )
            return script

        def revise_script(previous_output, audio_seconds):
            revision_calls.append((previous_output, audio_seconds))
            return {
                "full_tts_script": "Must be rebuilt.",
                "scenes": [{
                    "scene_id": 1,
                    "voiceover_text": f"Revisi {len(revision_calls)} lebih detail.",
                    "tts_phonetic_text": "wrong token count",
                }],
            }

        with patch(
            "run_office.generate_scene_voiceovers",
            side_effect=fake_generate,
        ) as generate:
            result = _generate_voiceover_with_revisions(
                script_data,
                revise_script,
                fps=60,
            )

        self.assertEqual(generate.call_count, 4)
        self.assertEqual(len(revision_calls), 3)
        self.assertEqual(revision_calls[0][1], 109.0)
        self.assertEqual(revision_calls[1][1], 109.5)
        self.assertEqual(revision_calls[2][1], 109.9)
        self.assertEqual(
            revision_calls[0][0]["full_tts_script"],
            "Naskah awal singkat.",
        )
        self.assertEqual(
            revision_calls[1][0]["full_tts_script"],
            "Revisi 1 lebih detail.",
        )
        self.assertEqual(result["audio_duration_seconds"], 110.0)
        self.assertEqual(result["total_frames"], 6600)

    def test_duration_revision_final_bound_accepts_95_to_130_seconds(self):
        for accepted_seconds in (106.39, 125.0):
            with self.subTest(accepted_seconds=accepted_seconds):
                script_data = {
                    "scenes": [{"scene_id": 1, "voiceover_text": "Naskah pasca revisi."}],
                }
                durations = iter((105.0, 105.5, 106.0, accepted_seconds))

                def fake_generate(script, **kwargs):
                    script["audio_duration_seconds"] = next(durations)
                    script["total_frames"] = math.ceil(
                        script["audio_duration_seconds"] * 60
                    )
                    return script

                with patch(
                    "run_office.generate_scene_voiceovers",
                    side_effect=fake_generate,
                ):
                    result = _generate_voiceover_with_revisions(
                        script_data,
                        lambda previous, duration: script_data,
                        fps=60,
                    )

                self.assertEqual(result["audio_duration_seconds"], accepted_seconds)
                self.assertEqual(
                    result["total_frames"],
                    math.ceil(accepted_seconds * 60),
                )

    def test_duration_revision_final_bound_raises_below_95_seconds(self):
        script_data = {
            "scenes": [{"scene_id": 1, "voiceover_text": "Naskah singkat."}],
        }
        durations = iter((92.0, 93.0, 94.0, 94.9))

        def fake_generate(script, **kwargs):
            script["audio_duration_seconds"] = next(durations)
            script["total_frames"] = math.ceil(
                script["audio_duration_seconds"] * 60
            )
            return script

        with (
            patch(
                "run_office.generate_scene_voiceovers",
                side_effect=fake_generate,
            ),
            self.assertRaisesRegex(ValueError, "expected 95.0-130.0s"),
        ):
            _generate_voiceover_with_revisions(
                script_data,
                lambda previous, duration: script_data,
            )

    def test_duration_revision_final_bound_raises_when_frames_outside_5700_to_7800(self):
        script_data = {
            "scenes": [{"scene_id": 1, "voiceover_text": "Naskah panjang."}],
        }
        calls = 0

        def fake_generate(script, **kwargs):
            nonlocal calls
            calls += 1
            script["audio_duration_seconds"] = 106.39
            script["total_frames"] = 5699 if calls > 3 else 6384
            return script

        with (
            patch(
                "run_office.generate_scene_voiceovers",
                side_effect=fake_generate,
            ),
            self.assertRaisesRegex(ValueError, "5700-7800 frame range"),
        ):
            _generate_voiceover_with_revisions(
                script_data,
                lambda previous, duration: script_data,
                fps=60,
            )

    def test_hafidatus_duration_revision_prompt_includes_duration_and_previous_json(self):
        previous_output = {
            "scenes": [{"scene_id": 1, "voiceover_text": "Naskah sebelumnya."}],
        }

        short_prompt = _build_hafidatus_revision_prompt(previous_output, 109.54)
        long_prompt = _build_hafidatus_revision_prompt(previous_output, 121.25)

        self.assertIn("Durasi audio saat ini 109.54 detik", short_prompt)
        self.assertIn("270-290 kata", short_prompt)
        self.assertIn("15-18 adegan", short_prompt)
        self.assertIn("tanpa scene `cio_intro`", short_prompt)
        self.assertIn("tanpa maskot", short_prompt)
        self.assertIn(json.dumps(previous_output, ensure_ascii=False), short_prompt)
        self.assertIn("Durasi audio saat ini 121.25 detik", long_prompt)
        self.assertIn("ringkas pengulangan", long_prompt)

    def test_revision_repairs_empty_voiceover_scene_before_calling_tts(self):
        broken_script = {
            "scenes": [
                {"scene_id": 1, "scene_role": "hook", "voiceover_text": "Pembuka singkat."},
                {"scene_id": 12, "scene_role": "content", "voiceover_text": "   "},
            ],
        }
        fixed_script = {
            "scenes": [
                {"scene_id": 1, "scene_role": "hook", "voiceover_text": "Pembuka singkat."},
                {"scene_id": 12, "scene_role": "audience_cta", "voiceover_text": "Penutup lengkap?"},
            ],
        }
        revision_prompts = []

        def fake_revise(previous, duration):
            revision_prompts.append(
                _build_hafidatus_revision_prompt(previous, duration)
            )
            return fixed_script

        def fake_generate(script, **kwargs):
            script["audio_duration_seconds"] = 114.0
            script["total_frames"] = 6840
            return script

        with (
            patch("run_office.generate_scene_voiceovers", side_effect=fake_generate) as generate,
            redirect_stdout(StringIO()),
        ):
            result = _generate_voiceover_with_revisions(
                broken_script,
                fake_revise,
                fps=60,
            )

        self.assertEqual(len(revision_prompts), 1)
        self.assertIn("Scene 12", revision_prompts[0])
        self.assertIn("kosong", revision_prompts[0])
        generate.assert_called_once()
        self.assertEqual(result["total_frames"], 6840)

    def test_revision_drops_empty_scene_after_max_retries_when_valid_scenes_remain(self):
        partial_script = {
            "scenes": [
                {"scene_id": 1, "scene_role": "content", "voiceover_text": "Kalimat satu."},
                {"scene_id": 12, "scene_role": "content", "voiceover_text": ""},
                {"scene_id": 16, "scene_role": "content", "voiceover_text": "Pertanyaan akhir?"},
            ],
        }

        def fake_generate(script, **kwargs):
            self.assertEqual([s["scene_id"] for s in script["scenes"]], [1, 2])
            self.assertEqual([s["scene_role"] for s in script["scenes"]], ["hook", "audience_cta"])
            script["audio_duration_seconds"] = 112.0
            script["total_frames"] = 6720
            return script

        revise_mock = Mock(side_effect=lambda prev, sec: json.loads(json.dumps(partial_script)))
        with (
            patch("run_office.generate_scene_voiceovers", side_effect=fake_generate) as generate,
            redirect_stdout(StringIO()),
        ):
            result = _generate_voiceover_with_revisions(
                partial_script,
                revise_mock,
                fps=60,
            )

        self.assertEqual(revise_mock.call_count, 3)
        generate.assert_called_once()
        self.assertEqual(result["audio_duration_seconds"], 112.0)

    def test_revision_raises_when_all_scenes_lack_voiceover_text_after_retries(self):
        all_empty = {
            "scenes": [{"scene_id": 1, "voiceover_text": ""}],
        }
        revise_mock = Mock(return_value=all_empty)
        with (
            redirect_stdout(StringIO()),
            self.assertRaisesRegex(ValueError, "Scene 1 has no voiceover_text"),
        ):
            _generate_voiceover_with_revisions(all_empty, revise_mock, fps=60)
        self.assertEqual(revise_mock.call_count, 3)

    def test_normalize_scene_voiceover_fields_recovers_alias_keys(self):
        script_data = {
            "scenes": [
                {"scene_id": 1, "narration": "Narasi alias."},
                {"scene_id": 2, "tts_text": "Teks TTS alias."},
                {"scene_id": 3, "voiceover_text": ""},
            ],
        }
        _normalize_scene_voiceover_fields(script_data)
        self.assertEqual(script_data["scenes"][0]["voiceover_text"], "Narasi alias.")
        self.assertEqual(script_data["scenes"][1]["voiceover_text"], "Teks TTS alias.")
        self.assertEqual(_find_missing_voiceover_scene_ids(script_data), [3])

    def test_phonetic_text_with_letter_spelling_is_replaced_by_display_text(self):
        script_data = {
            "scenes": [{
                "voiceover_text": "Visual ini sangat menarik.",
                "tts_phonetic_text": "v-i-s-u-a-l ini sangat menarik.",
            }],
        }

        _sync_scene_phonetic_texts(script_data)

        self.assertEqual(
            script_data["scenes"][0]["tts_phonetic_text"],
            "Visual ini sangat menarik.",
        )

    def test_natural_hyphenated_phonetic_alias_is_preserved(self):
        script_data = {
            "scenes": [{
                "voiceover_text": "AI membantu riset.",
                "tts_phonetic_text": "Ei-Ai membantu riset.",
            }],
        }

        _sync_scene_phonetic_texts(script_data)

        self.assertEqual(
            script_data["scenes"][0]["tts_phonetic_text"],
            "Ei-Ai membantu riset.",
        )

    def test_synthesis_uses_native_indonesian_ssml(self):
        script_data = {
            "full_tts_script": "Halo dunia.",
            "scenes": [{
                "scene_id": 1,
                "voiceover_text": "Halo dunia.",
            }],
        }
        speech_config = Mock()
        synthesizer = Mock()
        synthesizer.speak_ssml_async.side_effect = RuntimeError(
            "stop after inspecting SSML"
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with (
                patch.dict(os.environ, {"AZURE_SPEECH_KEY": "test-key"}),
                patch(
                    "run_office.speechsdk.SpeechConfig",
                    return_value=speech_config,
                ),
                patch(
                    "run_office.speechsdk.audio.AudioOutputConfig",
                    return_value=Mock(),
                ),
                patch(
                    "run_office.speechsdk.SpeechSynthesizer",
                    return_value=synthesizer,
                ),
                self.assertRaisesRegex(
                    RuntimeError,
                    "stop after inspecting SSML",
                ),
            ):
                _synthesize_tts_file(
                    script_data,
                    os.path.join(temp_dir, "voiceover.mp3"),
                )

        ssml = synthesizer.speak_ssml_async.call_args.args[0]
        self.assertIn(
            '<speak version="1.0" xmlns="http://www.w3.org/2001/10/'
            'synthesis" xml:lang="id-ID">',
            ssml,
        )
        self.assertIn('<voice name="id-ID-ArdiNeural">', ssml)
        self.assertIn('<prosody rate="+6%" pitch="+1Hz">', ssml)
        self.assertNotIn("<lang ", ssml)
        self.assertNotIn('xml:lang="en-US"', ssml)
        self.assertEqual(
            speech_config.speech_synthesis_voice_name,
            "id-ID-ArdiNeural",
        )

    def test_synthesis_replaces_phonetics_with_mismatched_token_count(self):
        scene = {
            "scene_id": 8,
            "voiceover_text": "Xentra memakai AI sekarang.",
            "tts_phonetic_text": "Zentra memakai Ei Ai sekarang.",
        }
        script_data = {
            "full_tts_script": scene["voiceover_text"],
            "scenes": [scene],
        }
        with (
            patch.dict(os.environ, {"AZURE_SPEECH_KEY": "test-key"}),
            patch(
                "run_office.speechsdk.SpeechConfig",
                side_effect=RuntimeError("stop before speech synthesis"),
            ),
            self.assertRaisesRegex(RuntimeError, "stop before speech synthesis"),
        ):
            _synthesize_tts_file(
                script_data,
                os.path.join(os.path.dirname(__file__), "unused.mp3"),
            )

        self.assertEqual(
            scene["tts_phonetic_text"],
            scene["voiceover_text"],
        )

    def test_run_employee_uses_azure_deployment_url_headers_and_json_mode(self):
        response_body = _completion_body('{"valid": true}')
        output = StringIO()

        def open_request(request, timeout):
            self.assertIn(
                "Target URL: https://azure.example/openai/deployments/"
                "gpt-4.1-mini/chat/completions?api-version=2024-08-01-preview",
                output.getvalue(),
            )
            self.assertIn("Model: gpt-4.1-mini", output.getvalue())
            return _FakeHTTPResponse(response_body)

        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example/",
                },
            ),
            patch(
                "run_office.urllib.request.urlopen",
                side_effect=open_request,
            ) as urlopen,
            patch("run_office.read_sop", return_value="Return valid JSON."),
            redirect_stdout(output),
        ):
            result = run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertEqual(result, {"valid": True})
        request = urlopen.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://azure.example/openai/deployments/gpt-4.1-mini/"
            "chat/completions?api-version=2024-08-01-preview",
        )
        headers = {key.lower(): value for key, value in request.header_items()}
        self.assertEqual(headers["api-key"], "azure-key")
        self.assertEqual(headers["content-type"], "application/json")
        self.assertNotIn("authorization", headers)
        payload = json.loads(request.data)
        self.assertNotIn("model", payload)
        self.assertIn("messages", payload)
        self.assertEqual(payload["temperature"], 0.4)
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertIn(
            "Target URL: https://azure.example/openai/deployments/"
            "gpt-4.1-mini/chat/completions?api-version=2024-08-01-preview",
            output.getvalue(),
        )
        self.assertIn("Model: gpt-4.1-mini", output.getvalue())

    def test_non_json_employee_payload_omits_response_format(self):
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example",
                },
            ),
            patch(
                "run_office.urllib.request.urlopen",
                return_value=_FakeHTTPResponse(_completion_body("export default {};")),
            ) as urlopen,
            patch("run_office.read_sop", return_value="Return code."),
        ):
            run_employee(
                "Reza",
                "07_reza_coder.md",
                "Create code.",
                expect_json=False,
            )

        payload = json.loads(urlopen.call_args.args[0].data)
        self.assertNotIn("response_format", payload)

    def test_run_employee_retries_invalid_json_response(self):
        responses = [
            _FakeHTTPResponse(_completion_body("OK")),
            _FakeHTTPResponse(_completion_body('{"valid": true}')),
        ]
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example",
                },
            ),
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.urllib.request.urlopen", side_effect=responses),
            patch("run_office.time.sleep") as sleep,
        ):
            result = run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertEqual(result, {"valid": True})
        sleep.assert_called_once_with(5)

    def test_waits_five_seconds_between_employee_calls(self):
        response_body = _completion_body('{"valid": true}')
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example",
                },
            ),
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch(
                "run_office.urllib.request.urlopen",
                side_effect=[
                    _FakeHTTPResponse(response_body),
                    _FakeHTTPResponse(response_body),
                ],
            ),
            patch("run_office.time.sleep") as sleep,
        ):
            run_employee("First", "01_zulfi_cio.md", "Create a brief.")
            run_employee("Second", "02_zibyan_cmo.md", "Create a brief.")

        sleep.assert_called_once_with(5)

    def test_run_employee_logs_full_invalid_string_response(self):
        raw_body = _completion_body("OK")
        headers = {"Content-Type": "text/plain", "X-Request-ID": "request-123"}
        responses = [
            _FakeHTTPResponse(raw_body, headers=headers)
            for _ in range(7)
        ]
        output = StringIO()
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example",
                },
            ),
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.urllib.request.urlopen", side_effect=responses),
            patch("run_office.time.sleep"),
            redirect_stdout(output),
            self.assertRaises(json.JSONDecodeError),
        ):
            run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertIn("HTTP status: 200", output.getvalue())
        self.assertIn("'X-Request-ID': 'request-123'", output.getvalue())
        self.assertIn(raw_body, output.getvalue())

    def test_logs_http_error_status_headers_and_raw_body(self):
        raw_body = b"Unauthorized"
        headers = {"X-Error-Code": "BadToken"}
        http_error = urllib.error.HTTPError(
            "https://azure.example/openai/deployments/gpt-4.1-mini/"
            "chat/completions?api-version=2024-08-01-preview",
            401,
            "Unauthorized",
            headers,
            io.BytesIO(raw_body),
        )
        output = StringIO()
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example",
                },
            ),
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.urllib.request.urlopen", side_effect=http_error),
            redirect_stdout(output),
            self.assertRaisesRegex(RuntimeError, "HTTP 401"),
        ):
            run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertIn("HTTP status: 401", output.getvalue())
        self.assertIn("'X-Error-Code': 'BadToken'", output.getvalue())
        self.assertIn("Unauthorized", output.getvalue())

    def test_retries_http_429_after_retry_after_header(self):
        error_headers = {"Retry-After": "42", "X-RateLimit-Reset": "later"}
        http_error = urllib.error.HTTPError(
            "https://azure.example/openai/deployments/gpt-4.1-mini/"
            "chat/completions?api-version=2024-08-01-preview",
            429,
            "Too Many Requests",
            error_headers,
            io.BytesIO(b"rate limited"),
        )
        responses = [
            http_error,
            _FakeHTTPResponse(_completion_body('{"valid": true}')),
        ]
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example/",
                },
            ),
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.urllib.request.urlopen", side_effect=responses),
            patch("run_office.time.sleep") as sleep,
        ):
            result = run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertEqual(result, {"valid": True})
        sleep.assert_called_once_with(42.0)

    def test_token_rate_limit_waits_62_seconds_and_retries_six_times(self):
        error_body = json.dumps({
            "error": {"message": "exceeded token rate limit"},
        })

        def make_rate_limit_error():
            return urllib.error.HTTPError(
                "https://azure.example/openai/deployments/gpt-4.1-mini/"
                "chat/completions?api-version=2024-08-01-preview",
                429,
                "Too Many Requests",
                {
                    "Retry-After": "30",
                    "x-ratelimit-remaining-tokens": "0",
                },
                io.BytesIO(error_body.encode("utf-8")),
            )

        output = StringIO()
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example",
                },
            ),
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch(
                "run_office.urllib.request.urlopen",
                side_effect=[make_rate_limit_error() for _ in range(7)],
            ) as urlopen,
            patch("run_office.time.sleep") as sleep,
            redirect_stdout(output),
            self.assertRaisesRegex(RuntimeError, "HTTP 429"),
        ):
            run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertEqual(urlopen.call_count, 7)
        self.assertEqual(sleep.call_count, 6)
        self.assertTrue(all(call.args == (62,) for call in sleep.call_args_list))

    def test_token_rate_limit_wait_uses_header_or_error_message(self):
        self.assertEqual(
            _rate_limit_wait_seconds(
                {"Retry-After": "30", "x-ratelimit-remaining-tokens": "0"},
                "other rate limit",
            ),
            62,
        )
        self.assertEqual(
            _rate_limit_wait_seconds(
                {"Retry-After": "30", "x-ratelimit-remaining-tokens": "1"},
                "exceeded TOKEN RATE LIMIT",
            ),
            62,
        )

    def test_http_429_defaults_to_25_second_retry(self):
        http_error = urllib.error.HTTPError(
            "https://azure.example/openai/deployments/gpt-4.1-mini/"
            "chat/completions?api-version=2024-08-01-preview",
            429,
            "Too Many Requests",
            {},
            io.BytesIO(b"rate limited"),
        )
        responses = [
            http_error,
            _FakeHTTPResponse(_completion_body('{"valid": true}')),
        ]
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key",
                    "AZURE_OPENAI_ENDPOINT": "https://azure.example",
                },
            ),
            patch("run_office.read_sop", return_value="Return valid JSON."),
            patch("run_office.urllib.request.urlopen", side_effect=responses),
            patch("run_office.time.sleep") as sleep,
        ):
            result = run_employee("Zulfi", "01_zulfi_cio.md", "Create a brief.")

        self.assertEqual(result, {"valid": True})
        sleep.assert_called_once_with(25)

    def test_downstream_payload_summaries_exclude_large_or_duplicate_json(self):
        script_scenes = [{
            "scene_id": 1,
            "start_frame": 0,
            "duration_frames": 120,
            "voiceover_text": "Komodo memiliki rahasia.",
            "visual_direction": "Wide stage with a curious komodo.",
            "sfx_cue": "ding",
            "word_timings": [{"word": "Komodo", "start_frame": 0}] * 20,
            "tts_phonetic_text": "Komo-do",
        }]
        svg_asset = f"<svg>{'x' * 20000}</svg>"
        storyboard = {
            "safe_zone_margins": {"top": 250},
            "scenes_blueprint": [{
                "scene_id": 1,
                "scene_role": "hook",
                "start_frame": 0,
                "duration_frames": 120,
                "layout_template": "full_stage_wide",
                "context_badge_text": "01 • KOMODO",
                "mood": "curious",
                "sfx_moments": [
                    {"moment": "stamp", "suggested_sfx": "ding", "offset_frame": 40}
                ],
                "animation_preset": {
                    "camera_shake_frame": 40,
                    "camera_motion": "slow_zoom_in",
                },
                "elements": {
                    "headline": "RAHASIA KOMODO",
                    "svg_asset": svg_asset,
                },
            }],
        }

        dimas_scenes = _compact_dimas_scenes(script_scenes, storyboard)
        tara_input = _compact_tara_input(storyboard, script_scenes)
        kevin_context = _compact_kevin_context(
            "Komodo",
            {
                "project_metadata": {
                    "target_audience": "Curious viewers",
                    "core_objective": "Education",
                },
                "unneeded_duplicate": "x" * 20000,
            },
            {
                "concept": {
                    "angle_title": "The Komodo secret",
                    "hook_mechanism": "A surprising fact",
                    "closing_audience_prompt": "What next?",
                },
                "content_outline": ["Fact one"],
                "unneeded_duplicate": "x" * 20000,
            },
            {
                "full_tts_script": "Komodo memiliki rahasia.",
                "scenes": script_scenes,
            },
        )

        self.assertEqual(
            set(dimas_scenes[0]),
            {
                "scene_id",
                "start_frame",
                "duration_frames",
                "voiceover_text",
                "visual_direction",
                "mood",
                "sfx_cue",
                "sfx_moments",
                "camera_shake_frame",
            },
        )
        self.assertNotIn("svg_asset", json.dumps(dimas_scenes))
        self.assertNotIn("svg_asset", json.dumps(tara_input))
        self.assertNotIn("word_timings", json.dumps(tara_input))
        self.assertNotIn("unneeded_duplicate", json.dumps(kevin_context))
        self.assertNotIn("scenes", kevin_context)

    def test_normalize_storyboard_fills_defaults_trims_and_dedups_consecutive_motifs(self):
        script = {
            "scenes": [
                {
                    "scene_id": 1,
                    "scene_role": "hook",
                    "start_frame": 0,
                    "duration_frames": 300,
                    "audio_file": "voiceover.mp3",
                },
                {
                    "scene_id": 2,
                    "scene_role": "content",
                    "start_frame": 300,
                    "duration_frames": 320,
                    "audio_file": "voiceover.mp3",
                },
                {
                    "scene_id": 3,
                    "scene_role": "content",
                    "start_frame": 620,
                    "duration_frames": 340,
                    "audio_file": "voiceover.mp3",
                },
                {
                    "scene_id": 4,
                    "scene_role": "audience_cta",
                    "start_frame": 960,
                    "duration_frames": 240,
                    "audio_file": "voiceover.mp3",
                },
            ]
        }
        raw_storyboard = {
            "scenes_blueprint": [
                {
                    "scene_id": 1,
                    "context_badge_text": "hook",
                    "layout_template": "hero_center",
                    "elements": {
                        "card_layout": "hero_center",
                        "lucide_icon": "Brain",
                        "headline": "Kata " * 20,
                        "tone": "unknown_tone",
                    },
                },
                {
                    "scene_id": 2,
                    "context_badge_text": "MEKANISME",
                    "elements": {
                        "visual_motif": "process_flow",
                        "lucide_icon": "Brain",
                        "tone": "danger",
                        "beats": [
                            {"keyword": "sinyal", "effect": "punch"},
                            {"keyword": "bad", "effect": "invalid_effect"},
                        ],
                    },
                },
                {
                    "scene_id": 3,
                    "context_badge_text": "PERBANDINGAN",
                    "elements": {
                        "visual_motif": "versus_cards",
                        "split_items": [{"label": "Hanya Satu"}],
                    },
                },
                {
                    "scene_id": 4,
                    "context_badge_text": "DISKUSI",
                    "elements": {},
                },
            ]
        }

        normalized = _normalize_storyboard(raw_storyboard, script)
        scenes = normalized["scenes_blueprint"]

        self.assertEqual(len(scenes), 4)
        self.assertEqual(scenes[0]["context_badge_text"], "")
        self.assertEqual(scenes[0]["elements"]["visual_motif"], "process_flow")
        self.assertEqual(scenes[0]["elements"]["tone"], "neutral")
        self.assertLessEqual(len(scenes[0]["elements"]["headline"]), 64)

        # Scene 2 must not repeat Scene 1 visual_motif or lucide_icon.
        self.assertNotEqual(scenes[1]["elements"]["visual_motif"], scenes[0]["elements"]["visual_motif"])
        self.assertNotEqual(scenes[1]["elements"]["lucide_icon"], scenes[0]["elements"]["lucide_icon"])
        self.assertEqual(scenes[1]["elements"]["tone"], "danger")
        self.assertEqual(scenes[1]["elements"]["beats"][1]["effect"], "stamp")

        # Scene 3 invalid split_items falls back safely away from versus_cards.
        self.assertNotEqual(scenes[2]["elements"]["visual_motif"], "versus_cards")
        self.assertNotEqual(scenes[2]["elements"]["visual_motif"], scenes[1]["elements"]["visual_motif"])

        # Scene 4 audience_cta defaults to cta_comment.
        self.assertEqual(scenes[3]["elements"]["visual_motif"], "cta_comment")

    def test_snap_storyboard_to_word_timings_overwrites_llm_frames_and_clamps(self):
        script = {
            "scenes": [
                {
                    "scene_id": 1,
                    "duration_frames": 240,
                    "highlight_keyword": "rahasia",
                    "word_timings": [
                        {"word": "Ini", "start_frame": 0, "end_frame": 20},
                        {"word": "adalah", "start_frame": 20, "end_frame": 50},
                        {"word": "rahasia,", "start_frame": 96, "end_frame": 130},
                        {"word": "angkanya", "start_frame": 140, "end_frame": 170},
                        {"word": "tiga.", "start_frame": 180, "end_frame": 220},
                    ],
                },
                {
                    "scene_id": 2,
                    "duration_frames": 180,
                    "highlight_keyword": "tidakada",
                    "word_timings": [
                        {"word": "Fakta", "start_frame": 10, "end_frame": 45},
                        {"word": "nyata.", "start_frame": 50, "end_frame": 90},
                    ],
                },
            ]
        }
        storyboard = {
            "scenes_blueprint": [
                {
                    "scene_id": 1,
                    "animation_preset": {
                        "camera_shake_frame": 9999,
                        "stagger_delays": {"stamp": 888, "props": 500},
                    },
                    "sfx_moments": [
                        {"moment": "cut_masuk", "suggested_sfx": "whoosh", "offset_frame": 12},
                        {"moment": "stempel_kunci", "suggested_sfx": "ding", "offset_frame": 999},
                        {"moment": "counter_angka", "suggested_sfx": "pop", "offset_frame": 400},
                    ],
                    "elements": {
                        "highlight_keyword": "rahasia",
                        "beats": [
                            {"keyword": "RAHASIA", "effect": "stamp"},
                            {"keyword": "tiga", "effect": "counter"},
                        ],
                    },
                },
                {
                    "scene_id": 2,
                    "animation_preset": {
                        "camera_shake_frame": -15,
                        "stagger_delays": {"stamp": 900, "props": 4},
                    },
                    "sfx_moments": [
                        {"moment": "stempel_fakta", "suggested_sfx": "ding", "offset_frame": 900},
                    ],
                    "elements": {
                        "highlight_keyword": "tidakada",
                        "beats": [{"keyword": "katayanggakada", "effect": "stamp"}],
                    },
                },
            ]
        }

        stdout = io.StringIO()
        with redirect_stdout(stdout):
            snapped = _snap_storyboard_to_word_timings(storyboard, script)

        s1 = snapped["scenes_blueprint"][0]
        self.assertEqual(s1["animation_preset"]["camera_shake_frame"], 96)
        self.assertEqual(s1["animation_preset"]["stagger_delays"]["stamp"], 96)
        self.assertEqual(s1["animation_preset"]["stagger_delays"]["props"], 239)
        self.assertEqual(s1["sfx_moments"][0]["offset_frame"], 0)
        self.assertEqual(s1["sfx_moments"][1]["offset_frame"], 96)
        self.assertEqual(s1["sfx_moments"][2]["offset_frame"], 180)

        s2 = snapped["scenes_blueprint"][1]
        self.assertIn("WARNING", stdout.getvalue())
        self.assertTrue(0 <= s2["animation_preset"]["camera_shake_frame"] < 180)
        self.assertTrue(0 <= s2["animation_preset"]["stagger_delays"]["stamp"] < 180)
        self.assertTrue(0 <= s2["sfx_moments"][0]["offset_frame"] < 180)

    def test_lint_script_emits_warnings_for_duplicates_absolutes_numbers_cta_and_mascot(self):
        research = {
            "research_summary": {
                "verified_facts": [
                    {
                        "fact": "Gelombang merah berpanjang sekitar 620 sampai 750 nanometer.",
                        "claim_confidence": "kuat",
                        "safe_wording": "Sekitar 620 sampai 750 nanometer.",
                    }
                ],
                "concrete_metrics_or_examples": [],
            }
        }
        script = {
            "scenes": [
                {
                    "scene_id": 1,
                    "scene_role": "hook",
                    "voiceover_text": "Panjang gelombang 620 selalu menarik perhatian semua orang.",
                    "on_screen_headline": "FAKTA UTAMA",
                    "on_screen_subtext": "Angka 99 belum teruji.",
                },
                {
                    "scene_id": 2,
                    "scene_role": "audience_cta",
                    "voiceover_text": "Nilai 620 ini dipandu maskot Zulfi menuju penutup.",
                    "on_screen_headline": "FAKTA UTAMA",
                    "on_screen_subtext": "Tulis komentar di bawah.",
                },
            ]
        }

        stdout = io.StringIO()
        with redirect_stdout(stdout):
            warnings = _lint_script(script, research)

        joined = "\n".join(warnings)
        self.assertIn("Angka '620'", joined)
        self.assertIn("selalu", joined)
        self.assertIn("angka layar '99'", joined)
        self.assertIn("headline duplikat", joined)
        self.assertIn("maskot/Zulfi", joined)
        self.assertIn("tanda tanya", joined)
        self.assertIn("LINT WARNING", stdout.getvalue())

    def test_cross_topic_fixtures_pass_normalize_snap_and_lint_cleanly(self):
        fixtures_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "fixtures"
        )
        fixture_files = sorted(
            f for f in os.listdir(fixtures_dir) if f.endswith(".json")
        )
        self.assertGreaterEqual(len(fixture_files), 4)

        seen_motifs = set()
        seen_primary_accents = set()
        for filename in fixture_files:
            with self.subTest(fixture=filename):
                with open(
                    os.path.join(fixtures_dir, filename), encoding="utf-8"
                ) as fh:
                    bundle = json.load(fh)

                palette = bundle["design_system"]["design_system"]["palette"]
                seen_primary_accents.add(palette["primary_accent"])
                normalized = _normalize_storyboard(
                    bundle["storyboard"], bundle["script"]
                )
                snapped = _snap_storyboard_to_word_timings(
                    normalized, bundle["script"]
                )
                warnings = _lint_script(
                    bundle["script"], bundle["research"], snapped
                )
                self.assertEqual(warnings, [], msg=f"{filename}: {warnings}")

                motifs = [
                    bp["elements"]["visual_motif"]
                    for bp in snapped["scenes_blueprint"]
                ]
                icons = [
                    bp["elements"]["lucide_icon"]
                    for bp in snapped["scenes_blueprint"]
                ]
                seen_motifs.update(motifs)
                for idx in range(1, len(motifs)):
                    self.assertNotEqual(motifs[idx], motifs[idx - 1])
                    self.assertNotEqual(icons[idx], icons[idx - 1])

        self.assertEqual(len(seen_primary_accents), 4)
        self.assertEqual(
            seen_motifs,
            {
                "big_number",
                "versus_cards",
                "myth_vs_fact",
                "process_flow",
                "signal_wave",
                "dot_map",
                "list_reveal",
                "cta_comment",
            },
        )

    def test_spring_fps_sanitizer_defines_fps_in_every_call(self):
        source = """
const Existing = () => spring({ frame, fps, config: { damping: 12 } });
const Missing = () => spring({
  frame: 0,
  config: { stiffness: 100, note: 'fps, is text' },
});
const Assigned = () => spring({ frame: 1, fps: maybeUndefined });
const FromVariable = () => spring(options);
const ignored = 'spring({fps,})';
// spring({ fps, })
"""

        sanitized = _sanitize_remotion_spring_fps(source)

        self.assertIn("spring({ frame, fps: 60, config:", sanitized)
        self.assertIn("spring({ frame: 0, config:", sanitized)
        self.assertIn("fps: 60 })", sanitized)
        self.assertIn("spring({ ...(options), fps: 60 })", sanitized)
        self.assertIn("const ignored = 'spring({fps,})';", sanitized)
        self.assertIn("// spring({ fps, })", sanitized)
        self.assertNotIn("fps: maybeUndefined", sanitized)

    def test_remotion_sanitizer_replaces_jsx_element_and_removes_missing_imports(self):
        source = """import React from 'react';
import { BackgroundLayer } from './components/BackgroundLayer';
import {
  useCameraMotion
} from './hooks/useCameraMotion';
const render = (): JSX.Element => null;
"""

        sanitized = _sanitize_remotion_tsx(source)

        self.assertIn("import React from 'react';", sanitized)
        self.assertNotIn("BackgroundLayer", sanitized)
        self.assertNotIn("useCameraMotion", sanitized)
        self.assertIn(": React.ReactElement", sanitized)
        self.assertNotIn(": JSX.Element", sanitized)

    def test_visual_engine_validator_requires_permanent_components_and_clean_scene_text(self):
        source = """import { Backdrop25D } from './components/Backdrop25D';
import { TopProgressHeader } from './components/TopProgressHeader';
import { SceneStageCard } from './components/SceneStageCard';
import { KaraokeSubtitle } from './components/KaraokeSubtitle';
const Visual = () => (
  <>
    <Backdrop25D />
    <TopProgressHeader />
    <SceneStageCard />
    <KaraokeSubtitle />
  </>
);
"""

        _validate_remotion_visual_engine(source)

        with self.assertRaisesRegex(RuntimeError, "must import and render"):
            _validate_remotion_visual_engine(
                source.replace("<SceneStageCard />", "<div />")
            )
        with self.assertRaisesRegex(RuntimeError, "raw storyboard description"):
            _validate_remotion_visual_engine(source + "// visual_direction\n")

    def test_visual_engine_validator_rejects_unguarded_json_property_access(self):
        source = """import { Backdrop25D } from './components/Backdrop25D';
import { TopProgressHeader } from './components/TopProgressHeader';
import { SceneStageCard } from './components/SceneStageCard';
import { KaraokeSubtitle } from './components/KaraokeSubtitle';
import designSystem from './designSystem.json';
const depth = designSystem.visual_2_5d_rules.parallax_depths;
const Visual = () => (
  <>
    <Backdrop25D />
    <TopProgressHeader />
    <SceneStageCard />
    <KaraokeSubtitle />
  </>
);
"""

        with self.assertRaisesRegex(RuntimeError, "optional chaining"):
            _validate_remotion_visual_engine(source)

        safe_source = source.replace(
            "designSystem.visual_2_5d_rules.parallax_depths;",
            "designSystem?.visual_2_5d_rules?.parallax_depths ?? {};",
        )
        _validate_remotion_visual_engine(safe_source)

    def test_visual_engine_repair_falls_back_to_canonical_template_after_bima(self):
        source_file = mock_open()
        with (
            patch(
                "run_office._validate_remotion_visual_engine",
                side_effect=[
                    RuntimeError("missing Backdrop25D"),
                    RuntimeError("missing Backdrop25D"),
                    None,
                ],
            ) as validate,
            patch(
                "run_office._remotion_source_inventory",
                return_value=["MainVideo.tsx"],
            ),
            patch(
                "run_office.run_employee",
                return_value={"clean_tsx_code": "const Broken = () => null;"},
            ) as bima,
            patch(
                "run_office._sanitize_remotion_tsx",
                side_effect=lambda source: source,
            ),
            patch("builtins.open", source_file),
        ):
            repaired = _repair_remotion_visual_engine(
                "const Broken = () => null;",
                "/tmp/MainVideo.tsx",
            )

        self.assertEqual(validate.call_count, 3)
        bima.assert_called_once()
        repair_prompt = bima.call_args.args[2]
        self.assertIn("Backdrop25D accent={ACCENT}", repair_prompt)
        self.assertIn("TopProgressHeader topic={topic}", repair_prompt)
        self.assertIn("SceneStageCard scene={scene}", repair_prompt)
        self.assertIn("KaraokeSubtitle wordTimings={wordTimings}", repair_prompt)
        self.assertIn("div/background manual", repair_prompt)
        self.assertIn("from './scriptData.json'", repaired)
        self.assertIn("<Audio src={staticFile('voiceover.mp3')} />", repaired)
        for component in (
            "Backdrop25D",
            "TopProgressHeader",
            "SceneStageCard",
            "KaraokeSubtitle",
        ):
            self.assertIn(f"<{component}", repaired)
        self.assertEqual(
            source_file().write.call_args.args[0],
            repaired,
        )

    def test_remotion_sanitizer_normalizes_interpolate_and_dynamic_data_types(self):
        source = """const value = interpolate(frame, [0, 1], [1, 2], {
  extrapolate: "clamp",
});
        const secondValue = interpolate(frame, [0, 1], [1, 2], {
          extrapolateRight: 'clamp',
        });
const scenesBlueprint: NarrowBlueprint = { first: {}, second: {} };
const emptyScenes = [];
const style: React.CSSProperties = { pointerEvents: 'none' };
const unrelated = { extrapolate: 'clamp' };
"""

        sanitized = _sanitize_remotion_tsx(source)

        self.assertEqual(sanitized.count("extrapolateLeft: 'clamp'"), 2)
        self.assertEqual(sanitized.count("extrapolateRight: 'clamp'"), 2)
        self.assertNotIn('extrapolate: "clamp"', sanitized)
        self.assertIn(
            "const scenesBlueprint: Record<string, any> =",
            sanitized,
        )
        self.assertIn("const emptyScenes: any[] = [];", sanitized)
        self.assertIn(
            "const style: React.CSSProperties =",
            sanitized,
        )
        self.assertIn("const unrelated = { extrapolate: 'clamp' };", sanitized)

    def test_remotion_sanitizer_normalizes_voiceover_and_sfx_assets(self):
        source = """const voiceoverA = staticFile('audio/voiceover.mp3');
const voiceoverB = staticFile("/audio/voiceover.mp3");
const sfx = staticFile('sfx/missing.wav');
"""

        with tempfile.TemporaryDirectory() as temp_remotion_dir:
            public_dir = os.path.join(temp_remotion_dir, "public")
            sfx_dir = os.path.join(public_dir, "sfx")
            os.makedirs(sfx_dir)
            for rel_path in ("voiceover.mp3", "sfx/pop.wav"):
                with open(os.path.join(public_dir, rel_path), "wb") as handle:
                    handle.write(b"dummy")

            with (
                patch("run_office.REMOTION_DIR", temp_remotion_dir),
                redirect_stdout(StringIO()),
            ):
                sanitized = _sanitize_remotion_tsx(source)

            self.assertEqual(sanitized.count("staticFile('voiceover.mp3')"), 2)
            self.assertIn("staticFile('sfx/pop.wav')", sanitized)
            for asset_path in (
                "voiceover.mp3",
                "sfx/pop.wav",
            ):
                self.assertTrue(
                    os.path.isfile(os.path.join(public_dir, asset_path))
                )

    def test_workspace_sfx_references_are_replaced_with_existing_files(self):
        with tempfile.TemporaryDirectory() as work_dir:
            storyboard = {
                "scenes_blueprint": [
                    {"elements": {"lucide_icon": "Activity"}},
                ],
            }
            sound_design = {
                "scene_sfx_events": [
                    {
                        "events": [
                            {"sfx_file": "sfx/missing.wav"},
                            {},
                        ],
                    },
                ],
            }
            for filename, data in (
                ("05_storyboard.json", storyboard),
                ("06_sound_design.json", sound_design),
            ):
                with open(os.path.join(work_dir, filename), "w") as data_file:
                    json.dump(data, data_file)

            with patch("run_office.WORK_DIR", work_dir):
                with redirect_stdout(StringIO()):
                    _sanitize_workspace_public_asset_references()

            with open(os.path.join(work_dir, "06_sound_design.json")) as data_file:
                sanitized_sound_design = json.load(data_file)

        asset_paths = [
            *(
                event["sfx_file"]
                for event in sanitized_sound_design["scene_sfx_events"][0][
                    "events"
                ]
            ),
        ]
        for asset_path in asset_paths:
            self.assertTrue(
                os.path.isfile(
                    os.path.join(REMOTION_DIR, "public", asset_path)
                )
            )

    def test_remotion_json_assets_are_copied_from_active_workspace_outputs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            remotion_dir = os.path.join(temp_dir, "remotion_project")
            source_dir = os.path.join(remotion_dir, "src")
            workspace_dir = os.path.join(temp_dir, "workspace")
            os.makedirs(source_dir)
            os.makedirs(workspace_dir)
            expected = {
                "designSystem.json": {
                    "palette": {"secondary_accent": "#0f0"},
                    "typography": {"body_font": "Test Sans"},
                    "visual_2_5d_rules": {
                        "parallax_depths": {"background": 0.4},
                    },
                    "design_system": {
                        "palette": {"primary_accent": "#f00"},
                        "visual_2_5d_rules": {
                            "parallax_depths": {"midground": 0.7},
                        },
                    },
                },
                "scriptData.json": {"scenes": [{"scene_id": 1}]},
                "scenesBlueprint.json": {"scenes_blueprint": [{"scene_id": 1}]},
                "soundDesign.json": {"scene_sfx_events": []},
            }
            workspace_sources = {
                "designSystem.json": "03_concept.json",
                "scriptData.json": "04_script.json",
                "scenesBlueprint.json": "05_storyboard.json",
                "soundDesign.json": "06_sound_design.json",
            }
            for destination_name, source_name in workspace_sources.items():
                with open(
                    os.path.join(workspace_dir, source_name),
                    "w",
                    encoding="utf-8",
                ) as source_file:
                    json.dump(expected[destination_name], source_file)

            with (
                patch("run_office.REMOTION_DIR", remotion_dir),
                patch("run_office.WORK_DIR", workspace_dir),
            ):
                _sync_remotion_json_assets()

            for destination_name in (
                "scriptData.json",
                "scenesBlueprint.json",
                "soundDesign.json",
            ):
                with open(
                    os.path.join(source_dir, destination_name),
                    encoding="utf-8",
                ) as target_file:
                    self.assertEqual(
                        json.load(target_file),
                        expected[destination_name],
                    )

            with open(
                os.path.join(source_dir, "designSystem.json"),
                encoding="utf-8",
            ) as target_file:
                design_data = json.load(target_file)

            for section in ("palette", "typography", "visual_2_5d_rules"):
                self.assertEqual(
                    design_data[section],
                    design_data["design_system"][section],
                )
            self.assertEqual(
                design_data["palette"]["primary_accent"],
                "#f00",
            )
            self.assertEqual(
                design_data["visual_2_5d_rules"]["parallax_depths"],
                {
                    "background": 0.4,
                    "midground": 0.7,
                    "foreground": 1.0,
                },
            )
            self.assertEqual(
                design_data["typography"]["body_font"],
                "Test Sans",
            )
            self.assertIn(
                "heading_font",
                design_data["design_system"]["typography"],
            )

    def test_missing_local_json_imports_use_workspace_paths_or_typed_fallbacks(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            remotion_dir = os.path.join(temp_dir, "remotion_project")
            source_dir = os.path.join(remotion_dir, "src")
            workspace_dir = os.path.join(temp_dir, "workspace")
            os.makedirs(source_dir)
            os.makedirs(workspace_dir)
            for path in (
                os.path.join(source_dir, "local.json"),
                os.path.join(source_dir, "designSystem.json"),
                os.path.join(source_dir, "scriptData.json"),
                os.path.join(source_dir, "scenesBlueprint.json"),
                os.path.join(source_dir, "soundDesign.json"),
                os.path.join(workspace_dir, "03_concept.json"),
                os.path.join(workspace_dir, "05_storyboard.json"),
            ):
                with open(path, "w", encoding="utf-8") as data_file:
                    json.dump({}, data_file)

            source = """const design = require('./03_concept.json');
const repairedRequire = require('../scenesBlueprint.json');
const workspaceRequire = require('../../workspace/03_concept.json');
const absentRequire = require('./not-created-require.json');
import repairedDesign from '../designSystem.json';
import repairedScript from '../scriptData.json';
import repairedSound from '../soundDesign.json';
import blueprint from './05_storyboard.json';
import local from './local.json';
import absent from './not-created.json';
import { tone as paletteTone } from './not-created-2.json';
"""
            with (
                patch("run_office.REMOTION_DIR", remotion_dir),
                patch("run_office.WORK_DIR", workspace_dir),
                redirect_stdout(StringIO()),
            ):
                sanitized = _sanitize_missing_local_json_imports(source)

        self.assertIn(
            "require('../../workspace/03_concept.json')",
            sanitized,
        )
        self.assertIn(
            "require('./scenesBlueprint.json')",
            sanitized,
        )
        self.assertIn(
            "require('../../workspace/03_concept.json')",
            sanitized,
        )
        self.assertIn(
            "import repairedDesign from './designSystem.json';",
            sanitized,
        )
        self.assertIn(
            "import repairedScript from './scriptData.json';",
            sanitized,
        )
        self.assertIn(
            "import repairedSound from './soundDesign.json';",
            sanitized,
        )
        self.assertIn(
            "const absentRequire = ({} as Record<string, any>);",
            sanitized,
        )
        self.assertIn(
            "from '../../workspace/05_storyboard.json'",
            sanitized,
        )
        self.assertIn("import local from './local.json';", sanitized)
        self.assertIn("const absent: Record<string, any> = {};", sanitized)
        self.assertIn(
            "const { tone: paletteTone } = {} as Record<string, any>;",
            sanitized,
        )
        self.assertNotIn("from './not-created", sanitized)

    def test_remotion_typecheck_runs_before_render_command(self):
        with (
            patch(
                "builtins.open",
                mock_open(read_data="const MainVideo = () => null;"),
            ),
            patch(
                "run_office.subprocess.run",
                return_value=SimpleNamespace(returncode=0, stdout="", stderr=""),
            ) as run,
            patch("run_office._sanitize_workspace_public_asset_references"),
            patch("run_office._sync_remotion_json_assets") as sync_json_assets,
            patch("run_office._validate_remotion_visual_engine") as validate_visual,
        ):
            _typecheck_remotion_project()

        sync_json_assets.assert_called_once()
        validate_visual.assert_called_once_with("const MainVideo = () => null;")
        run.assert_called_once_with(
            "npx tsc --noEmit",
            cwd=REMOTION_DIR,
            shell=True,
            capture_output=True,
            text=True,
        )

    def test_remotion_typecheck_sanitizes_source_before_running_tsc(self):
        source_file = mock_open(
            read_data=(
                "import { BackgroundLayer } from './components/BackgroundLayer';\n"
                "const render = (): JSX.Element => null;\n"
            )
        )

        def verify_sanitized_source(*args, **kwargs):
            written_source = source_file().write.call_args.args[0]
            self.assertNotIn("BackgroundLayer", written_source)
            self.assertIn(": React.ReactElement", written_source)
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        with (
            patch("builtins.open", source_file),
            patch("run_office.os.path.isfile", return_value=False),
            patch("run_office._sanitize_workspace_public_asset_references"),
            patch("run_office._sync_remotion_json_assets"),
            patch("run_office._validate_remotion_visual_engine"),
            patch(
                "run_office.subprocess.run",
                side_effect=verify_sanitized_source,
            ) as run,
        ):
            _typecheck_remotion_project()

        run.assert_called_once()

    def test_remotion_typecheck_repairs_with_bima_and_rechecks(self):
        source_file = mock_open(read_data="const OldMainVideo = () => null;")
        compiler_results = [
            SimpleNamespace(
                returncode=2,
                stdout="",
                stderr="src/MainVideo.tsx(1,1): error TS2322",
            ),
            SimpleNamespace(returncode=0, stdout="", stderr=""),
        ]
        repaired_source = "const Stamp = () => spring({ frame, fps });"

        with (
            patch("builtins.open", source_file),
            patch("run_office._sanitize_workspace_public_asset_references"),
            patch("run_office._sync_remotion_json_assets"),
            patch("run_office._validate_remotion_visual_engine"),
            patch("run_office.subprocess.run", side_effect=compiler_results) as run,
            patch(
                "run_office.run_employee",
                return_value={"clean_tsx_code": repaired_source},
            ) as bima,
        ):
            _typecheck_remotion_project()

        self.assertEqual(run.call_count, 2)
        bima.assert_called_once()
        self.assertEqual(bima.call_args.args[0:2], ("Bima (QC & Render)", "08_bima_qc.md"))
        prompt = bima.call_args.args[2]
        self.assertIn("error TS2322", prompt)
        self.assertIn("const OldMainVideo", prompt)
        self.assertIn("SceneStageCard", prompt)
        self.assertIn("Pertahankan dan gunakan import permanen", prompt)
        self.assertIn("Composition.tsx", prompt)
        self.assertIn("components/SceneStageCard.tsx", prompt)
        self.assertIn("`hero_center`, `stat_gauge`", prompt)
        self.assertIn("extrapolateLeft: 'clamp'", prompt)
        self.assertIn("Record<string, any>", prompt)
        self.assertIn("staticFile('voiceover.mp3')", prompt)
        self.assertTrue(bima.call_args.kwargs["expect_json"])
        self.assertIn("fps: 60", source_file().write.call_args.args[0])

    def test_remotion_typecheck_uses_canonical_after_two_bima_repairs(self):
        source_file = mock_open(read_data="const OldMainVideo = () => null;")
        failure = SimpleNamespace(
            returncode=2,
            stdout="",
            stderr="src/MainVideo.tsx(1,1): error TS2322",
        )
        success = SimpleNamespace(returncode=0, stdout="", stderr="")
        with tempfile.TemporaryDirectory() as temp_remotion_dir:
            src_dir = os.path.join(temp_remotion_dir, "src")
            components_dir = os.path.join(src_dir, "components")
            public_dir = os.path.join(temp_remotion_dir, "public")
            sfx_dir = os.path.join(public_dir, "sfx")
            os.makedirs(components_dir)
            os.makedirs(sfx_dir)
            for comp_name in (
                "Backdrop25D.tsx",
                "TopProgressHeader.tsx",
                "SceneStageCard.tsx",
                "KaraokeSubtitle.tsx",
            ):
                with open(os.path.join(components_dir, comp_name), "w", encoding="utf-8") as handle:
                    handle.write("export {};\n")
            for json_name in (
                "designSystem.json",
                "scriptData.json",
                "scenesBlueprint.json",
                "soundDesign.json",
            ):
                with open(os.path.join(src_dir, json_name), "w", encoding="utf-8") as handle:
                    handle.write("{}\n")
            for rel_path in ("voiceover.mp3", "sfx/pop.wav", "sfx/whoosh.wav"):
                with open(os.path.join(public_dir, rel_path), "wb") as handle:
                    handle.write(b"dummy")

            with (
                patch("run_office.REMOTION_DIR", temp_remotion_dir),
                patch("builtins.open", source_file),
                patch("run_office._sanitize_workspace_public_asset_references"),
                patch("run_office._sync_remotion_json_assets"),
                patch("run_office._validate_remotion_visual_engine"),
                patch(
                    "run_office.subprocess.run",
                    side_effect=[failure, failure, failure, success],
                ) as run,
                patch(
                    "run_office.run_employee",
                    return_value={"clean_tsx_code": "const MainVideo = () => null;"},
                ) as bima,
            ):
                _typecheck_remotion_project()

        self.assertEqual(run.call_count, 4)
        self.assertEqual(bima.call_count, 2)
        self.assertIn(
            "import { SceneStageCard } from './components/SceneStageCard';",
            source_file().write.call_args.args[0],
        )

    def test_remotion_render_typechecks_before_rendering(self):
        order = []
        with (
            patch("run_office.os.makedirs"),
            patch(
                "run_office._typecheck_remotion_project",
                side_effect=lambda: order.append("typecheck"),
            ),
            patch(
                "run_office.subprocess.run",
                side_effect=lambda *args, **kwargs: order.append("render"),
            ) as run,
        ):
            render_final_video("test-project")

        self.assertEqual(order, ["typecheck", "render"])
        self.assertIn("--concurrency=1", run.call_args.args[0])

    def test_remotion_render_reads_concurrency_env_with_safe_default(self):
        with (
            patch.dict(os.environ, {"REMOTION_CONCURRENCY": "4"}),
            patch("run_office.os.makedirs"),
            patch("run_office._typecheck_remotion_project"),
            patch("run_office.subprocess.run") as run,
        ):
            render_final_video("test-project")
        self.assertIn("--concurrency=4", run.call_args.args[0])

        with (
            patch.dict(os.environ, {"REMOTION_CONCURRENCY": "invalid"}),
            patch("run_office.os.makedirs"),
            patch("run_office._typecheck_remotion_project"),
            patch("run_office.subprocess.run") as run_invalid,
        ):
            render_final_video("test-project")
        self.assertIn("--concurrency=1", run_invalid.call_args.args[0])

    def test_remotion_tsconfig_allows_dynamic_json_types(self):
        config_path = os.path.join(REMOTION_DIR, "tsconfig.json")
        with open(config_path, encoding="utf-8") as config_file:
            compiler_options = json.load(config_file)["compilerOptions"]

        self.assertIs(compiler_options["noImplicitAny"], True)
        self.assertIs(compiler_options["noUnusedLocals"], True)
        self.assertIs(compiler_options["noUnusedParameters"], True)

    def test_token_source_log_shows_name_and_length_without_secret(self):
        output = StringIO()
        with (
            patch.dict(
                os.environ,
                {
                    "AZURE_OPENAI_KEY": "azure-key-secret",
                },
            ),
            redirect_stdout(output),
        ):
            log_token_source()

        self.assertIn("Azure OpenAI key source: AZURE_OPENAI_KEY, length: 16", output.getvalue())
        self.assertNotIn("azure-key-secret", output.getvalue())

class SsmlFormattingTests(unittest.TestCase):
    def test_escapes_text_and_adds_breaths_after_sentence_endings(self):
        formatted = _escape_text_with_breath_breaks(
            "Halo & teman. Benar? Ya..."
        )

        self.assertEqual(
            formatted,
            'Halo &amp; teman.<break time="250ms"/> Benar?'
            '<break time="250ms"/> Ya...<break time="250ms"/>',
        )

    def test_adds_breath_after_clause_comma(self):
        self.assertEqual(
            _escape_text_with_breath_breaks("Satu, dua"),
            'Satu,<break time="150ms"/> dua',
        )


if __name__ == "__main__":
    unittest.main()
