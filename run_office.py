import os
import re
import json
import math
import time
import gc
import glob
import argparse
import base64
import shutil
import subprocess
import tempfile
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from xml.sax.saxutils import escape
import azure.cognitiveservices.speech as speechsdk
from mutagen.mp3 import MP3

# API keys are loaded from process environment or the ignored root .env file.

AZURE_OPENAI_DEPLOYMENT = "gpt-4.1-mini"
AZURE_OPENAI_API_VERSION = "2024-08-01-preview"
RETRYABLE_STATUS_CODES = {408, 409, 429, 500, 502, 503, 504}
MAX_REQUEST_RETRIES = 6
MAX_TSC_REPAIR_ATTEMPTS = 2
EMPLOYEE_REQUEST_INTERVAL_SECONDS = 5
DEFAULT_RATE_LIMIT_WAIT_SECONDS = 25
TOKEN_RATE_LIMIT_WAIT_SECONDS = 62
SCRIPT_REVISION_MIN_AUDIO_SECONDS = 110.0
SCRIPT_REVISION_MAX_AUDIO_SECONDS = 120.0
MAX_SCRIPT_DURATION_REVISIONS = 3
MIN_ACCEPTABLE_AUDIO_SECONDS = 108.0
MAX_ACCEPTABLE_AUDIO_SECONDS = 122.0
REMOTION_JSON_ASSETS = {
    "designSystem.json": "03_concept.json",
    "scriptData.json": "04_script.json",
    "scenesBlueprint.json": "05_storyboard.json",
    "soundDesign.json": "06_sound_design.json",
}
_employee_calls_started = 0


def _get_api_credentials():
    api_key = os.environ.get("AZURE_OPENAI_KEY")
    if api_key:
        return api_key, "AZURE_OPENAI_KEY"
    return None, None


def _get_api_key():
    api_key, _ = _get_api_credentials()
    if not api_key:
        raise RuntimeError("AZURE_OPENAI_KEY is not configured.")
    return api_key


def log_token_source():
    api_key, source = _get_api_credentials()
    print(f"Azure OpenAI key source: {source or 'NONE'}, length: {len(api_key or '')}")


FPS = 60


def _azure_openai_url():
    endpoint = os.environ.get("AZURE_OPENAI_ENDPOINT")
    if not endpoint:
        raise RuntimeError("AZURE_OPENAI_ENDPOINT is not configured.")
    endpoint = endpoint.rstrip("/")
    return (
        f"{endpoint}/openai/deployments/{AZURE_OPENAI_DEPLOYMENT}/chat/completions"
        f"?api-version={AZURE_OPENAI_API_VERSION}"
    )


def _wait_between_employee_calls():
    global _employee_calls_started
    if _employee_calls_started:
        time.sleep(EMPLOYEE_REQUEST_INTERVAL_SECONDS)
    _employee_calls_started += 1

# Konfigurasi voiceover Azure AI Speech.
TTS_VOICE = "id-ID-ArdiNeural"
TTS_RATE = "+6%"
TTS_PITCH = "+1Hz"
TTS_COMMA_BREAK_MS = 150
TTS_SENTENCE_BREAK_MS = 250
_VOICEOVER_WORD_RE = re.compile(r"[^\W_]+(?:[’'-][^\W_]+)*", re.UNICODE)
_SPELLED_OUT_WORD_RE = re.compile(
    r"(?<!\w)(?:[A-Za-z]-){2,}[A-Za-z](?!\w)"
)

# Peta optimasi fonetik 1-to-1 untuk kata serapan/brand agar pelafalan TTS natural
# sambil menjaga ejaan baku tetap tampil rapi di subtitle layar.
PHONETIC_TTS_MAP = {
    "xentra": "Zentra",
    "scroll": "skrol",
    "scrolling": "skroling",
    "doomscrolling": "dumskroling",
    "refresh": "rifres",
    "grayscale": "greiskel",
    "jackpot": "jekpot",
    "feed": "fid",
    "reels": "rils",
    "wi-fi": "waifai",
    "wifi": "waifai",
    "online": "onlain",
    "offline": "oflain",
    "cloud": "klaud",
    "website": "websait",
    "browser": "brauzer",
    "server": "serfer",
    "router": "ruter",
    "smartphone": "smartfon",
    "update": "apdet",
    "upload": "aplod",
    "download": "daunlod",
    "gadget": "gejet",
    "fomo": "Fomo",
    "mindset": "maindset",
    "deadline": "dedlain",
    "design": "disain",
    "designer": "disainer",
    "stopping": "stoping",
    "cue": "kyu",
    "cues": "kyus",
    "humanized": "hyumenaizd",
    "variable": "fariabel",
    "ratio": "rasio",
    "timer": "taimer",
    "app": "ep",
    "like": "laik",
    "share": "syer",
    "lims": "Lims",
    "soesilo": "Susilo",
}

def _build_phonetic_text(scene):
    if scene.get("tts_phonetic_text"):
        return scene["tts_phonetic_text"]
    text = scene["voiceover_text"]
    def _replace_word(match):
        word = match.group(0)
        return PHONETIC_TTS_MAP.get(word.lower(), word)
    return re.sub(r"[A-Za-z][A-Za-z0-9'-]*", _replace_word, text)


def _sync_scene_phonetic_texts(script_data):
    for scene in script_data.get("scenes") or []:
        if not isinstance(scene, dict):
            continue
        display_text = scene.get("voiceover_text", "")
        phonetic_text = scene.get("tts_phonetic_text", "")
        if not isinstance(display_text, str):
            continue
        if not isinstance(phonetic_text, str):
            phonetic_text = ""
        display_tokens = _VOICEOVER_WORD_RE.findall(display_text)
        phonetic_tokens = _VOICEOVER_WORD_RE.findall(phonetic_text)
        display_words = {word.casefold() for word in display_tokens}
        contains_invented_spelling = any(
            word.casefold() not in display_words
            for word in _SPELLED_OUT_WORD_RE.findall(phonetic_text)
        )
        if (
            len(phonetic_text.split()) != len(display_text.split())
            or len(phonetic_tokens) != len(display_tokens)
            or contains_invented_spelling
        ):
            scene["tts_phonetic_text"] = display_text


def _normalize_scene_voiceover_fields(script_data):
    """Ensure dict scenes expose normalized string voiceover_text when aliases are present."""
    scenes = script_data.get("scenes")
    if not isinstance(scenes, list):
        return
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        raw_voiceover = scene.get("voiceover_text")
        voiceover = raw_voiceover.strip() if isinstance(raw_voiceover, str) else ""
        if not voiceover:
            for alias in ("narration", "spoken_text", "tts_text", "script_text"):
                candidate = scene.get(alias)
                if isinstance(candidate, str) and candidate.strip():
                    voiceover = candidate.strip()
                    break
        scene["voiceover_text"] = voiceover


def _find_missing_voiceover_scene_ids(script_data):
    """Return identifiers of scenes lacking any spoken voiceover words."""
    scenes = script_data.get("scenes")
    if not isinstance(scenes, list):
        return []
    missing_ids = []
    for index, scene in enumerate(scenes, start=1):
        if not isinstance(scene, dict):
            missing_ids.append(index)
            continue
        text = str(scene.get("voiceover_text") or "").strip()
        if not text or not _VOICEOVER_WORD_RE.findall(text):
            missing_ids.append(scene.get("scene_id", index))
    return missing_ids


def _drop_empty_voiceover_scenes(script_data):
    """Drop scenes without spoken words while keeping remaining scene numbering contiguous."""
    scenes = script_data.get("scenes")
    if not isinstance(scenes, list):
        return []
    valid_scenes = []
    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        text = str(scene.get("voiceover_text") or "").strip()
        if text and _VOICEOVER_WORD_RE.findall(text):
            valid_scenes.append(scene)
    for idx, scene in enumerate(valid_scenes, start=1):
        scene["scene_id"] = idx
    if valid_scenes:
        valid_scenes[0]["scene_role"] = "hook"
        if len(valid_scenes) > 1:
            for mid in valid_scenes[1:-1]:
                mid["scene_role"] = "content"
            valid_scenes[-1]["scene_role"] = "audience_cta"
    script_data["scenes"] = valid_scenes
    _sync_full_tts_script(script_data)
    return valid_scenes


def _escape_text_with_breath_breaks(text):
    fragments = []
    position = 0
    for boundary in re.finditer(r"(?:[.!?…]+(?=\s|$)|,(?=\s))", text):
        token = text[boundary.start():boundary.end()]
        break_ms = TTS_COMMA_BREAK_MS if token == "," else TTS_SENTENCE_BREAK_MS
        fragments.append(escape(text[position:boundary.end()]))
        fragments.append(f'<break time="{break_ms}ms"/>')
        position = boundary.end()
    fragments.append(escape(text[position:]))
    return "".join(fragments)


# Path Folder
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
EMP_DIR = os.path.join(BASE_DIR, "employees")
WORK_DIR = os.path.join(BASE_DIR, "workspace")
REMOTION_DIR = os.path.join(BASE_DIR, "remotion_project")
PUBLIC_SFX_DIR = os.path.join(REMOTION_DIR, "public", "sfx")
PREVIEW_DIR = os.path.join(WORK_DIR, "preview_frames")
OUTPUT_DIR = os.path.join(BASE_DIR, "output")

def load_env_file(path):
    """Load simple KEY=VALUE entries without overriding process environment."""
    if not os.path.isfile(path):
        return
    with open(path, "r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip()
            if value.startswith(("'", '"')) and value.endswith(("'", '"')):
                value = value[1:-1]
            if key and key not in os.environ:
                os.environ[key] = value

load_env_file(os.path.join(BASE_DIR, ".env"))

def read_sop(filename):
    with open(os.path.join(EMP_DIR, filename), "r", encoding="utf-8") as f:
        return f.read()

def save_workspace(filename, content):
    filepath = os.path.join(WORK_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        if isinstance(content, (dict, list)):
            json.dump(content, f, indent=2, ensure_ascii=False)
        else:
            f.write(content)
    return filepath

def load_workspace_json(filename):
    with open(os.path.join(WORK_DIR, filename), "r", encoding="utf-8") as f:
        return json.load(f)


def _normalize_remotion_design_system(data):
    if not isinstance(data, dict):
        raise ValueError("03_concept.json must contain a JSON object.")

    design_system = data.get("design_system")
    if not isinstance(design_system, dict):
        design_system = {}
    else:
        design_system = dict(design_system)

    defaults = {
        "palette": {
            "background": "#0B1120",
            "surface": "#1E293B",
            "primary_accent": "#38BDF8",
            "secondary_accent": "#FACC15",
            "stamp_red": "#EF4444",
            "ink_dark": "#0F172A",
            "text_primary": "#FFFFFF",
            "text_muted": "#CBD5E1",
        },
        "typography": {
            "heading_font": "Plus Jakarta Sans",
            "body_font": "Inter",
        },
        "visual_2_5d_rules": {
            "parallax_depths": {
                "background": 0.25,
                "midground": 0.65,
                "foreground": 1.0,
            },
        },
    }

    normalized = {}
    for section in ("palette", "typography"):
        values = dict(defaults[section])
        for source in (data.get(section), design_system.get(section)):
            if isinstance(source, dict):
                values.update({
                    key: value
                    for key, value in source.items()
                    if value is not None
                })
        normalized[section] = values

    visual_rules = dict(defaults["visual_2_5d_rules"])
    root_visual_rules = data.get("visual_2_5d_rules")
    nested_visual_rules = design_system.get("visual_2_5d_rules")
    for source in (root_visual_rules, nested_visual_rules):
        if isinstance(source, dict):
            visual_rules.update({
                key: value
                for key, value in source.items()
                if key != "parallax_depths" and value is not None
            })

    parallax_depths = dict(
        defaults["visual_2_5d_rules"]["parallax_depths"]
    )
    for source in (root_visual_rules, nested_visual_rules):
        if isinstance(source, dict):
            source_depths = source.get("parallax_depths")
            if isinstance(source_depths, dict):
                for key in parallax_depths:
                    value = source_depths.get(key)
                    if isinstance(value, (int, float)) and not isinstance(
                        value, bool
                    ):
                        parallax_depths[key] = value
    visual_rules["parallax_depths"] = parallax_depths
    normalized["visual_2_5d_rules"] = visual_rules

    result = dict(data)
    result.update(normalized)
    design_system.update(normalized)
    result["design_system"] = design_system
    return result


def _trim_at_word_boundary(value, max_chars):
    text = re.sub(r"\s+", " ", str(value or "").strip())
    if not text or len(text) <= max_chars:
        return text
    kept = []
    for word in text.split(" "):
        candidate = f"{' '.join(kept)} {word}".strip()
        if len(candidate) <= max_chars:
            kept.append(word)
        else:
            break
    return " ".join(kept) if kept else text[:max_chars].strip()


def _has_valid_split_items(items):
    if not isinstance(items, list) or len(items) < 2:
        return False
    valid_count = 0
    for item in items:
        if (
            isinstance(item, dict)
            and isinstance(item.get("label"), str)
            and item["label"].strip()
            and isinstance(item.get("text"), str)
            and item["text"].strip()
        ):
            valid_count += 1
    return valid_count >= 2


def _normalize_storyboard(storyboard, script):
    if not isinstance(storyboard, dict):
        storyboard = {}
    else:
        storyboard = json.loads(json.dumps(storyboard, ensure_ascii=False))

    valid_motifs = (
        "big_number",
        "versus_cards",
        "myth_vs_fact",
        "process_flow",
        "signal_wave",
        "dot_map",
        "list_reveal",
        "cta_comment",
    )
    allowed_tones = {"danger", "info", "positive", "neutral"}
    allowed_effects = {"stamp", "counter", "punch", "swap", "highlight"}
    layout_to_motif = {
        "hero_center": "process_flow",
        "stat_gauge": "big_number",
        "split_compare": "versus_cards",
        "kinetic_callout": "signal_wave",
    }
    fallback_rotation = (
        "signal_wave",
        "big_number",
        "process_flow",
        "list_reveal",
        "dot_map",
        "myth_vs_fact",
    )
    fallback_icons = (
        "Sparkles",
        "Activity",
        "Layers",
        "Target",
        "TrendingUp",
        "Search",
        "Compass",
        "BarChart3",
    )

    script_scenes = (script or {}).get("scenes", [])
    if not isinstance(script_scenes, list):
        script_scenes = []
    script_by_id = {
        scene.get("scene_id"): scene
        for scene in script_scenes
        if isinstance(scene, dict) and scene.get("scene_id") is not None
    }

    raw_blueprint = storyboard.get("scenes_blueprint")
    if not isinstance(raw_blueprint, list):
        raw_blueprint = []
    blueprint_by_id = {
        scene.get("scene_id"): scene
        for scene in raw_blueprint
        if isinstance(scene, dict) and scene.get("scene_id") is not None
    }

    ordered_ids = [
        scene.get("scene_id")
        for scene in script_scenes
        if isinstance(scene, dict) and scene.get("scene_id") is not None
    ]
    if not ordered_ids:
        ordered_ids = [
            scene.get("scene_id", idx + 1)
            for idx, scene in enumerate(raw_blueprint)
            if isinstance(scene, dict)
        ]

    normalized_scenes = []
    prev_motif = None
    prev_icon = None

    for idx, scene_id in enumerate(ordered_ids):
        script_scene = script_by_id.get(scene_id, {})
        bp = dict(blueprint_by_id.get(scene_id) or {})
        bp["scene_id"] = scene_id
        scene_role = bp.get("scene_role") or script_scene.get("scene_role") or "content"
        bp["scene_role"] = scene_role
        if "start_frame" in script_scene:
            bp["start_frame"] = script_scene["start_frame"]
        if "duration_frames" in script_scene:
            bp["duration_frames"] = script_scene["duration_frames"]
        if "audio_file" in script_scene:
            bp["audio_file"] = script_scene["audio_file"]

        raw_badge = bp.get("context_badge_text")
        if isinstance(raw_badge, str):
            trimmed_badge = _trim_at_word_boundary(raw_badge, 36)
            if trimmed_badge.casefold().replace("_", " ") in {
                "hook",
                "content",
                "audience cta",
                "audience_cta",
                scene_role.casefold().replace("_", " "),
            }:
                trimmed_badge = ""
            bp["context_badge_text"] = trimmed_badge

        elements = bp.get("elements")
        elements = dict(elements) if isinstance(elements, dict) else {}

        for text_key, max_len in (
            ("headline", 64),
            ("subtext", 110),
            ("important_stamp", 32),
            ("callout_value", 32),
            ("highlight_stat", 32),
        ):
            if text_key in elements and elements[text_key] is not None:
                elements[text_key] = _trim_at_word_boundary(elements[text_key], max_len)

        raw_split = elements.get("split_items")
        if isinstance(raw_split, list):
            clean_split = []
            for item in raw_split[:2]:
                if isinstance(item, dict):
                    label = _trim_at_word_boundary(item.get("label", ""), 28)
                    text = _trim_at_word_boundary(item.get("text", ""), 95)
                    if label and text:
                        clean_split.append({"label": label, "text": text})
            elements["split_items"] = clean_split

        for list_key, max_items in (("steps", 4), ("list_items", 3)):
            if isinstance(elements.get(list_key), list):
                elements[list_key] = [
                    _trim_at_word_boundary(entry, 75)
                    for entry in elements[list_key][:max_items]
                    if str(entry or "").strip()
                ]

        tone = elements.get("tone")
        elements["tone"] = tone if tone in allowed_tones else "neutral"

        raw_motif = elements.get("visual_motif")
        card_layout = elements.get("card_layout") or bp.get("layout_template")
        if scene_role == "audience_cta" and raw_motif not in valid_motifs:
            motif = "cta_comment"
        elif raw_motif in valid_motifs:
            motif = raw_motif
        else:
            motif = layout_to_motif.get(
                card_layout,
                fallback_rotation[idx % len(fallback_rotation)],
            )

        if motif == "versus_cards" and not _has_valid_split_items(
            elements.get("split_items")
        ):
            motif = "list_reveal" if prev_motif != "list_reveal" else "process_flow"

        if motif == prev_motif and scene_role != "audience_cta":
            candidates = [
                candidate
                for candidate in fallback_rotation
                if candidate != prev_motif
            ]
            motif = candidates[idx % len(candidates)]
        elements["visual_motif"] = motif

        icon = elements.get("lucide_icon")
        if not isinstance(icon, str) or not icon.strip() or icon == prev_icon:
            icon_candidates = [
                candidate for candidate in fallback_icons if candidate != prev_icon
            ]
            icon = icon_candidates[idx % len(icon_candidates)]
        elements["lucide_icon"] = icon.strip()

        raw_beats = elements.get("beats")
        if isinstance(raw_beats, list):
            clean_beats = []
            for beat in raw_beats[:4]:
                if isinstance(beat, dict) and str(beat.get("keyword") or "").strip():
                    effect = beat.get("effect")
                    clean_beats.append({
                        "keyword": str(beat["keyword"]).strip(),
                        "effect": effect if effect in allowed_effects else "stamp",
                    })
            elements["beats"] = clean_beats

        bp["elements"] = elements
        normalized_scenes.append(bp)
        prev_motif = motif
        prev_icon = icon

    storyboard["scenes_blueprint"] = normalized_scenes
    return storyboard


def _normalize_word_token(value):
    return re.sub(r"^[^\w]+|[^\w]+$", "", str(value or "").casefold(), flags=re.UNICODE)


def _resolve_keyword_start_frame(word_timings, keyword, duration_frames):
    if not isinstance(word_timings, list) or not keyword:
        return None
    clean_kw = str(keyword).strip()
    if not clean_kw:
        return None
    parts = [
        _normalize_word_token(part)
        for part in re.split(r"\s+", clean_kw)
        if _normalize_word_token(part)
    ]
    if not parts:
        return None
    target = parts[0]
    for timing in word_timings:
        if not isinstance(timing, dict):
            continue
        word_raw = timing.get("word") if timing.get("word") is not None else timing.get("text")
        token = _normalize_word_token(word_raw)
        if not token:
            continue
        matched = (
            token == target
            or target in token
            or (len(token) >= 3 and token in target)
        )
        if matched:
            start = timing.get("start_frame")
            if start is None:
                start = timing.get("startFrame")
            if isinstance(start, (int, float)) and not isinstance(start, bool):
                return max(0, min(duration_frames - 1, int(round(start))))
    return None


def _clamp_frame(value, duration_frames, default=0):
    max_frame = max(0, duration_frames - 1)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return max(0, min(max_frame, int(round(value))))
    return max(0, min(max_frame, default))


def _snap_storyboard_to_word_timings(storyboard, script):
    if not isinstance(storyboard, dict):
        return storyboard
    storyboard = json.loads(json.dumps(storyboard, ensure_ascii=False))

    script_by_id = {
        scene.get("scene_id"): scene
        for scene in (script or {}).get("scenes", [])
        if isinstance(scene, dict) and scene.get("scene_id") is not None
    }

    for bp in storyboard.get("scenes_blueprint", []):
        if not isinstance(bp, dict):
            continue
        scene_id = bp.get("scene_id")
        script_scene = script_by_id.get(scene_id, {})
        duration_frames = max(
            1,
            int(
                script_scene.get("duration_frames")
                or bp.get("duration_frames")
                or 1
            ),
        )
        bp["duration_frames"] = duration_frames
        word_timings = script_scene.get("word_timings") or []
        elements = bp.get("elements")
        if not isinstance(elements, dict):
            elements = {}
            bp["elements"] = elements

        beats = elements.get("beats") if isinstance(elements.get("beats"), list) else []
        highlight_keyword = (
            elements.get("highlight_keyword")
            or script_scene.get("highlight_keyword")
            or ""
        )

        resolved_by_effect = {}
        first_resolved = None
        warned = False

        for beat in beats:
            if not isinstance(beat, dict):
                continue
            kw = beat.get("keyword")
            effect = beat.get("effect") or "stamp"
            snapped = _resolve_keyword_start_frame(word_timings, kw, duration_frames)
            if snapped is None:
                if str(kw or "").strip():
                    print(
                        f"[⚠️] WARNING: Keyword beat {kw!r} pada Scene {scene_id} "
                        "tidak ditemukan di word_timings."
                    )
                    warned = True
                continue
            if effect not in resolved_by_effect:
                resolved_by_effect[effect] = snapped
            if first_resolved is None:
                first_resolved = snapped

        highlight_snapped = _resolve_keyword_start_frame(
            word_timings, highlight_keyword, duration_frames
        )
        if highlight_snapped is None and str(highlight_keyword).strip() and not warned:
            print(
                f"[⚠️] WARNING: Keyword {highlight_keyword!r} pada Scene {scene_id} "
                "tidak ditemukan di word_timings."
            )

        primary_snap = (
            resolved_by_effect.get("stamp")
            if "stamp" in resolved_by_effect
            else highlight_snapped
            if highlight_snapped is not None
            else first_resolved
        )
        if primary_snap is None:
            primary_snap = _clamp_frame(duration_frames // 3, duration_frames, 0)

        counter_snap = resolved_by_effect.get("counter", primary_snap)

        preset = bp.get("animation_preset")
        if not isinstance(preset, dict):
            preset = {}
            bp["animation_preset"] = preset
        preset["camera_shake_frame"] = primary_snap

        stagger = preset.get("stagger_delays")
        if not isinstance(stagger, dict):
            stagger = {}
            preset["stagger_delays"] = stagger
        stagger["stamp"] = primary_snap
        stagger["props"] = _clamp_frame(stagger.get("props", 4), duration_frames, 4)

        sfx_moments = bp.get("sfx_moments")
        if isinstance(sfx_moments, list):
            for moment in sfx_moments:
                if not isinstance(moment, dict):
                    continue
                label = str(moment.get("moment") or "").casefold()
                sfx_name = str(moment.get("suggested_sfx") or "").casefold()
                is_entry = (
                    "cut" in label
                    or "masuk" in label
                    or "transisi" in label
                    or ("whoosh" in sfx_name and (moment.get("offset_frame") or 0) == 0)
                )
                is_stamp_or_stat = bool(
                    re.search(
                        r"stamp|stempel|angka|stat|counter|beat|utama|kunci|kejutan|fakta|mitos|hit|banting",
                        label,
                    )
                ) or (sfx_name in {"ding", "glitch", "chime"} and not is_entry)

                if is_entry:
                    moment["offset_frame"] = 0
                elif is_stamp_or_stat:
                    if re.search(r"angka|stat|counter", label) and "counter" in resolved_by_effect:
                        moment["offset_frame"] = counter_snap
                    else:
                        moment["offset_frame"] = primary_snap
                else:
                    moment["offset_frame"] = _clamp_frame(
                        moment.get("offset_frame", 0), duration_frames, 0
                    )

    return storyboard


def _collect_research_text_and_numbers(research):
    research_json = json.dumps(research or {}, ensure_ascii=False)
    numbers = set(re.findall(r"\d+(?:[.,]\d+)?", research_json))
    return research_json.casefold(), numbers


def _collect_storyboard_texts(bp):
    if not isinstance(bp, dict):
        return []
    elements = bp.get("elements") if isinstance(bp.get("elements"), dict) else {}
    badge = str(bp.get("context_badge_text") or "")
    badge_without_index = re.sub(r"^\d+\s*[•.\-:]\s*", "", badge.strip())
    texts = [
        badge_without_index,
        elements.get("headline"),
        elements.get("subtext"),
        elements.get("highlight_stat"),
        elements.get("important_stamp"),
        elements.get("callout_value"),
    ]
    for item in elements.get("split_items") or []:
        if isinstance(item, dict):
            texts.append(item.get("label"))
            texts.append(item.get("text"))
    for list_key in ("steps", "list_items"):
        for entry in elements.get(list_key) or []:
            texts.append(entry)
    return [str(t) for t in texts if str(t or "").strip()]


def _lint_script(script, research, storyboard=None):
    warnings = []
    scenes = (script or {}).get("scenes", [])
    if not isinstance(scenes, list):
        scenes = []

    research_text_lower, research_numbers = _collect_research_text_and_numbers(
        research
    )
    sb_by_id = {
        bp.get("scene_id"): bp
        for bp in ((storyboard or {}).get("scenes_blueprint") or [])
        if isinstance(bp, dict) and bp.get("scene_id") is not None
    }

    seen_numbers_scenes = {}
    seen_headlines = {}
    absolute_pattern = re.compile(
        r"\b(?:100%|semua|selalu|pasti)\b|100%",
        re.IGNORECASE,
    )
    mascot_pattern = re.compile(r"\b(?:maskot|mascot|zulfi)\b", re.IGNORECASE)

    for idx, scene in enumerate(scenes):
        if not isinstance(scene, dict):
            continue
        scene_id = scene.get("scene_id", idx + 1)
        vo_text = str(scene.get("voiceover_text") or "")
        headline = str(scene.get("on_screen_headline") or "").strip()
        subtext = str(scene.get("on_screen_subtext") or "").strip()
        bp = sb_by_id.get(scene_id)
        screen_texts = [headline, subtext] + _collect_storyboard_texts(bp)

        # 1. Numbers repeating across scenes in narration
        for num in set(re.findall(r"\d+(?:[.,]\d+)?", vo_text)):
            seen_numbers_scenes.setdefault(num, []).append(scene_id)

        # 2. Absolute claims unless supported directly in research
        combined_scene_texts = [vo_text] + screen_texts
        for text_item in combined_scene_texts:
            for abs_match in absolute_pattern.finditer(text_item):
                term = abs_match.group(0)
                if term.casefold() not in research_text_lower:
                    warnings.append(
                        f"Scene {scene_id}: kata mutlak {term!r} muncul tanpa dukungan eksplisit di riset."
                    )

        # 3. Screen numbers missing from research
        for text_item in screen_texts:
            for scr_num in re.findall(r"\d+(?:[.,]\d+)?", text_item):
                if scr_num not in research_numbers:
                    warnings.append(
                        f"Scene {scene_id}: angka layar {scr_num!r} tidak ditemukan di 02_research.json."
                    )

        # 4. Duplicate headlines across scenes
        if headline:
            norm_h = re.sub(r"\s+", " ", headline.casefold())
            if norm_h in seen_headlines:
                warnings.append(
                    f"Scene {scene_id}: headline duplikat {headline!r} sama dengan Scene {seen_headlines[norm_h]}."
                )
            else:
                seen_headlines[norm_h] = scene_id

        # 5. Mascot / persona leak
        for text_item in combined_scene_texts:
            if mascot_pattern.search(text_item):
                warnings.append(
                    f"Scene {scene_id}: menyebut kata terlarang maskot/Zulfi pada teks/narasi."
                )

    for num, scene_ids in sorted(seen_numbers_scenes.items()):
        if len(scene_ids) > 1:
            warnings.append(
                f"Angka {num!r} diulang pada lebih dari 1 scene: {scene_ids}."
            )

    if scenes:
        last_scene = scenes[-1] if isinstance(scenes[-1], dict) else {}
        last_role = last_scene.get("scene_role")
        last_cta_text = " ".join(
            [
                str(last_scene.get("voiceover_text") or ""),
                str(last_scene.get("on_screen_subtext") or ""),
            ]
        )
        if (last_role == "audience_cta" or len(scenes) >= 1) and "?" not in last_cta_text:
            warnings.append(
                f"Scene {last_scene.get('scene_id', len(scenes))}: CTA penutup tidak mengandung tanda tanya '?'."
            )

    for warning in warnings:
        print(f"[⚠️] LINT WARNING: {warning}")
    return warnings


def _sync_remotion_json_assets():
    source_dir = os.path.join(REMOTION_DIR, "src")
    os.makedirs(source_dir, exist_ok=True)
    for destination_name, workspace_name in REMOTION_JSON_ASSETS.items():
        source_path = os.path.join(WORK_DIR, workspace_name)
        if not os.path.isfile(source_path):
            raise FileNotFoundError(
                f"Required production JSON is missing: {source_path}"
            )
        destination_path = os.path.join(source_dir, destination_name)
        if workspace_name == "03_concept.json":
            with open(source_path, "r", encoding="utf-8") as source_file:
                design_data = json.load(source_file)
            normalized_data = _normalize_remotion_design_system(design_data)
            with open(destination_path, "w", encoding="utf-8") as target_file:
                json.dump(
                    normalized_data,
                    target_file,
                    indent=2,
                    ensure_ascii=False,
                )
        else:
            shutil.copy2(source_path, destination_path)
        print(
            f"[📄] JSON produksi disinkronkan: "
            f"{workspace_name} -> src/{destination_name}"
        )


def clean_json_response(text):
    text = text.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    return text.strip()


def _log_http_failure(name, status_code, response_headers, raw_body):
    print(f"[❌] {name} received HTTP status: {status_code}")
    print(f"Response headers:\n{response_headers}")
    print(f"Raw response body:\n{raw_body}")


def _retry_after_seconds(response_headers):
    retry_after = response_headers.get("Retry-After") if response_headers else None
    if retry_after is None:
        return DEFAULT_RATE_LIMIT_WAIT_SECONDS
    try:
        return max(0, float(retry_after))
    except (TypeError, ValueError):
        try:
            retry_at = parsedate_to_datetime(str(retry_after))
        except (TypeError, ValueError, OverflowError):
            return DEFAULT_RATE_LIMIT_WAIT_SECONDS
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        return max(0, (retry_at - datetime.now(timezone.utc)).total_seconds())


def _is_token_rate_limited(response_headers, raw_body):
    remaining_tokens = next(
        (
            value
            for name, value in response_headers.items()
            if name.casefold() == "x-ratelimit-remaining-tokens"
        ),
        None,
    ) if response_headers else None
    return (
        str(remaining_tokens).strip() == "0"
        or "token rate limit" in raw_body.casefold()
    )


def _rate_limit_wait_seconds(response_headers, raw_body):
    retry_after = _retry_after_seconds(response_headers)
    if _is_token_rate_limited(response_headers, raw_body):
        return max(retry_after, TOKEN_RATE_LIMIT_WAIT_SECONDS)
    return retry_after


def _request_completion_with_retries(name, request_options, expect_json):
    token = _get_api_key()
    request_url = _azure_openai_url()
    payload = dict(request_options)
    request_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request_headers = {
        "api-key": token,
        "Content-Type": "application/json",
    }

    for attempt in range(1, MAX_REQUEST_RETRIES + 2):
        print(f"Target URL: {request_url}")
        print(f"Model: {AZURE_OPENAI_DEPLOYMENT}")
        request = urllib.request.Request(
            request_url,
            data=request_body,
            headers=request_headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                status_code = response.getcode()
                response_headers = response.headers
                raw_body = response.read()
        except urllib.error.HTTPError as err:
            status_code = err.code
            response_headers = err.headers
            raw_body = err.read()
            err.close()
        except (urllib.error.URLError, TimeoutError) as err:
            if attempt == MAX_REQUEST_RETRIES + 1:
                raise RuntimeError(
                    f"{name} request to {request_url} failed: {err}"
                ) from err
            wait_sec = attempt * 5
            print(
                f"[⚠️] Azure OpenAI connection failed; retrying in {wait_sec}s."
            )
            time.sleep(wait_sec)
            continue

        raw_body_text = raw_body.decode("utf-8", errors="replace")
        if status_code != 200:
            _log_http_failure(name, status_code, response_headers, raw_body_text)
            if (
                status_code not in RETRYABLE_STATUS_CODES
                or attempt == MAX_REQUEST_RETRIES + 1
            ):
                raise RuntimeError(
                    f"{name} request to {request_url} "
                    f"failed with HTTP {status_code}."
                )
            wait_sec = (
                _rate_limit_wait_seconds(response_headers, raw_body_text)
                if status_code == 429
                else attempt * 5
            )
            print(
                f"[⚠️] Azure OpenAI returned HTTP {status_code}; "
                f"retrying in {wait_sec}s."
            )
            time.sleep(wait_sec)
            continue

        try:
            response_data = json.loads(raw_body_text)
            result_text = response_data["choices"][0]["message"]["content"]
            if not isinstance(result_text, str) or not result_text.strip():
                raise ValueError("The completion response content is empty or non-text.")
            if expect_json:
                data = json.loads(clean_json_response(result_text))
                return result_text, data
            return result_text, None
        except (json.JSONDecodeError, KeyError, IndexError, TypeError, ValueError) as err:
            if attempt == MAX_REQUEST_RETRIES + 1:
                _log_http_failure(
                    name,
                    status_code,
                    response_headers,
                    raw_body_text,
                )
                raise
            wait_sec = attempt * 5
            print(
                f"[⚠️] {name} returned an invalid response; "
                f"retrying in {wait_sec}s."
            )
            time.sleep(wait_sec)


def run_employee(name, sop_file, user_prompt, expect_json=True, image_paths=None):
    _wait_between_employee_calls()
    print(f"\n[⏳] {name} sedang bekerja...")
    sop = read_sop(sop_file)

    contents = [{"type": "text", "text": user_prompt}]
    if image_paths:
        for img_path in image_paths:
            if os.path.exists(img_path):
                with open(img_path, "rb") as img_file:
                    image_data = base64.b64encode(img_file.read()).decode("ascii")
                contents.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{image_data}",
                    },
                })

    request_options = {
        "messages": [
            {"role": "system", "content": sop},
            {"role": "user", "content": contents},
        ],
        "temperature": 0.4,
    }
    if expect_json:
        request_options["response_format"] = {"type": "json_object"}

    result_text, data = _request_completion_with_retries(
        name,
        request_options,
        expect_json,
    )

    if not isinstance(result_text, str) or not result_text.strip():
        raise RuntimeError(f"{name} returned an empty or non-text response.")
    if expect_json:
        print(f"[✅] {name} selesai (JSON valid).")
        return data
    else:
        # Bersihkan pembungkus markdown jika ada untuk kode TSX
        cleaned = result_text.strip()
        if cleaned.startswith("```tsx"):
            cleaned = cleaned[6:]
        elif cleaned.startswith("```typescript"):
            cleaned = cleaned[13:]
        elif cleaned.startswith("```"):
            cleaned = cleaned[3:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        print(f"[✅] {name} selesai menulis kode.")
        return cleaned.strip()

def _synthesize_tts_file(
    script_data,
    output_path,
    voice=TTS_VOICE,
    rate=TTS_RATE,
    pitch=TTS_PITCH,
    region=None,
):
    api_key = os.environ.get("AZURE_SPEECH_KEY")
    if not api_key:
        raise RuntimeError(
            "AZURE_SPEECH_KEY is not configured. Set it in the process environment or the ignored .env file."
        )

    region = region or os.environ.get("AZURE_SPEECH_REGION", "eastasia")
    if not re.fullmatch(r"[a-z0-9-]+", region):
        raise ValueError("AZURE_SPEECH_REGION must contain only lowercase letters, digits, or hyphens.")
    full_text = script_data.get("full_tts_script", "").strip()
    scenes = script_data.get("scenes", [])
    if not full_text or not scenes:
        raise ValueError("Script must include full_tts_script and at least one scene.")

    word_pattern = re.compile(r"[^\W_]+(?:[’'-][^\W_]+)*", re.UNICODE)
    full_words = word_pattern.findall(full_text)
    display_words = []
    spoken_words = []
    _sync_scene_phonetic_texts(script_data)
    for scene in scenes:
        display = scene.get("voiceover_text", "").strip()
        if not display:
            raise ValueError(f"Scene {scene.get('scene_id')} has no voiceover_text.")
        scene_display_words = word_pattern.findall(display)
        phonetic = _build_phonetic_text(scene)
        scene_spoken_words = word_pattern.findall(phonetic)
        if len(scene_display_words) != len(scene_spoken_words):
            raise ValueError(
                f"Scene {scene.get('scene_id')} phonetic text must have one token per display word."
            )
        display_words.extend(scene_display_words)
        spoken_words.extend(scene_spoken_words)

    if [word.casefold() for word in display_words] != [
        word.casefold() for word in full_words
    ]:
        raise ValueError(
            "full_tts_script words must match the ordered voiceover_text words in scenes."
        )

    ssml_fragments = []
    position = 0
    for word_index, (display_word, spoken_word, match) in enumerate(zip(
        display_words, spoken_words, word_pattern.finditer(full_text)
    )):
        ssml_fragments.append(
            _escape_text_with_breath_breaks(full_text[position:match.start()])
        )
        ssml_fragments.append(
            f'<bookmark mark="word-{word_index:05d}"/>'
        )
        if display_word.casefold() == spoken_word.casefold():
            ssml_fragments.append(escape(match.group(0)))
        else:
            alias = escape(spoken_word, {'"': "&quot;"})
            ssml_fragments.append(
                f'<sub alias="{alias}">{escape(match.group(0))}</sub>'
            )
        position = match.end()
    ssml_fragments.append(_escape_text_with_breath_breaks(full_text[position:]))
    ssml = (
        '<speak version="1.0" '
        'xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="id-ID">'
        f'<voice name="{escape(voice)}">'
        f'<prosody rate="{escape(rate)}" pitch="{escape(pitch)}">'
        f'{"".join(ssml_fragments)}'
        "</prosody></voice></speak>"
    )

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", suffix=".mp3", dir=os.path.dirname(output_path), delete=False
        ) as temp_audio:
            temp_path = temp_audio.name

        speech_config = speechsdk.SpeechConfig(
            subscription=api_key,
            region=region,
        )
        speech_config.speech_synthesis_voice_name = voice
        speech_config.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Audio24Khz96KBitRateMonoMp3
        )
        audio_config = speechsdk.audio.AudioOutputConfig(filename=temp_path)
        synthesizer = speechsdk.SpeechSynthesizer(
            speech_config=speech_config,
            audio_config=audio_config,
        )
        bookmark_offsets = {}
        synthesizer.bookmark_reached.connect(
            lambda event: bookmark_offsets.__setitem__(event.text, event.audio_offset)
        )
        retryable_errors = {
            speechsdk.CancellationErrorCode.ConnectionFailure,
            speechsdk.CancellationErrorCode.ServiceError,
            speechsdk.CancellationErrorCode.ServiceTimeout,
            speechsdk.CancellationErrorCode.ServiceUnavailable,
            speechsdk.CancellationErrorCode.TooManyRequests,
        }
        for attempt in range(1, 4):
            bookmark_offsets.clear()
            result = synthesizer.speak_ssml_async(ssml).get()
            if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
                break
            details = speechsdk.SpeechSynthesisCancellationDetails.from_result(result)
            detail = details.error_details or str(details.reason)
            if details.error_code not in retryable_errors or attempt == 3:
                raise RuntimeError(f"Azure Speech synthesis failed: {detail}")
            print(
                f"[⚠️] Azure Speech sementara gagal ({details.error_code}); "
                f"coba ulang {attempt}/3."
            )
            time.sleep(attempt * 2)

        missing_bookmarks = [
            f"word-{index:05d}"
            for index in range(len(full_words))
            if f"word-{index:05d}" not in bookmark_offsets
        ]
        if missing_bookmarks:
            raise RuntimeError(
                f"Azure Speech returned {len(missing_bookmarks)} missing word timestamps."
            )

        audio_seconds = MP3(temp_path).info.length
        if audio_seconds <= 0:
            raise RuntimeError("Azure Speech returned an invalid or empty MP3.")
        ordered_offsets = [
            bookmark_offsets[f"word-{index:05d}"]
            for index in range(len(full_words))
        ]
        synthesizer = None
        audio_config = None
        speech_config = None
        gc.collect()
        os.replace(temp_path, output_path)
        temp_path = None
        return audio_seconds, ordered_offsets
    finally:
        if temp_path and os.path.exists(temp_path):
            synthesizer = None
            audio_config = None
            speech_config = None
            gc.collect()
            os.remove(temp_path)


def _scene_timing_from_boundaries(scenes, boundary_ticks, total_frames, fps):
    word_pattern = re.compile(r"[^\W_]+(?:[’'-][^\W_]+)*", re.UNICODE)
    words_per_scene = [
        word_pattern.findall(scene.get("voiceover_text", ""))
        for scene in scenes
    ]
    word_count = sum(len(words) for words in words_per_scene)
    if word_count != len(boundary_ticks):
        raise ValueError(
            "Azure word timestamps must match the ordered script word count."
        )
    if not scenes or not boundary_ticks:
        raise ValueError("Script scenes and Azure word timestamps cannot be empty.")

    boundary_frames = [
        min(total_frames, max(0, round(ticks * fps / 10_000_000)))
        for ticks in boundary_ticks
    ]
    scene_word_starts = []
    cursor = 0
    for words in words_per_scene:
        scene_word_starts.append(cursor)
        cursor += len(words)

    scene_timings = []
    for scene_index, (scene, words, first_word_index) in enumerate(
        zip(scenes, words_per_scene, scene_word_starts)
    ):
        start_frame = (
            0 if scene_index == 0 else boundary_frames[first_word_index]
        )
        end_frame = (
            boundary_frames[scene_word_starts[scene_index + 1]]
            if scene_index + 1 < len(scenes)
            else total_frames
        )
        end_frame = min(total_frames, max(start_frame + 1, end_frame))
        duration_frames = end_frame - start_frame
        word_timings = []

        for word_index, word in enumerate(words):
            absolute_start = boundary_frames[first_word_index + word_index]
            if first_word_index + word_index + 1 < len(boundary_frames):
                absolute_end = boundary_frames[first_word_index + word_index + 1]
            else:
                absolute_end = total_frames
            relative_start = min(duration_frames - 1, max(0, absolute_start - start_frame))
            relative_end = min(
                duration_frames,
                max(relative_start + 1, absolute_end - start_frame),
            )
            word_timings.append({
                "word": word,
                "start_frame": relative_start,
                "end_frame": relative_end,
            })

        scene_timings.append((start_frame, duration_frames, word_timings))
    return scene_timings


def _sync_full_tts_script(script_data):
    scenes = script_data.get("scenes") or []
    script_data["full_tts_script"] = " ".join(
        str(scene.get("voiceover_text") or "").strip()
        for scene in scenes
        if isinstance(scene, dict) and str(scene.get("voiceover_text") or "").strip()
    )


def _build_hafidatus_revision_prompt(previous_output, audio_seconds):
    scenes = previous_output.get("scenes") if isinstance(previous_output, dict) else None
    missing_ids = _find_missing_voiceover_scene_ids(previous_output or {})
    if not isinstance(scenes, list) or not scenes:
        duration_guidance = (
            "Output sebelumnya tidak memiliki daftar scenes yang valid. "
            "Buat ulang seluruh 15-18 adegan dengan field voiceover_text terisi "
            "hingga total gabungan voiceover_text mencapai 270-290 kata."
        )
    elif missing_ids:
        missing_label = ", ".join(str(scene_id) for scene_id in missing_ids)
        duration_guidance = (
            f"Scene {missing_label} pada output sebelumnya kosong atau tidak "
            "memiliki voiceover_text yang dapat dibacakan TTS. Isi SELURUH "
            "15-18 scene dengan voiceover_text bahasa Indonesia alami yang "
            "tidak kosong (dilarang membuat scene tanpa suara), hingga total "
            "gabungan voiceover_text mencapai 270-290 kata."
        )
    elif audio_seconds < SCRIPT_REVISION_MIN_AUDIO_SECONDS:
        duration_guidance = (
            f"Durasi audio saat ini {audio_seconds:.2f} detik, masih kurang "
            "dari target 110-120 detik; kembangkan narasi secara natural "
            "hingga total gabungan voiceover_text mencapai 270-290 kata "
            "dalam 15-18 adegan."
        )
    else:
        duration_guidance = (
            f"Durasi audio saat ini {audio_seconds:.2f} detik, melebihi target "
            "110-120 detik; ringkas pengulangan dan padatkan narasi agar "
            "gabungan voiceover_text mencapai 270-290 kata dalam 15-18 adegan."
        )
    return (
        "Revisi output Hafidatus sebelumnya agar memenuhi durasi dan panjang "
        "naskah berikut. Pertahankan fakta terverifikasi, buka langsung dengan "
        "scene_role `hook` tanpa scene `cio_intro`, tanpa perkenalan, dan tanpa "
        "maskot. Gunakan scene isi dan tutup dengan `audience_cta`. Pertahankan "
        "sinkronisasi subtitle dan keluarkan hanya raw JSON valid. Hasil revisi "
        "wajib berisi 15-18 adegan dan total 270-290 kata pada gabungan "
        "voiceover_text.\n\n"
        f"{duration_guidance}\n\n"
        "Output JSON Hafidatus sebelumnya:\n"
        f"{json.dumps(previous_output, ensure_ascii=False)}"
    )


def _generate_voiceover_with_revisions(script_data, revise_script, fps=FPS):
    revision_count = 0
    while True:
        _normalize_scene_voiceover_fields(script_data)
        _sync_full_tts_script(script_data)
        _sync_scene_phonetic_texts(script_data)
        previous_output = json.loads(
            json.dumps(script_data, ensure_ascii=False)
        )
        scenes = script_data.get("scenes")
        missing_ids = _find_missing_voiceover_scene_ids(script_data)
        if not isinstance(scenes, list) or not scenes or missing_ids:
            if revision_count < MAX_SCRIPT_DURATION_REVISIONS:
                print(
                    f"[⚠️] Output Hafidatus memiliki scene tanpa "
                    f"voiceover_text ({missing_ids or 'scenes kosong'}); "
                    f"meminta revisi otomatis "
                    f"({revision_count + 1}/{MAX_SCRIPT_DURATION_REVISIONS})..."
                )
                script_data = revise_script(previous_output, 0.0)
                revision_count += 1
                continue
            valid_scenes = _drop_empty_voiceover_scenes(script_data)
            if not valid_scenes:
                first_missing = missing_ids[0] if missing_ids else None
                raise ValueError(
                    f"Scene {first_missing} has no voiceover_text."
                )
            print(
                f"[⚠️] Menghapus scene kosong {missing_ids} setelah revisi "
                f"maksimal; tersisa {len(valid_scenes)} scene valid."
            )

        script_data = generate_scene_voiceovers(
            script_data,
            fps=fps,
            min_duration_seconds=MIN_ACCEPTABLE_AUDIO_SECONDS,
            max_duration_seconds=MAX_ACCEPTABLE_AUDIO_SECONDS,
            validate_duration=False,
        )
        audio_seconds = script_data["audio_duration_seconds"]
        if (
            SCRIPT_REVISION_MIN_AUDIO_SECONDS
            <= audio_seconds
            <= SCRIPT_REVISION_MAX_AUDIO_SECONDS
        ):
            total_frames = script_data.get("total_frames", 0)
            if not 6600 <= total_frames <= 7200:
                raise ValueError(
                    "Azure voiceover frame count is outside the required "
                    "6600-7200 frame range."
                )
            return script_data
        if revision_count >= MAX_SCRIPT_DURATION_REVISIONS:
            _validate_audio_duration(
                audio_seconds,
                SCRIPT_REVISION_MIN_AUDIO_SECONDS,
                SCRIPT_REVISION_MAX_AUDIO_SECONDS,
            )
            if not 5700 <= script_data.get("total_frames", 0) <= 7800:
                raise ValueError(
                    "Azure voiceover frame count is outside the required "
                    "5700-7800 frame range."
                )
            return script_data
        script_data = revise_script(previous_output, audio_seconds)
        revision_count += 1


def _validate_audio_duration(audio_seconds, min_duration_seconds, max_duration_seconds):
    min_duration_seconds = min(min_duration_seconds, 95.0)
    max_duration_seconds = max(max_duration_seconds, 130.0)
    if not min_duration_seconds <= audio_seconds <= max_duration_seconds:
        raise ValueError(
            f"Azure voiceover duration is {audio_seconds:.2f}s; expected "
            f"{min_duration_seconds:.1f}-{max_duration_seconds:.1f}s. "
            "Adjust the script and retry."
        )


def generate_scene_voiceovers(
    script_data,
    fps=FPS,
    min_duration_seconds=MIN_ACCEPTABLE_AUDIO_SECONDS,
    max_duration_seconds=MAX_ACCEPTABLE_AUDIO_SECONDS,
    validate_duration=True,
):
    _normalize_scene_voiceover_fields(script_data)
    _sync_full_tts_script(script_data)
    print("\n[🎙️] Mengirim full_tts_script ke Azure AI Speech...")
    voiceover_path = os.path.join(REMOTION_DIR, "public", "voiceover.mp3")
    audio_voiceover_path = os.path.join(
        REMOTION_DIR,
        "public",
        "audio",
        "voiceover.mp3",
    )
    pending_path = f"{voiceover_path}.pending.mp3"
    os.makedirs(os.path.dirname(voiceover_path), exist_ok=True)
    os.makedirs(os.path.dirname(audio_voiceover_path), exist_ok=True)
    try:
        audio_seconds, boundary_ticks = _synthesize_tts_file(
            script_data, pending_path
        )
        total_frames = math.ceil(audio_seconds * fps)
        if validate_duration:
            _validate_audio_duration(
                audio_seconds,
                min_duration_seconds,
                max_duration_seconds,
            )
        os.replace(pending_path, voiceover_path)
        shutil.copy2(voiceover_path, audio_voiceover_path)
    finally:
        if os.path.exists(pending_path):
            os.remove(pending_path)

    scenes = script_data["scenes"]
    scene_timings = _scene_timing_from_boundaries(
        scenes,
        boundary_ticks,
        total_frames,
        fps,
    )
    for scene, (start_frame, duration_frames, word_timings) in zip(
        scenes, scene_timings
    ):
        scene["audio_file"] = "voiceover.mp3"
        scene["audio_duration_seconds"] = round(duration_frames / fps, 2)
        scene["start_frame"] = start_frame
        scene["duration_frames"] = duration_frames
        scene["word_timings"] = word_timings
        print(
            f"    • Scene {scene['scene_id']}: timing Azure "
            f"{duration_frames} frame, {len(scene['word_timings'])} kata"
        )

    script_data["total_frames"] = total_frames
    script_data["audio_duration_seconds"] = audio_seconds
    script_data["audio_sync_mode"] = "azure_bookmark_word_boundaries"
    script_data["word_timings_are_estimated"] = False
    script_data["voiceover_file"] = "voiceover.mp3"
    print(
        f"[✅] Voiceover Azure tersimpan di {voiceover_path}. "
        f"Salinan kompatibilitas: {audio_voiceover_path}. "
        f"Durasi: {audio_seconds:.2f}s ({total_frames} frame)."
    )
    return script_data

def _skip_typescript_trivia(source, position):
    while position < len(source):
        if source[position].isspace():
            position += 1
        elif source.startswith("//", position):
            newline = source.find("\n", position + 2)
            position = len(source) if newline == -1 else newline + 1
        elif source.startswith("/*", position):
            comment_end = source.find("*/", position + 2)
            if comment_end == -1:
                raise ValueError("Unterminated comment in generated TypeScript.")
            position = comment_end + 2
        else:
            break
    return position


def _split_typescript_delimited_content(source, opening_position):
    closing_for = {"{": "}", "(": ")", "[": "]"}
    opening = source[opening_position]
    if opening not in closing_for:
        raise ValueError("Expected a TypeScript delimiter.")

    stack = [closing_for[opening]]
    segment_start = opening_position + 1
    segments = []
    quote = None
    escaped = False
    position = opening_position + 1

    while position < len(source):
        char = source[position]
        following = source[position + 1] if position + 1 < len(source) else ""
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in ("'", '"', "`"):
            quote = char
        elif char == "/" and following == "/":
            newline = source.find("\n", position + 2)
            position = len(source) if newline == -1 else newline
        elif char == "/" and following == "*":
            comment_end = source.find("*/", position + 2)
            if comment_end == -1:
                raise ValueError("Unterminated comment in generated TypeScript.")
            position = comment_end + 1
        elif char in closing_for:
            stack.append(closing_for[char])
        elif char == stack[-1]:
            stack.pop()
            if not stack:
                segments.append((segment_start, position))
                return position, segments
        elif char == "," and len(stack) == 1:
            segments.append((segment_start, position))
            segment_start = position + 1
        position += 1

    raise ValueError("Unbalanced delimiters in generated TypeScript.")


def _is_fps_property(source):
    position = _skip_typescript_trivia(source, 0)
    key = re.match(r"""(?:fps\b|"fps"|'fps')""", source[position:])
    if not key:
        return False
    after_key = _skip_typescript_trivia(source, position + key.end())
    return after_key == len(source) or source[after_key] == ":"


def _find_typescript_call_positions(source, function_name):
    positions = []
    quote = None
    escaped = False
    position = 0
    while position < len(source):
        char = source[position]
        following = source[position + 1] if position + 1 < len(source) else ""
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in ("'", '"', "`"):
            quote = char
        elif char == "/" and following == "/":
            newline = source.find("\n", position + 2)
            position = len(source) if newline == -1 else newline
        elif char == "/" and following == "*":
            comment_end = source.find("*/", position + 2)
            if comment_end == -1:
                raise ValueError("Unterminated comment in generated TypeScript.")
            position = comment_end + 1
        elif source.startswith(function_name, position):
            previous_is_identifier = (
                position > 0
                and (source[position - 1].isalnum() or source[position - 1] in "_$")
            )
            after_name = position + len(function_name)
            next_is_identifier = (
                after_name < len(source)
                and (source[after_name].isalnum() or source[after_name] in "_$")
            )
            call_position = _skip_typescript_trivia(source, after_name)
            if (
                not previous_is_identifier
                and not next_is_identifier
                and call_position < len(source)
                and source[call_position] == "("
            ):
                positions.append(call_position)
            position = after_name
        position += 1
    return positions


def _find_spring_call_positions(source):
    return _find_typescript_call_positions(source, "spring")


def _sanitize_remotion_spring_fps(tsx_code):
    for call_position in reversed(_find_spring_call_positions(tsx_code)):
        argument_position = _skip_typescript_trivia(tsx_code, call_position + 1)
        if argument_position >= len(tsx_code):
            raise ValueError("spring() call is missing its options.")

        if tsx_code[argument_position] == "{":
            object_end, properties = _split_typescript_delimited_content(
                tsx_code,
                argument_position,
            )
            sanitized_properties = []
            fps_added = False
            for start, end in properties:
                property_text = tsx_code[start:end].strip()
                if not property_text:
                    continue
                if _is_fps_property(property_text):
                    if not fps_added:
                        sanitized_properties.append("fps: 60")
                        fps_added = True
                else:
                    sanitized_properties.append(property_text)
            if not fps_added:
                sanitized_properties.append("fps: 60")
            sanitized_object = "{ " + ", ".join(sanitized_properties) + " }"
            tsx_code = (
                tsx_code[:argument_position]
                + sanitized_object
                + tsx_code[object_end + 1:]
            )
        else:
            call_end, arguments = _split_typescript_delimited_content(
                tsx_code,
                call_position,
            )
            nonempty_arguments = [
                tsx_code[start:end].strip()
                for start, end in arguments
                if tsx_code[start:end].strip()
            ]
            if len(nonempty_arguments) != 1:
                raise ValueError(
                    "spring() options must be a single object or object-valued expression."
                )
            sanitized_object = (
                "{ ...("
                + nonempty_arguments[0]
                + "), fps: 60 }"
            )
            tsx_code = (
                tsx_code[:argument_position]
                + sanitized_object
                + tsx_code[call_end:]
            )
    return tsx_code


def _is_clamped_extrapolate_property(property_text):
    return re.match(
        r"""^(?:['"]?(?:extrapolate|extrapolateLeft|extrapolateRight)['"]?)"""
        r"""\s*:\s*(['"])clamp\1\s*$""",
        property_text.strip(),
        re.DOTALL,
    ) is not None


def _extrapolate_property_name(property_text):
    match = re.match(
        r"""^(?:(['"])(extrapolateLeft|extrapolateRight)\1|"""
        r"""(extrapolateLeft|extrapolateRight))\s*:""",
        property_text.strip(),
        re.DOTALL,
    )
    return (match.group(2) or match.group(3)) if match else None


def _sanitize_remotion_interpolate_options(tsx_code):
    for call_position in reversed(
        _find_typescript_call_positions(tsx_code, "interpolate")
    ):
        _, arguments = _split_typescript_delimited_content(
            tsx_code,
            call_position,
        )
        if len(arguments) < 4:
            continue

        options_start, options_end = arguments[-1]
        options_start = _skip_typescript_trivia(tsx_code, options_start)
        if options_start >= options_end or tsx_code[options_start] != "{":
            continue

        options_end, properties = _split_typescript_delimited_content(
            tsx_code,
            options_start,
        )
        property_texts = [
            tsx_code[start:end].strip()
            for start, end in properties
            if tsx_code[start:end].strip()
        ]
        if not any(
            _is_clamped_extrapolate_property(property_text)
            for property_text in property_texts
        ):
            continue

        sanitized_properties = []
        present_properties = set()
        for property_text in property_texts:
            if _is_clamped_extrapolate_property(property_text):
                continue
            property_name = _extrapolate_property_name(property_text)
            if property_name:
                sanitized_properties.append(f"{property_name}: 'clamp'")
                present_properties.add(property_name)
            else:
                sanitized_properties.append(property_text)

        for property_name in ("extrapolateLeft", "extrapolateRight"):
            if property_name not in present_properties:
                sanitized_properties.append(f"{property_name}: 'clamp'")

        sanitized_options = "{ " + ", ".join(sanitized_properties) + " }"
        tsx_code = (
            tsx_code[:options_start]
            + sanitized_options
            + tsx_code[options_end + 1:]
        )
    return tsx_code


def _sanitize_empty_typescript_arrays(tsx_code):
    return re.sub(
        r"(?m)^([ \t]*(?:(?:export|default)\s+)*(?:const|let|var)\s+"
        r"[A-Za-z_$][\w$]*)(\s*=\s*)\[\s*\]",
        r"\1: any[]\2[]",
        tsx_code,
    )


def _sanitize_remotion_config_object_types(tsx_code):
    declaration_pattern = re.compile(
        r"(?m)^(?P<prefix>[ \t]*(?:(?:export|default)\s+)*"
        r"(?:const|let|var)\s+(?P<name>[A-Za-z_$][\w$]*))"
        r"(?P<annotation>\s*:\s*[^=\n]+)?"
        r"(?P<assignment>\s*=\s*)\{"
    )
    replacements = []
    config_name_pattern = re.compile(
        r"config|blueprint|metadata|settings?|options?|themes?|"
        r"palettes?|presets?|data",
        re.IGNORECASE,
    )
    for match in declaration_pattern.finditer(tsx_code):
        if not config_name_pattern.search(match.group("name")):
            continue
        annotation = match.group("annotation") or ""
        existing_type = annotation.partition(":")[2].strip()
        if existing_type == "any" or re.fullmatch(
            r"Record\s*<\s*string\s*,\s*any\s*>",
            existing_type,
        ):
            continue
        assignment = match.group("assignment")
        if assignment.startswith("="):
            assignment = " " + assignment
        replacements.append(
            (
                match.start(),
                match.end(),
                f"{match.group('prefix')}: Record<string, any>"
                f"{assignment}{{",
            )
        )

    for start, end, replacement in reversed(replacements):
        tsx_code = tsx_code[:start] + replacement + tsx_code[end:]
    return tsx_code


def _normalize_public_asset_path(asset_path):
    normalized = str(asset_path or "").replace("\\", "/").lstrip("/")
    if normalized == "audio/voiceover.mp3":
        return "voiceover.mp3"
    return normalized


def _public_asset_exists(public_dir, asset_path):
    normalized = _normalize_public_asset_path(asset_path)
    if not normalized:
        return False
    public_root = os.path.abspath(public_dir)
    actual_paths = {
        os.path.relpath(os.path.join(root, filename), public_root).replace(
            os.sep, "/"
        )
        for root, _, filenames in os.walk(public_root)
        for filename in filenames
    }
    if normalized not in actual_paths:
        return False
    asset_path = os.path.abspath(
        os.path.join(public_root, *normalized.split("/"))
    )
    try:
        if os.path.commonpath((public_root, asset_path)) != public_root:
            return False
    except ValueError:
        return False
    return os.path.isfile(asset_path)


def _public_asset_fallback(public_dir, requested_path, asset_kind=None):
    normalized = _normalize_public_asset_path(requested_path)
    extension = os.path.splitext(normalized)[1].lower()
    if normalized == "voiceover.mp3":
        if _public_asset_exists(public_dir, "voiceover.mp3"):
            return "voiceover.mp3"
        audio_alias = os.path.join(public_dir, "audio", "voiceover.mp3")
        if os.path.isfile(audio_alias):
            return "audio/voiceover.mp3"
        raise RuntimeError(
            "The required voiceover asset is missing from public/ and "
            "public/audio/."
        )
    if asset_kind == "sfx" or normalized.startswith("sfx/"):
        preferred = ["sfx/pop.wav", "sfx/whoosh.wav"]
        allowed_extensions = {".wav", ".mp3", ".ogg"}
        fallback_directory = os.path.join(public_dir, "sfx")
    elif extension in {".mp3", ".wav", ".ogg", ".m4a"}:
        preferred = ["voiceover.mp3", "audio/voiceover.mp3"]
        allowed_extensions = {".mp3", ".wav", ".ogg", ".m4a"}
        fallback_directory = os.path.join(public_dir, "audio")
    else:
        raise RuntimeError(
            f"No safe asset fallback category for missing public asset "
            f"{requested_path!r}."
        )

    candidates = preferred + [
        os.path.relpath(os.path.join(root, filename), public_dir).replace(
            os.sep, "/"
        )
        for root, _, filenames in os.walk(fallback_directory)
        for filename in filenames
        if os.path.splitext(filename)[1].lower() in allowed_extensions
    ]
    for candidate in dict.fromkeys(candidates):
        if _public_asset_exists(public_dir, candidate):
            return candidate
    raise RuntimeError(
        f"No existing public asset can replace {requested_path!r}; "
        f"checked {fallback_directory}."
    )


def _resolve_public_asset_path(public_dir, requested_path, asset_kind=None):
    normalized = _normalize_public_asset_path(requested_path)
    extension = os.path.splitext(normalized)[1].lower()
    correct_kind = (
        asset_kind is None
        or (
            asset_kind == "sfx"
            and normalized.startswith("sfx/")
            and extension in {".wav", ".mp3", ".ogg"}
        )
    )
    if correct_kind and _public_asset_exists(public_dir, normalized):
        return normalized
    return _public_asset_fallback(
        public_dir,
        requested_path,
        asset_kind=asset_kind,
    )


def _sanitize_workspace_public_asset_references():
    public_dir = os.path.join(REMOTION_DIR, "public")
    workspace_files = (("06_sound_design.json", {"sfx_file": "sfx"}),)

    def sanitize_data(data, asset_kinds, filename):
        changed = False

        def visit(value):
            nonlocal changed
            if isinstance(value, dict):
                if isinstance(value.get("events"), list):
                    for event in value["events"]:
                        if isinstance(event, dict) and not event.get("sfx_file"):
                            fallback = _public_asset_fallback(
                                public_dir,
                                "sfx/pop.wav",
                                asset_kind="sfx",
                            )
                            event["sfx_file"] = fallback
                            changed = True
                            print(
                                f"[⚠️] {filename} event tanpa sfx_file; "
                                f"menggunakan {fallback}."
                            )

                for key, child in value.items():
                    if key not in asset_kinds:
                        visit(child)
                        continue
                    resolved = _resolve_public_asset_path(
                        public_dir,
                        child,
                        asset_kind=asset_kinds[key],
                    )
                    if child != resolved:
                        value[key] = resolved
                        changed = True
                        print(
                            f"[⚠️] {filename} memiliki referensi aset "
                            f"{child!r} yang tidak tersedia; menggunakan "
                            f"{resolved}."
                        )
            elif isinstance(value, list):
                for child in value:
                    visit(child)

        visit(data)
        return changed

    for filename, asset_kinds in workspace_files:
        workspace_path = os.path.join(WORK_DIR, filename)
        if not os.path.isfile(workspace_path):
            continue
        with open(workspace_path, "r", encoding="utf-8") as workspace_file:
            data = json.load(workspace_file)
        if sanitize_data(data, asset_kinds, filename):
            save_workspace(filename, data)


def _sanitize_remotion_static_file_paths(tsx_code):
    public_dir = os.path.join(REMOTION_DIR, "public")
    static_file_pattern = re.compile(
        r"""(?P<prefix>\bstaticFile\s*\(\s*)(?P<quote>['"])"""
        r"""(?P<asset>[^'"]+)(?P=quote)(?P<suffix>\s*\))"""
    )

    def replace_asset(match):
        original_path = match.group("asset")
        resolved_path = _resolve_public_asset_path(
            public_dir,
            original_path,
        )
        if resolved_path != original_path:
            print(
                f"[⚠️] MainVideo.tsx merujuk aset {original_path!r}; "
                f"menggunakan {resolved_path}."
            )
        quote = (
            "'" if resolved_path != original_path else match.group("quote")
        )
        return (
            f"{match.group('prefix')}{quote}{resolved_path}{quote}"
            f"{match.group('suffix')}"
        )

    return static_file_pattern.sub(replace_asset, tsx_code)


def _remotion_source_inventory():
    source_root = os.path.join(REMOTION_DIR, "src")
    return sorted(
        os.path.relpath(os.path.join(root, filename), source_root).replace(
            os.sep, "/"
        )
        for root, _, filenames in os.walk(source_root)
        for filename in filenames
    )


def _local_typescript_import_exists(specifier):
    source_root = os.path.abspath(os.path.join(REMOTION_DIR, "src"))
    candidate = os.path.abspath(os.path.join(source_root, specifier))
    if os.path.commonpath((source_root, candidate)) != source_root:
        return False
    candidates = [candidate]
    if not os.path.splitext(candidate)[1]:
        candidates.extend(
            candidate + extension
            for extension in (".tsx", ".ts", ".jsx", ".js", ".json")
        )
        candidates.extend(
            os.path.join(candidate, "index" + extension)
            for extension in (".tsx", ".ts", ".jsx", ".js", ".json")
        )
    return any(os.path.isfile(path) for path in candidates)


def _import_specifier(import_block):
    from_match = re.search(
        r"""\bfrom\s*(['"])([^'"]+)\1""",
        import_block,
        re.DOTALL,
    )
    if from_match:
        return from_match.group(2)
    side_effect_match = re.match(
        r"""\s*import\s*(['"])([^'"]+)\1""",
        import_block,
        re.DOTALL,
    )
    return side_effect_match.group(2) if side_effect_match else None


def _relative_file_exists(root, relative_path):
    normalized = relative_path.replace("\\", "/").strip("/")
    actual_paths = {
        os.path.relpath(os.path.join(directory, filename), root).replace(
            os.sep, "/"
        )
        for directory, _, filenames in os.walk(root)
        for filename in filenames
    }
    return normalized in actual_paths


def _workspace_json_import_path(specifier):
    relative_path = specifier[2:].replace("\\", "/")
    filename = os.path.basename(relative_path)
    workspace_path = REMOTION_JSON_ASSETS.get(filename, relative_path)
    if not _relative_file_exists(WORK_DIR, workspace_path):
        return None
    source_root = os.path.join(REMOTION_DIR, "src")
    absolute_workspace_path = os.path.join(
        WORK_DIR,
        *workspace_path.split("/"),
    )
    return os.path.relpath(
        absolute_workspace_path,
        source_root,
    ).replace(os.sep, "/")


def _missing_json_import_fallback(import_block):
    stripped_block = import_block.strip()
    if re.match(r"""^import\s*['"]""", stripped_block):
        return "\n" if import_block.endswith("\n") else ""

    import_match = re.match(
        r"""^import\s+(?P<bindings>[\s\S]+?)\s+from\s+"""
        r"""['"][^'"]+['"]\s*;?$""",
        stripped_block,
    )
    if not import_match:
        raise RuntimeError(
            f"Cannot create a safe fallback for missing JSON import: "
            f"{stripped_block}"
        )

    declarations = []

    def add_binding_fallback(bindings, type_only=False):
        bindings = bindings.strip()
        if not bindings:
            return
        if bindings.startswith("type "):
            type_only = True
            bindings = bindings[5:].strip()

        if bindings.startswith("* as "):
            name = bindings[5:].strip()
            if not re.fullmatch(r"[A-Za-z_$][\w$]*", name):
                raise RuntimeError(
                    f"Unsupported JSON namespace import binding: {bindings}"
                )
            declaration = (
                f"type {name} = any;"
                if type_only
                else f"const {name}: Record<string, any> = {{}};"
            )
            declarations.append(declaration)
            return

        if bindings.startswith("{") and bindings.endswith("}"):
            properties = []
            for item in bindings[1:-1].split(","):
                item = item.strip()
                if not item:
                    continue
                item_type_only = type_only or item.startswith("type ")
                if item.startswith("type "):
                    item = item[5:].strip()
                named_match = re.fullmatch(
                    r"(?P<imported>[A-Za-z_$][\w$]*)"
                    r"(?:\s+as\s+(?P<local>[A-Za-z_$][\w$]*))?",
                    item,
                )
                if not named_match:
                    raise RuntimeError(
                        f"Unsupported JSON named import binding: {item}"
                    )
                imported_name = named_match.group("imported")
                local_name = named_match.group("local") or imported_name
                if item_type_only:
                    declarations.append(f"type {local_name} = any;")
                elif local_name == imported_name:
                    properties.append(imported_name)
                else:
                    properties.append(f"{imported_name}: {local_name}")
            if properties:
                declarations.append(
                    "const { "
                    + ", ".join(properties)
                    + " } = {} as Record<string, any>;"
                )
            return

        if "," in bindings:
            default_binding, remaining_bindings = bindings.split(",", 1)
            add_binding_fallback(default_binding, type_only=type_only)
            add_binding_fallback(remaining_bindings, type_only=type_only)
            return

        if not re.fullmatch(r"[A-Za-z_$][\w$]*", bindings):
            raise RuntimeError(
                f"Unsupported JSON import binding: {bindings}"
            )
        declaration = (
            f"type {bindings} = any;"
            if type_only
            else f"const {bindings}: Record<string, any> = {{}};"
        )
        declarations.append(declaration)

    add_binding_fallback(import_match.group("bindings"))
    indentation = re.match(r"^[ \t]*", import_block).group(0)
    fallback = "\n".join(indentation + line for line in declarations)
    if fallback and import_block.endswith("\n"):
        fallback += "\n"
    return fallback


def _sanitize_missing_local_json_imports(tsx_code):
    source_root = os.path.join(REMOTION_DIR, "src")
    local_json_files = {
        "designSystem.json",
        "scriptData.json",
        "scenesBlueprint.json",
        "soundDesign.json",
    }

    def normalize_local_json_specifier(specifier):
        if (
            specifier.startswith("../")
            and specifier[3:] in local_json_files
        ):
            return f"./{specifier[3:]}"
        return specifier

    require_pattern = re.compile(
        r"""(?P<prefix>\brequire\s*\(\s*)(?P<quote>['"])"""
        r"""(?P<specifier>\.{1,2}/[^'"]+\.json)(?P=quote)"""
        r"""(?P<suffix>\s*\))"""
    )

    def replace_missing_require(match):
        original_specifier = match.group("specifier")
        specifier = normalize_local_json_specifier(original_specifier)
        if specifier != original_specifier:
            print(
                f"[⚠️] JSON require {original_specifier!r} salah jalur; "
                f"menggunakan {specifier}."
            )
            quote = match.group("quote")
            return (
                f"{match.group('prefix')}{quote}{specifier}{quote}"
                f"{match.group('suffix')}"
            )
        if not specifier.startswith("./"):
            return match.group(0)
        if _relative_file_exists(source_root, specifier[2:]):
            return match.group(0)
        workspace_path = _workspace_json_import_path(specifier)
        if workspace_path:
            print(
                f"[⚠️] JSON require {specifier!r} tidak ada di src/; "
                f"menggunakan {workspace_path}."
            )
            quote = match.group("quote")
            return (
                f"{match.group('prefix')}{quote}{workspace_path}{quote}"
                f"{match.group('suffix')}"
            )
        print(
            f"[⚠️] JSON require {specifier!r} tidak ditemukan; "
            "menggunakan objek fallback kosong."
        )
        return "({} as Record<string, any>)"

    tsx_code = require_pattern.sub(replace_missing_require, tsx_code)
    lines = tsx_code.splitlines(keepends=True)
    sanitized_lines = []
    line_index = 0
    while line_index < len(lines):
        if not re.match(r"^[ \t]*import\b", lines[line_index]):
            sanitized_lines.append(lines[line_index])
            line_index += 1
            continue

        import_start = line_index
        import_lines = [lines[line_index]]
        line_index += 1
        specifier = _import_specifier("".join(import_lines))
        while (
            specifier is None
            and line_index < len(lines)
            and not re.match(r"^[ \t]*import\b", lines[line_index])
        ):
            import_lines.append(lines[line_index])
            line_index += 1
            specifier = _import_specifier("".join(import_lines))

        if not (specifier and specifier.endswith(".json")):
            sanitized_lines.extend(lines[import_start:line_index])
            continue
        normalized_specifier = normalize_local_json_specifier(specifier)
        import_block = "".join(lines[import_start:line_index])
        if normalized_specifier != specifier:
            quote_match = re.search(
                re.escape(specifier),
                import_block,
            )
            if quote_match is None:
                raise RuntimeError(
                    f"Could not rewrite incorrect JSON import {specifier!r}."
                )
            import_block = (
                import_block[:quote_match.start()]
                + normalized_specifier
                + import_block[quote_match.end():]
            )
            specifier = normalized_specifier
            print(
                f"[⚠️] JSON import path salah jalur; "
                f"menggunakan {specifier}."
            )
            sanitized_lines.append(import_block)
            continue
        if not specifier.startswith("./"):
            sanitized_lines.append(import_block)
            continue
        if _relative_file_exists(source_root, specifier[2:]):
            sanitized_lines.append(import_block)
            continue

        workspace_path = _workspace_json_import_path(specifier)
        if workspace_path:
            quote_match = re.search(r"""(['"])\./[^'"]+\.json\1""", import_block)
            if quote_match is None:
                raise RuntimeError(
                    f"Could not rewrite missing JSON import {specifier!r}."
                )
            rewritten_block = (
                import_block[:quote_match.start()]
                + quote_match.group(1)
                + workspace_path
                + quote_match.group(1)
                + import_block[quote_match.end():]
            )
            sanitized_lines.append(rewritten_block)
            print(
                f"[⚠️] JSON import {specifier!r} tidak ada di src/; "
                f"menggunakan {workspace_path}."
            )
        else:
            sanitized_lines.append(
                _missing_json_import_fallback(import_block)
            )
            print(
                f"[⚠️] JSON import {specifier!r} tidak ditemukan; "
                "menggunakan objek fallback kosong."
            )
    return "".join(sanitized_lines)


def _remove_missing_visual_imports(tsx_code):
    lines = tsx_code.splitlines(keepends=True)
    sanitized_lines = []
    line_index = 0
    while line_index < len(lines):
        if not re.match(r"^[ \t]*import\b", lines[line_index]):
            sanitized_lines.append(lines[line_index])
            line_index += 1
            continue

        import_start = line_index
        import_lines = [lines[line_index]]
        line_index += 1
        specifier = _import_specifier("".join(import_lines))
        while (
            specifier is None
            and line_index < len(lines)
            and not re.match(r"^[ \t]*import\b", lines[line_index])
        ):
            import_lines.append(lines[line_index])
            line_index += 1
            specifier = _import_specifier("".join(import_lines))

        is_visual_directory = specifier and (
            specifier in ("./components", "./hooks")
            or specifier.startswith(("./components/", "./hooks/"))
        )
        if not is_visual_directory or _local_typescript_import_exists(specifier):
            sanitized_lines.extend(lines[import_start:line_index])
    return "".join(sanitized_lines)


def _sanitize_remotion_tsx(tsx_code):
    tsx_code = re.sub(
        r":\s*JSX\.Element\b",
        ": React.ReactElement",
        tsx_code,
    )
    tsx_code = _sanitize_missing_local_json_imports(tsx_code)
    tsx_code = _remove_missing_visual_imports(tsx_code)
    tsx_code = _sanitize_remotion_static_file_paths(tsx_code)
    tsx_code = _sanitize_remotion_interpolate_options(tsx_code)
    tsx_code = _sanitize_empty_typescript_arrays(tsx_code)
    tsx_code = _sanitize_remotion_config_object_types(tsx_code)
    return _sanitize_remotion_spring_fps(tsx_code)


def _validate_remotion_visual_engine(tsx_code):
    required_components = {
        "Backdrop25D": "./components/Backdrop25D",
        "TopProgressHeader": "./components/TopProgressHeader",
        "SceneStageCard": "./components/SceneStageCard",
        "KaraokeSubtitle": "./components/KaraokeSubtitle",
    }
    import_pattern = re.compile(
        r"""import\s*\{(?P<names>[^}]+)\}\s*from\s*"""
        r"""(?P<quote>['"])(?P<path>[^'"]+)(?P=quote)""",
        re.DOTALL,
    )
    imports = list(import_pattern.finditer(tsx_code))

    for component, module_path in required_components.items():
        imported = any(
            match.group("path") == module_path
            and re.search(
                rf"\b{re.escape(component)}\b",
                match.group("names"),
            )
            for match in imports
        )
        used = re.search(rf"<{re.escape(component)}(?:\s|/|>)", tsx_code)
        if not imported or not used:
            raise RuntimeError(
                f"MainVideo.tsx must import and render {component} from "
                f"{module_path}."
            )

    json_import_pattern = re.compile(
        r"""import\s+(?P<name>[A-Za-z_$][\w$]*)\s+from\s*"""
        r"""(?P<quote>['"])[^'"]*(?:designSystem|scriptData|"""
        r"""scenesBlueprint|soundDesign|03_concept|04_script|"""
        r"""05_storyboard|06_sound_design)\.json(?P=quote)"""
    )
    json_imports = list(json_import_pattern.finditer(tsx_code))
    code_without_json_imports = json_import_pattern.sub("", tsx_code)
    json_data_names = {
        match.group("name")
        for match in json_imports
    }
    binding_pattern = re.compile(
        r"\b(?:const|let|var)\s+(?P<name>[A-Za-z_$][\w$]*)"
        r"\s*(?::[^=\n]+)?=\s*(?P<value>[^;\n]+)"
    )
    while True:
        added_names = {
            binding.group("name")
            for binding in binding_pattern.finditer(code_without_json_imports)
            if re.search(r"\?\?\s*\{\s*\}\s*$", binding.group("value"))
            if any(
                re.match(
                    rf"\s*\(?\s*{re.escape(data_name)}"
                    rf"(?:\?\.|\s*\?\?)",
                    binding.group("value"),
                )
                for data_name in json_data_names
            )
        }
        added_names.difference_update(json_data_names)
        if not added_names:
            break
        json_data_names.update(added_names)

    for data_name in json_data_names:
        if re.search(
            rf"\b{re.escape(data_name)}\s*(?:\.|\[)",
            code_without_json_imports,
        ):
            raise RuntimeError(
                f"MainVideo.tsx must use optional chaining for JSON "
                f"property reads from {data_name}."
            )
        for access in re.finditer(
            rf"\b{re.escape(data_name)}(?:\?\.[A-Za-z_$][\w$]*)+",
            code_without_json_imports,
        ):
            fallback = code_without_json_imports[
                access.end():access.end() + 200
            ]
            if not re.search(r"\?\?|\|\|", fallback):
                raise RuntimeError(
                    f"MainVideo.tsx must provide a fallback for JSON "
                    f"property reads from {data_name}."
                )

    forbidden_visual_text = re.search(
        r"\b(?:layer_composition|midground_layer|visual_direction)\b"
        r"|kedalaman\s*0\.75x",
        tsx_code,
        re.IGNORECASE,
    )
    if forbidden_visual_text:
        raise RuntimeError(
            "MainVideo.tsx contains raw storyboard description text "
            f"{forbidden_visual_text.group(0)!r}; render structured visual "
            "properties instead."
        )


def _canonical_remotion_main_video_template():
    return """import React from 'react';
import { AbsoluteFill, Audio, Sequence, staticFile } from 'remotion';
import conceptData from './designSystem.json';
import scriptData from './scriptData.json';
import storyboardData from './scenesBlueprint.json';
import soundDesignData from './soundDesign.json';
import { Backdrop25D } from './components/Backdrop25D';
import {
  KaraokeSubtitle,
  type KaraokeWordTiming,
} from './components/KaraokeSubtitle';
import { SceneStageCard } from './components/SceneStageCard';
import { TopProgressHeader } from './components/TopProgressHeader';

interface ScriptWordTiming {
  text?: string;
  word?: string;
  start_frame: number;
  end_frame: number;
  highlight_keyword?: string | boolean;
  is_keyword?: boolean;
}

interface Scene {
  scene_id: number;
  scene_role: string;
  start_frame: number;
  duration_frames: number;
  on_screen_headline: string;
  on_screen_subtext: string;
  highlight_keyword?: string;
  word_timings: ScriptWordTiming[];
}

interface StoryboardScene {
  scene_id: number;
  context_badge_text?: string;
  layout_template?: string;
  animation_preset?: {
    camera_motion?: string;
    camera_shake_frame?: number | null;
    stagger_delays?: {
      stamp?: number;
      props?: number;
    };
  };
  elements?: {
    lucide_icon?: string;
    highlight_stat?: string;
    highlight_keyword?: string;
    card_layout?: string;
    visual_motif?: string;
    tone?: string;
    important_stamp?: string;
    callout_value?: string;
    headline?: string;
    subtext?: string;
    split_labels?: string[];
    split_items?: Array<{ label?: string; text?: string }>;
    beats?: Array<{ keyword?: string; effect?: string }>;
    steps?: string[];
    list_items?: string[];
  };
}

interface SoundEvent {
  sfx_file: string;
  offset_frame: number;
  volume: number;
}

interface SceneSoundEvents {
  scene_id: number;
  events: SoundEvent[];
}

const CONCEPT_DATA: Record<string, any> = conceptData ?? {};
const DESIGN_SYSTEM: Record<string, any> =
  CONCEPT_DATA?.design_system ?? CONCEPT_DATA ?? {};
const SCRIPT_DATA: Record<string, any> = scriptData ?? {};
const STORYBOARD_DATA: Record<string, any> = storyboardData ?? {};
const SOUND_DESIGN_DATA: Record<string, any> = soundDesignData ?? {};
const RAW_SCENES: unknown[] = SCRIPT_DATA?.scenes ?? [];
const SCENES = (Array.isArray(RAW_SCENES) ? RAW_SCENES : []).filter(
  (scene): scene is Scene => typeof scene === 'object' && scene !== null,
);
const RAW_STORYBOARD = STORYBOARD_DATA?.scenes_blueprint ?? [];
const STORYBOARD = (Array.isArray(RAW_STORYBOARD)
  ? RAW_STORYBOARD
  : []) as StoryboardScene[];
const RAW_SOUND_EVENTS = SOUND_DESIGN_DATA?.scene_sfx_events ?? [];
const SFX_BY_SCENE = (Array.isArray(RAW_SOUND_EVENTS)
  ? RAW_SOUND_EVENTS
  : []) as SceneSoundEvents[];
const TOPIC =
  CONCEPT_DATA?.concept?.angle_title ?? 'Xentra Project';
const ACCENT =
  DESIGN_SYSTEM?.palette?.primary_accent ?? '#38BDF8';

const toKaraokeWordTimings = (
  scene: Scene | null | undefined,
): KaraokeWordTiming[] =>
  (Array.isArray(scene?.word_timings) ? scene.word_timings : [])
    .filter(
      (timing) =>
        typeof timing?.start_frame === 'number' &&
        typeof timing?.end_frame === 'number',
    )
    .map((timing) => ({
      text: timing?.text ?? timing?.word ?? '',
      word: timing?.word ?? timing?.text ?? '',
      startFrame: timing?.start_frame ?? 0,
      endFrame: timing?.end_frame ?? 1,
      highlightKeyword:
        timing?.highlight_keyword ?? scene?.highlight_keyword ?? false,
      isKeyword: timing?.is_keyword ?? false,
    }));

export const MainVideo: React.FC = () => (
  <AbsoluteFill
    style={{
      overflow: 'hidden',
      backgroundColor: '#07111F',
      color: '#FFFFFF',
    }}
  >
    <Audio src={staticFile('voiceover.mp3')} />
    {SCENES.map((scene, sceneIndex) => {
      const blueprint = STORYBOARD.find(
        (item) => item?.scene_id === scene?.scene_id,
      );
      const sceneSound = SFX_BY_SCENE.find(
        (entry) => entry?.scene_id === scene?.scene_id,
      );
      const events = Array.isArray(sceneSound?.events)
        ? sceneSound.events
        : [];
      const wordTimings = toKaraokeWordTimings(scene);
      const sceneId = scene?.scene_id ?? sceneIndex + 1;
      const sceneStart = scene?.start_frame ?? 0;
      const sceneDuration = Math.max(1, scene?.duration_frames ?? 1);
      const sceneRole = scene?.scene_role ?? 'Scene';

      return (
        <Sequence
          key={sceneId}
          from={sceneStart}
          durationInFrames={sceneDuration}
          name={`Scene ${sceneId}: ${sceneRole}`}
        >
          <AbsoluteFill style={{ overflow: 'hidden' }}>
            <Backdrop25D accent={ACCENT} />
            <SceneStageCard scene={scene} blueprint={blueprint} />
            <TopProgressHeader
              topic={TOPIC}
              sceneIndex={sceneIndex}
              sceneCount={SCENES.length}
            />
            <KaraokeSubtitle wordTimings={wordTimings} />
          </AbsoluteFill>
          {events
            .filter(
              (event) =>
                (event?.offset_frame ?? -1) >= 0 &&
                (event?.offset_frame ?? -1) < sceneDuration,
            )
            .map((event, eventIndex) => (
              <Sequence
                key={`${sceneId}-${eventIndex}`}
                from={event?.offset_frame ?? 0}
                durationInFrames={Math.max(
                  1,
                  sceneDuration - (event?.offset_frame ?? 0),
                )}
                name={`${event?.sfx_file ?? 'sfx'} scene ${sceneId}`}
              >
                <Audio
                  src={staticFile(event?.sfx_file ?? 'sfx/pop.wav')}
                  volume={event?.volume ?? 1}
                />
              </Sequence>
            ))}
        </Sequence>
      );
    })}
  </AbsoluteFill>
);
"""


def _repair_remotion_visual_engine(tsx_code, target_tsx):
    try:
        _validate_remotion_visual_engine(tsx_code)
        return tsx_code
    except RuntimeError as validation_error:
        validation_error_message = str(validation_error)
        print(
            "[⚠️] Struktur visual MainVideo tidak valid; meminta Bima "
            f"memperbaikinya sekali: {validation_error_message}"
        )

    source_files = "\n".join(
        f"- {path}" for path in _remotion_source_inventory()
    )
    try:
        repair_result = run_employee(
            "Bima (QC & Render)",
            "08_bima_qc.md",
            "Perbaiki struktur visual MainVideo.tsx yang gagal validasi. "
            "Sertakan dan render keempat komponen wajib berikut, jangan "
            "mengganti salah satunya dengan div/background manual:\n"
            "```tsx\n"
            "import { Backdrop25D } from './components/Backdrop25D';\n"
            "import { TopProgressHeader } from './components/TopProgressHeader';\n"
            "import { SceneStageCard } from './components/SceneStageCard';\n"
            "import { KaraokeSubtitle } from './components/KaraokeSubtitle';\n"
            "<Backdrop25D accent={ACCENT} />\n"
            "<TopProgressHeader topic={topic} sceneIndex={sceneIndex} "
            "sceneCount={sceneCount} />\n"
            "<SceneStageCard scene={scene} blueprint={blueprint} />\n"
            "<KaraokeSubtitle wordTimings={wordTimings} />\n"
            "<Audio src={staticFile('voiceover.mp3')} />\n"
            "```\n"
            "Props di atas harus memakai nama persis tersebut. Jangan "
            "menampilkan teks deskripsi storyboard mentah. Pertahankan "
            "`export const MainVideo: React.FC` dan pulangkan JSON QC dengan "
            "`clean_tsx_code` berisi TSX lengkap.\n"
            "Setiap pembacaan dari JSON konsep, script, storyboard, atau "
            "sound design wajib memakai optional chaining (`?.`) dan "
            "fallback (`??`) agar aman ketika root atau sub-key tidak ada. "
            "Jangan mengakses properti JSON dengan chained dot tanpa guard.\n"
            f"Daftar source Remotion:\n{source_files}\n"
            f"Alasan validasi gagal: {validation_error_message}\n"
            f"Kode MainVideo saat ini:\n{tsx_code}",
            expect_json=True,
        )
    except (RuntimeError, ValueError) as repair_call_error:
        print(
            "[⚠️] Panggilan perbaikan visual Bima gagal; "
            f"memasang template kanonik: {repair_call_error}"
        )
        repair_result = None

    repaired_tsx = (
        repair_result.get("clean_tsx_code")
        if isinstance(repair_result, dict)
        else None
    )
    if isinstance(repaired_tsx, str) and repaired_tsx.strip():
        repaired_tsx = _sanitize_remotion_tsx(repaired_tsx)
        try:
            _validate_remotion_visual_engine(repaired_tsx)
        except RuntimeError as repair_error:
            print(
                "[⚠️] Perbaikan visual Bima masih gagal validasi; "
                f"memasang template kanonik: {repair_error}"
            )
        else:
            with open(target_tsx, "w", encoding="utf-8") as target_file:
                target_file.write(repaired_tsx)
            return repaired_tsx
    else:
        print(
            "[⚠️] Bima tidak mengembalikan clean_tsx_code; "
            "memasang template kanonik."
        )

    canonical_tsx = _sanitize_remotion_tsx(
        _canonical_remotion_main_video_template()
    )
    _validate_remotion_visual_engine(canonical_tsx)
    with open(target_tsx, "w", encoding="utf-8") as target_file:
        target_file.write(canonical_tsx)
    print("[✅] Template kanonik MainVideo telah dipasang.")
    return canonical_tsx


def _sanitize_remotion_tsx_file(tsx_path):
    with open(tsx_path, "r", encoding="utf-8") as source_file:
        source = source_file.read()
    sanitized = _sanitize_remotion_tsx(source)
    if sanitized != source:
        with open(tsx_path, "w", encoding="utf-8") as target_file:
            target_file.write(sanitized)
    return sanitized


def _typecheck_remotion_project():
    print("\n[🔎] Memeriksa TypeScript Remotion sebelum render...")
    target_tsx = os.path.join(REMOTION_DIR, "src", "MainVideo.tsx")
    _sanitize_workspace_public_asset_references()
    _sync_remotion_json_assets()
    for repair_attempt in range(MAX_TSC_REPAIR_ATTEMPTS + 1):
        sanitized_tsx = _sanitize_remotion_tsx_file(target_tsx)
        sanitized_tsx = _repair_remotion_visual_engine(
            sanitized_tsx,
            target_tsx,
        )
        result = subprocess.run(
            "npx tsc --noEmit",
            cwd=REMOTION_DIR,
            shell=True,
            capture_output=True,
            text=True,
        )
        diagnostics = "\n".join(
            output.strip()
            for output in (result.stdout, result.stderr)
            if output and output.strip()
        )
        if result.returncode == 0:
            if diagnostics:
                print(diagnostics)
            print("[✅] TypeScript Remotion lulus.")
            return

        diagnostics = (
            f"tsc exit code: {result.returncode}\n"
            f"{diagnostics or '(no compiler output)'}"
        )
        print(
            f"[⚠️] TypeScript gagal (percobaan {repair_attempt + 1}/"
            f"{MAX_TSC_REPAIR_ATTEMPTS + 1}).\n{diagnostics}"
        )
        if repair_attempt == MAX_TSC_REPAIR_ATTEMPTS:
            canonical_tsx = _sanitize_remotion_tsx(
                _canonical_remotion_main_video_template()
            )
            _validate_remotion_visual_engine(canonical_tsx)
            with open(target_tsx, "w", encoding="utf-8") as target_file:
                target_file.write(canonical_tsx)
            print(
                "[⚠️] Perbaikan Bima habis; memasang template kanonik "
                "sebagai fallback terakhir."
            )
            fallback_result = subprocess.run(
                "npx tsc --noEmit",
                cwd=REMOTION_DIR,
                shell=True,
                capture_output=True,
                text=True,
            )
            fallback_diagnostics = "\n".join(
                output.strip()
                for output in (fallback_result.stdout, fallback_result.stderr)
                if output and output.strip()
            )
            if fallback_result.returncode == 0:
                if fallback_diagnostics:
                    print(fallback_diagnostics)
                print(
                    "[✅] TypeScript Remotion lulus dengan template kanonik."
                )
                return
            raise RuntimeError(
                "Remotion TypeScript check failed after Bima repairs and "
                "canonical fallback:\n"
                f"tsc exit code: {fallback_result.returncode}\n"
                f"{fallback_diagnostics or '(no compiler output)'}"
            )

        with open(target_tsx, "r", encoding="utf-8") as source_file:
            current_tsx = source_file.read()
        source_files = "\n".join(
            f"- {path}" for path in _remotion_source_inventory()
        )
        repair_result = run_employee(
            "Bima (QC & Render)",
            "08_bima_qc.md",
            "Perbaiki MainVideo.tsx agar lolos `npx tsc --noEmit`. "
            "Ikuti kontrak props yang tercantum di SOP. Pertahankan dan "
            "gunakan import permanen `Backdrop25D`, `TopProgressHeader`, "
            "`SceneStageCard`, dan `KaraokeSubtitle` dari `./components/`; "
            "gunakan `<Backdrop25D accent={ACCENT} />`; "
            "normalisasikan `word_timings` script (`word`, `start_frame`, "
            "`end_frame`) menjadi `KaraokeWordTiming[]` (`text?`/`word?`, "
            "`startFrame`, `endFrame`, `highlightKeyword?`, `isKeyword?`) "
            "sebelum mengirim prop `wordTimings`; "
            "setiap pembacaan JSON konsep, script, storyboard, dan sound "
            "design wajib menggunakan `?.` serta fallback `??` untuk root "
            "dan sub-key yang mungkin tidak ada; "
            "jangan hapus, ganti dengan teks mentah, atau mengarang modul "
            "lain. Jangan render field deskripsi Sofi seperti "
            "`layer_composition`, `visual_direction`, `midground_layer`, "
            "`background_layer`, `foreground_layer`, atau `kedalaman 0.75x`; "
            "gunakan hanya properti visual terstruktur. Hindari "
            "`: JSX.Element`; gunakan "
            "`React.ReactElement` atau inferensi. Rotasikan layout "
            "`hero_center`, `stat_gauge`, "
            "`split_compare`, dan `kinetic_callout` secara bervariasi. "
            "Durasi harus 6600-7200 "
            "frame pada 60 fps. Pada `interpolate()`, gunakan "
            "`extrapolateLeft: 'clamp'` dan `extrapolateRight: 'clamp'`, "
            "bukan `extrapolate`. Tipekan array kosong sebagai `any[]` dan "
            "data JSON/konfigurasi dari karyawan lain sebagai "
            "`Record<string, any>` atau `any[]`; hindari tipe konfigurasi "
            "literal yang terlalu sempit. Narasi utama harus memakai "
            "`staticFile('voiceover.mp3')`; pastikan setiap aset literal "
            "dan `sfx_file` benar-benar ada di `public/`.\n"
            "JSON data harus di-embed atau memakai path "
            "`../../workspace/03_concept.json`, "
            "`../../workspace/04_script.json`, "
            "`../../workspace/05_storyboard.json`, atau "
            "`../../workspace/06_sound_design.json`. Pipeline hanya "
            "menjamin JSON lokal `./designSystem.json`, `./scriptData.json`, "
            "`./scenesBlueprint.json`, dan `./soundDesign.json`; jangan "
            "mengarang import atau require JSON lokal lain.\n"
            "Daftar file asli di remotion_project/src/:\n"
            f"{source_files}\n"
            "Kembalikan JSON QC dengan `clean_tsx_code` berisi file TSX "
            "lengkap yang telah diperbaiki, dengan "
            "`<Backdrop25D accent={ACCENT} />`.\n\n"
            f"Output error TypeScript:\n{diagnostics}\n\n"
            f"Kode MainVideo.tsx saat ini:\n{current_tsx}",
            expect_json=True,
        )
        repaired_tsx = repair_result.get("clean_tsx_code")
        if not isinstance(repaired_tsx, str) or not repaired_tsx.strip():
            raise RuntimeError(
                "Bima's TypeScript repair did not include non-empty "
                "`clean_tsx_code`."
            )
        repaired_tsx = _sanitize_remotion_tsx(repaired_tsx)
        with open(target_tsx, "w", encoding="utf-8") as target_file:
            target_file.write(repaired_tsx)


def _get_remotion_concurrency():
    raw = str(os.environ.get("REMOTION_CONCURRENCY", "1") or "1").strip()
    try:
        parsed = int(raw)
        return parsed if parsed >= 1 else 1
    except ValueError:
        return 1


def render_final_video(project_id):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_filename = f"{project_id}.mp4"
    output_path = os.path.join(OUTPUT_DIR, output_filename)
    concurrency = _get_remotion_concurrency()
    render_cmd = f'npx remotion render src/index.ts MainVideo "{output_path}" --codec=h264 --concurrency={concurrency}'
    _typecheck_remotion_project()
    print(f"\n[🎬] Memulai proses rendering video ke: {output_path}")
    print("Mohon tunggu sebentar...")
    subprocess.run(render_cmd, cwd=REMOTION_DIR, shell=True, check=True)
    return output_path

def capture_preview_frames(total_frames, scenes=None):
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    for old_png in glob.glob(os.path.join(PREVIEW_DIR, "frame_*.png")):
        os.remove(old_png)
    total_frames = max(1, total_frames)
    sample_frames = set()
    if scenes:
        sample_frames.update(
            min(total_frames - 1, scene["start_frame"] + scene["duration_frames"] // 2)
            for scene in scenes
        )
        sample_frames.add(0)
        if scenes[-1].get("scene_role") == "audience_cta":
            sample_frames.add(
                min(
                    total_frames - 1,
                    scenes[-1]["start_frame"] + scenes[-1]["duration_frames"] - 1,
                )
            )
    else:
        sample_frames.update({
            min(total_frames - 1, 25),
            min(total_frames - 1, total_frames // 4),
            min(total_frames - 1, total_frames // 2),
            min(total_frames - 1, (3 * total_frames) // 4),
            max(0, total_frames - 1),
        })
    sample_frames = sorted(sample_frames)
    still_paths = []
    for f_idx in sample_frames:
        still_path = os.path.join(PREVIEW_DIR, f"frame_{f_idx}.png")
        still_cmd = f'npx remotion still src/index.ts MainVideo "{still_path}" --frame={f_idx}'
        subprocess.run(still_cmd, cwd=REMOTION_DIR, shell=True, check=True)
        still_paths.append(still_path)
    return sample_frames, still_paths

def run_tts_only():
    brief = load_workspace_json("01_brief.json") if os.path.exists(os.path.join(WORK_DIR, "01_brief.json")) else {}
    script_data = load_workspace_json("04_script.json")
    constraints = brief.get("technical_constraints", {})
    synced = generate_scene_voiceovers(
        script_data,
        fps=constraints.get("fps", FPS),
        min_duration_seconds=MIN_ACCEPTABLE_AUDIO_SECONDS,
        max_duration_seconds=MAX_ACCEPTABLE_AUDIO_SECONDS,
    )
    save_workspace("04_script.json", synced)
    return synced

def run_render_only():
    brief = load_workspace_json("01_brief.json")
    return render_final_video(brief["project_metadata"]["project_id"])

def run_preview_only():
    script_data = load_workspace_json("04_script.json")
    sample_frames, still_paths = capture_preview_frames(
        script_data.get("total_frames", 110 * FPS), script_data.get("scenes")
    )
    print(f"[🖼️] Frame preview tersimpan ({sample_frames}): {still_paths}")
    return sample_frames, still_paths


def _pick_fields(source, field_names):
    if not isinstance(source, dict):
        return {}
    return {name: source[name] for name in field_names if name in source}


def _compact_dimas_scenes(script_scenes, storyboard):
    storyboard_scenes = {
        scene.get("scene_id"): scene
        for scene in storyboard.get("scenes_blueprint", [])
    }
    compact_scenes = []
    for script_scene in script_scenes:
        scene_id = script_scene.get("scene_id")
        storyboard_scene = storyboard_scenes.get(scene_id, {})
        animation = storyboard_scene.get("animation_preset", {})
        compact_scene = {
            "scene_id": scene_id,
            "start_frame": script_scene.get("start_frame"),
            "duration_frames": script_scene.get("duration_frames"),
            "voiceover_text": script_scene.get("voiceover_text"),
            "visual_direction": script_scene.get("visual_direction"),
            "mood": storyboard_scene.get("mood", script_scene.get("mood")),
            "sfx_cue": script_scene.get("sfx_cue", storyboard_scene.get("sfx_cue")),
            "sfx_moments": [
                _pick_fields(moment, ("moment", "suggested_sfx", "offset_frame"))
                for moment in storyboard_scene.get("sfx_moments", [])
            ],
            "camera_shake_frame": animation.get("camera_shake_frame"),
        }
        compact_scenes.append(compact_scene)
    return compact_scenes


def _compact_tara_input(storyboard, script_scenes):
    compact_storyboard_scenes = []
    for scene in storyboard.get("scenes_blueprint", []):
        animation = scene.get("animation_preset", {})
        elements = scene.get("elements", {})
        compact_storyboard_scenes.append({
            **_pick_fields(
                scene,
                (
                    "scene_id",
                    "scene_role",
                    "start_frame",
                    "duration_frames",
                    "layout_template",
                    "context_badge_text",
                ),
            ),
            "layer_composition": _pick_fields(
                scene.get("layer_composition", {}),
                ("background_layer", "midground_layer", "foreground_layer"),
            ),
            "animation": _pick_fields(
                animation,
                ("camera_motion", "stamp_style", "camera_shake_frame"),
            ),
            "elements": _pick_fields(
                elements,
                (
                    "visual_motif",
                    "tone",
                    "lucide_icon",
                    "highlight_stat",
                    "card_layout",
                    "headline",
                    "subtext",
                    "highlight_keyword",
                    "important_stamp",
                    "callout_value",
                    "split_labels",
                    "split_items",
                    "beats",
                    "steps",
                    "list_items",
                ),
            ),
        })

    compact_script_scenes = [
        _pick_fields(
            scene,
            (
                "scene_id",
                "scene_role",
                "start_frame",
                "duration_frames",
                "voiceover_text",
                "on_screen_headline",
                "on_screen_subtext",
                "highlight_keyword",
            ),
        )
        for scene in script_scenes
    ]
    return {
        "storyboard_scenes": compact_storyboard_scenes,
        "script_scenes": compact_script_scenes,
    }


def _compact_kevin_context(topic, brief, concept, script):
    metadata = brief.get("project_metadata", {})
    concept_details = concept.get("concept", {})
    return {
        "topic": topic,
        "target_audience": metadata.get("target_audience"),
        "core_objective": metadata.get("core_objective"),
        "creative_angle": concept_details.get("angle_title"),
        "full_tts_script": script.get("full_tts_script", ""),
    }


def start_production(topic):
    print("==========================================")
    print("🚀 XENTRA PROJECT MEMULAI PRODUKSI REELS")
    print(f"📌 Topik: {topic}")
    print("==========================================")

    # ══════════════════════════════════════════════════════
    # STEP 1 ➜ Zulfi (CIO) — Brief & Spesifikasi Teknis
    # ══════════════════════════════════════════════════════
    zulfi_out = run_employee(
        "Zulfi (CIO)", 
        "01_zulfi_cio.md", 
        f"Buatkan brief proyek video pendek untuk topik berikut: {topic}"
    )
    save_workspace("01_brief.json", zulfi_out)

    # ══════════════════════════════════════════════════════
    # STEP 2 ➜ Nadia (Content Researcher & Fact-Checker)
    #   Input: 01_brief.json
    # ══════════════════════════════════════════════════════
    nadia_out = run_employee(
        "Nadia (Riset & Fact-Checker)",
        "02_nadia_researcher.md",
        f"Brief CIO:\n{json.dumps(zulfi_out, ensure_ascii=False)}"
    )
    save_workspace("02_research.json", nadia_out)

    # ══════════════════════════════════════════════════════
    # STEP 3 ➜ Zibyan (Kadep Kreatif — 2.5D Design System)
    #   Input: 01_brief.json, 02_research.json
    # ══════════════════════════════════════════════════════
    zibyan_out = run_employee(
        "Zibyan (Kadep Kreatif)", 
        "03_zibyan_kadep.md", 
        f"Berikut arahan dari CIO:\n{json.dumps(zulfi_out, ensure_ascii=False)}\n\nHasil Riset Nadia:\n{json.dumps(nadia_out, ensure_ascii=False)}"
    )
    save_workspace("03_concept.json", zibyan_out)

    # ══════════════════════════════════════════════════════
    # STEP 4 ➜ Hafidatus (Scriptwriter) + TTS Voiceover
    #   Input: 01_brief.json, 02_research.json, 03_concept.json
    # ══════════════════════════════════════════════════════
    hafidatus_out = run_employee(
        "Hafidatus (Produser Naskah)", 
        "04_hafidatus_script.md", 
        f"Brief CIO:\n{json.dumps(zulfi_out, ensure_ascii=False)}\n\nHasil Riset Nadia:\n{json.dumps(nadia_out, ensure_ascii=False)}\n\nKonsep Kreatif Zibyan:\n{json.dumps(zibyan_out, ensure_ascii=False)}"
    )
    save_workspace("04_script.json", hafidatus_out)
    technical_constraints = zulfi_out.get("technical_constraints", {})
    fps = technical_constraints.get("fps", FPS)

    def revise_hafidatus(previous_output, audio_seconds):
        return run_employee(
            "Hafidatus (Produser Naskah)",
            "04_hafidatus_script.md",
            _build_hafidatus_revision_prompt(previous_output, audio_seconds),
        )

    hafidatus_out = _generate_voiceover_with_revisions(
        hafidatus_out,
        revise_hafidatus,
        fps=fps,
    )
    save_workspace("04_script.json", hafidatus_out)

    available_sfx = (
        sorted([f"sfx/{f}" for f in os.listdir(PUBLIC_SFX_DIR) if f.endswith((".wav", ".mp3"))])
        if os.path.isdir(PUBLIC_SFX_DIR)
        else []
    )
    # ══════════════════════════════════════════════════════
    # STEP 5 ➜ Sofi (Storyboard 2.5D Terstruktur)
    #   Input: 03_concept.json (design_system), 02_research.json, 04_script.json, aset SFX
    # ══════════════════════════════════════════════════════
    design_system = zibyan_out.get("design_system", zibyan_out)
    sofi_out = run_employee(
        "Sofi (Desainer Storyboard 2.5D)", 
        "05_sofi_storyboard.md", 
        f"Sistem Desain Zibyan:\n{json.dumps(design_system, ensure_ascii=False)}\n\nHasil Riset Nadia:\n{json.dumps(nadia_out, ensure_ascii=False)}\n\nNaskah Scene Hafidatus (sudah disinkronkan dengan durasi audio):\n{json.dumps(hafidatus_out['scenes'], ensure_ascii=False)}\n\nAset SFX Tersedia di public/sfx/: {json.dumps(available_sfx, ensure_ascii=False)}"
    )
    sofi_out = _normalize_storyboard(sofi_out, hafidatus_out)
    sofi_out = _snap_storyboard_to_word_timings(sofi_out, hafidatus_out)
    _lint_script(hafidatus_out, nadia_out, sofi_out)
    save_workspace("05_storyboard.json", sofi_out)

    # ══════════════════════════════════════════════════════
    # STEP 6 ➜ Dimas (Audio & Sound Designer)
    #   Input: ringkasan scene Hafidatus/Sofi tanpa aset SVG, daftar SFX
    # ══════════════════════════════════════════════════════
    dimas_scene_inputs = _compact_dimas_scenes(
        hafidatus_out["scenes"],
        sofi_out,
    )
    dimas_out = run_employee(
        "Dimas (Sound Designer)",
        "06_dimas_sound.md",
        f"Ringkasan scene untuk desain audio (tanpa SVG):\n{json.dumps(dimas_scene_inputs, ensure_ascii=False)}\n\nAset SFX Tersedia:\n{json.dumps(available_sfx, ensure_ascii=False)}"
    )
    save_workspace("06_sound_design.json", dimas_out)
    _sanitize_workspace_public_asset_references()
    _sync_remotion_json_assets()

    # ══════════════════════════════════════════════════════
    # STEP 7 ➜ Reza (Motion Coder 2.5D — MainVideo.tsx)
    #   Input: 03_concept.json, 04_script.json, 05_storyboard.json, 06_sound_design.json
    # ══════════════════════════════════════════════════════
    reza_code = run_employee(
        "Reza (Motion Coder 2.5D)", 
        "07_reza_coder.md", 
        (
            f"Design System 2.5D:\n{json.dumps(design_system, ensure_ascii=False)}\n\n"
            f"Script & Word Timings (tersimpan di workspace/04_script.json):\n"
            f"{json.dumps(hafidatus_out, ensure_ascii=False)}\n\n"
            f"Scenes Blueprint Terstruktur:\n{json.dumps(sofi_out, ensure_ascii=False)}\n\n"
            f"Sound Design Dimas:\n{json.dumps(dimas_out, ensure_ascii=False)}\n\n"
            f"Aset audio per scene: remotion_project/public/audio/. "
            f"SFX: {', '.join(available_sfx)}.\n"
            "Wajib impor dan gunakan komponen permanen `Backdrop25D`, "
            "`TopProgressHeader`, `SceneStageCard`, dan `KaraokeSubtitle` "
            "dari `./components/`. Render data scene terstruktur melalui "
            "`word_timings` dari JSON memakai `word`, `start_frame`, dan "
            "`end_frame`; normalisasikan timing ke `text?`/`word?`, "
            "`startFrame`, `endFrame`, `highlightKeyword?`, dan `isKeyword?` "
            "sebelum `<KaraokeSubtitle wordTimings={wordTimings} />`. "
            "`lucide_icon`, `highlight_stat`, `card_layout`, dan "
            "`camera_motion`; jangan menulis SVG "
            "mentah. Audio voiceover harus satu kali memakai "
            "`<Audio src={staticFile('voiceover.mp3')} />`.\n"
            "Setiap pembacaan JSON `designSystem`, `scriptData`, "
            "`scenesBlueprint`, dan `soundDesign` wajib memakai optional "
            "chaining (`?.`) dan nullish fallback (`??`) untuk setiap root "
            "serta sub-key yang mungkin tidak tersedia. Jangan memakai "
            "akses properti chained-dot tanpa guard/fallback.\n"
            "Dilarang merender `layer_composition`, `visual_direction`, "
            "`background_layer`, `midground_layer`, `foreground_layer`, "
            "atau teks `kedalaman 0.75x`; pakai hanya properti visual "
            "terstruktur. Gunakan layout `hero_center`, `stat_gauge`, "
            "`split_compare`, dan `kinetic_callout` secara bergantian. "
            "Durasi wajib 6600-7200 frame pada 60 fps. Terapkan parallax CSS 2.5D, zoom/pan halus, "
            "camera-shake ringan pada stempel, dan hindari Three.js/WebGL. "
            "Data boleh di-embed atau diimpor dari `../../workspace/03_concept.json`, "
            "`../../workspace/05_storyboard.json`, "
            "`../../workspace/06_sound_design.json`; script dari "
            "`../../workspace/04_script.json`. Jika memakai JSON lokal di "
            "`src/`, gunakan hanya `./designSystem.json`, "
            "`./scriptData.json`, `./scenesBlueprint.json`, atau "
            "`./soundDesign.json`."
        ),
        expect_json=False
    )
    save_workspace("07_draft_MainVideo.tsx", reza_code)

    # ══════════════════════════════════════════════════════
    # STEP 8 ➜ Bima (Code QC & Render Engineer — RAM 6GB Safe)
    #   Input: 07_draft_MainVideo.tsx, 04_script.json, daftar SFX
    # ══════════════════════════════════════════════════════
    bima_script_reference = {
        "total_frames": hafidatus_out.get("total_frames"),
        "scenes": [
            {
                "scene_id": scene["scene_id"],
                "scene_role": scene.get("scene_role"),
                "start_frame": scene["start_frame"],
                "duration_frames": scene["duration_frames"],
            }
            for scene in hafidatus_out["scenes"]
        ],
    }
    bima_out = run_employee(
        "Bima (QC & Render)", 
        "08_bima_qc.md", 
        f"Audit dan perbaiki kode MainVideo.tsx berikut ini:\n\n{reza_code}\n\nRingkasan durasi scene (workspace/04_script.json):\n{json.dumps(bima_script_reference, ensure_ascii=False)}\n\nDaftar file SFX tersedia: {json.dumps(available_sfx, ensure_ascii=False)}",
        expect_json=True
    )
    save_workspace("08_qc_report.json", bima_out)

    # ══════════════════════════════════════════════════════
    # RENDER — Pasang kode final & jalankan Remotion CLI (--concurrency=1)
    # ══════════════════════════════════════════════════════
    target_tsx = os.path.join(REMOTION_DIR, "src", "MainVideo.tsx")
    bima_out["clean_tsx_code"] = _sanitize_remotion_tsx(
        bima_out["clean_tsx_code"]
    )
    with open(target_tsx, "w", encoding="utf-8") as f:
        f.write(bima_out["clean_tsx_code"])
    print(f"\n[💾] Kode final MainVideo.tsx berhasil dipasang di proyek Remotion.")

    output_path = render_final_video(zulfi_out["project_metadata"]["project_id"])

    # ══════════════════════════════════════════════════════
    # STEP 9 ➜ Tara (Visual QA / Post-Render Reviewer)
    #   Input: 6 Frame hasil render, 05_storyboard.json, 04_script.json
    # ══════════════════════════════════════════════════════
    sample_frames, still_paths = capture_preview_frames(
        hafidatus_out.get("total_frames", 110 * FPS), hafidatus_out.get("scenes")
    )

    tara_visual_context = _compact_tara_input(
        sofi_out,
        hafidatus_out["scenes"],
    )
    tara_out = run_employee(
        "Tara (Visual QA)",
        "09_tara_visual_qa.md",
        f"Periksa {len(sample_frames)} frame hasil render berikut (frame {sample_frames}), termasuk satu frame dari tiap scene, terhadap ringkasan storyboard dan script. Verifikasi keselarasan visual, komposisi safe zone, serta keterbacaan subtitle. Abaikan aset SVG karena frame hasil render sudah terlampir.\n\nKonteks visual ringkas:\n{json.dumps(tara_visual_context, ensure_ascii=False)}",
        expect_json=True,
        image_paths=still_paths,
    )
    save_workspace("09_visual_qa.json", tara_out)

    # ══════════════════════════════════════════════════════
    # STEP 10 ➜ Kevin (Social Media & Packaging Strategist)
    #   Input: 01_brief.json, 03_concept.json, 04_script.json
    # ══════════════════════════════════════════════════════
    kevin_context = _compact_kevin_context(
        topic,
        zulfi_out,
        zibyan_out,
        hafidatus_out,
    )
    kevin_out = run_employee(
        "Kevin (Social Media Pack)",
        "10_kevin_social.md",
        f"Konteks publikasi ringkas:\n{json.dumps(kevin_context, ensure_ascii=False)}"
    )
    save_workspace("10_publish_pack.json", kevin_out)
    
    print("\n==========================================")
    print(f"🎉 SELESAI! Video siap upload tersedia di:\n{output_path}")
    print(f"📦 Paket caption & thumbnail tersimpan di: workspace/10_publish_pack.json")
    print("==========================================")

if __name__ == "__main__":
    log_token_source()
    parser = argparse.ArgumentParser(description="Xentra Project 2.5D Video Production Pipeline")
    parser.add_argument("topic", nargs="?", help="Topik video pendek (posisional, opsional)")
    parser.add_argument("--topic", dest="topic_option", help="Topik video pendek")
    parser.add_argument(
        "--tts-only",
        action="store_true",
        help="Generate public/voiceover.mp3 and Azure bookmark-aligned scene captions",
    )
    parser.add_argument("--render", action="store_true", help="Render video final ke output/<project_id>.mp4 (--concurrency=1)")
    parser.add_argument("--preview", action="store_true", help="Ambil frame preview per scene ke workspace/preview_frames/")
    args = parser.parse_args()

    if args.tts_only:
        run_tts_only()
    elif args.render:
        run_render_only()
    elif args.preview:
        run_preview_only()
    else:
        ide_video = args.topic_option or args.topic or os.environ.get("VIDEO_TOPIC")
        if not ide_video and sys.stdin.isatty():
            ide_video = input("Masukkan ide/topik video pendek hari ini: ")
        if not ide_video:
            parser.error("Provide a topic with --topic, VIDEO_TOPIC, or the positional argument.")
        start_production(ide_video)