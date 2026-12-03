---
name: xentra-project
description: >-
  Run the full 10-step Xentra Project 2.5D Full-Scene Storytelling Reels/TikTok
  production pipeline directly in chat (lightweight for 6GB RAM without Three.js)
  without relying on external model API availability or rate limits. Activate whenever the
  user asks to produce, create, or run a Xentra Project video for a topic.
---

# Xentra Project 2.5D Full-Scene Storytelling Production Pipeline

Execute the 10 employee SOPs in [employees/](../../../employees/) **strictly in order from 01 to 10**, passing each step's output into the next. Do not invoke an external LLM via `run_office.py` default mode; instead, author each employee output directly following its SOP JSON schema, and invoke `run_office.py` only with utility flags for local TTS synthesis, rendering (`--concurrency=1`), and still-frame capture.

## Sequential Workflow

1. **Step 1 — Zulfi (CIO)**: Read [01_zulfi_cio.md](../../../employees/01_zulfi_cio.md). Generate brief & technical constraints (`project_id` format `XP_YYYYMMDD_XXX`, `visual_style_mode: "2.5d_full_scene_storytelling"`, Hook-First structure without stiff self-intro at 0s, `min_duration_seconds: 90`, `max_duration_seconds: 120`, `fps: 60`, `mascot_intro_required: true`, `mascot_watermark_required: true`, `audience_topic_question_required: true`) and save raw JSON to `workspace/01_brief.json`.
2. **Step 2 — Nadia (Researcher)**: Read [02_nadia_researcher.md](../../../employees/02_nadia_researcher.md) and `workspace/01_brief.json`. Verify 6–8 core facts and 2–3 metrics via web search (with clear source attribution & balanced perspectives for sensitive/political topics) before writing so content supports 90–120s cleanly. Save raw JSON to `workspace/02_research.json`.
3. **Step 3 — Zibyan (Creative Director)**: Read [03_zibyan_kadep.md](../../../employees/03_zibyan_kadep.md), `workspace/01_brief.json`, and `workspace/02_research.json`. Define **2.5D Full-Scene Storytelling** rules (`scene_presentation: "full_bleed_stage"`, Hook-First curiosity opener + second-3 Zulfi explainer bridge with `zulfi_mikir.png`, mascot expression rotation `zulfi_kaget`/`mikir`/`senyum`, relaxed voiceover tone `voiceover_tone: "relaxed_conversational"`, top-left yellow-black context badge, top-right Zulfi watermark, 1–2 word outlined subtitles with yellow active pill, slanted rubber-stamp callouts, hard cuts/whip motion, `use_threejs: false`). Save raw JSON to `workspace/03_concept.json`.
4. **Step 4 — Hafidatus (Scriptwriter) + Azure Speech Sync**:
   - Read [04_hafidatus_script.md](../../../employees/04_hafidatus_script.md) plus `01_brief.json`, `02_research.json`, `03_concept.json`. Ensure 16–20 scenes totaling 90–120s (`5400–7200` frames at 60 fps) with **Hook-First** structure, relaxed spoken Indonesian, and `~10–14` words per content scene: Scene 1 = Curiosity Hook at 0s (`3–4s`, NO self-intro), Scene 2 = Zulfi Hook-Bridge starting around 3–4s (4–6 words, at most 3 seconds, e.g. `"Zulfi bongkar rahasianya!"`), Scene 3..N-1 = Content, Final Scene = CTA asking audience what topic they want next.
   - Apply **Azure Speech SSML & phonetic optimization** with `en-US-BrianMultilingualNeural`: wrap all Indonesian text in `<lang xml:lang="id-ID">` inside `<prosody rate="+10%" pitch="+2Hz">`, add 300 ms breaks at sentence endings and comma-separated clause boundaries, and provide casual spoken `full_tts_script` plus one-to-one `tts_phonetic_text` aliases for abbreviations/foreign terms while preserving subtitle spelling.
   - Write raw JSON draft to `workspace/04_script.json`.
   - Run TTS synchronization in PowerShell from the workspace root:
     ```powershell
     python run_office.py --tts-only
     ```
   - Verify `total_frames` sits within `5400–7200` at 60 fps, `voiceover.mp3` exists, `audio_sync_mode` is `azure_bookmark_word_boundaries`, and every `word_timings` entry comes from an Azure bookmark timestamp.
5. **Step 5 — Sofi (Storyboard 2.5D Full-Scene & SVG)**: Read [05_sofi_storyboard.md](../../../employees/05_sofi_storyboard.md) plus `02_research.json`, `03_concept.json`, and synced `04_script.json`. Inspect `remotion_project/public/mascot/` for available expression poses (`zulfi_kaget.png`, `zulfi_mikir.png`, `zulfi_senyum.png`, `zulfi_mascot.png`, `zulfi_avatar.png`) and rotate expressions across hook, fact explanations, and closing CTA. Define full-bleed 9:16 `layer_composition`, `sfx_moments`, `camera_shake_frame`, and varied consecutive shot templates (`full_stage_wide`, `puppet_closeup`, `split_screen_dual`, `floor_perspective_action`, `slanted_stamp_spotlight`, `mascot_stage_intro`, `stage_cta_finale`). Save raw JSON to `workspace/05_storyboard.json`.
6. **Step 6 — Dimas (Sound Designer)**: List available files in `remotion_project/public/sfx/`, read [06_dimas_sound.md](../../../employees/06_dimas_sound.md) plus `04_script.json` and `05_storyboard.json`. Map lightweight SFX (`whoosh`, `pop`, `ding`, `chime`, `click`, `glitch`) synced with scene cuts, slanted stamp slams, and voiceover `word_timings`. Use ONLY existing files in `sfx/`. Save raw JSON to `workspace/06_sound_design.json`.
7. **Step 7 — Reza (Motion Coder)**: Read [07_reza_coder.md](../../../employees/07_reza_coder.md) plus `03_concept.json`, `04_script.json`, `05_storyboard.json`, and `06_sound_design.json`. Implement **2.5D Full-Scene Storytelling** (full-bleed environments, perspective floors, cast shadows, scene-specific animated vector diagrams and varied layouts, mascot expression switching `zulfi_kaget`/`mikir`/`senyum`, NO Three.js, NO heavy CSS blur), continuous camera motion & hard cuts without dark gaps, damped camera-shake on stamp hits, `<ZulfiWatermark badgePosition="top_right" />` + `<ZulfiIntroScene layoutMode="full_stage" mascotAsset="mascot/zulfi_mikir.png" ... />` from `./components/ZulfiMascot`, top-left yellow-black context badge, bottom 1–2 word outlined `LiveCaptions` with Azure bookmark timings, and audience-question CTA stage (`zulfi_senyum.png`). Do not inject model-generated raw SVG strings into the DOM. Write `workspace/07_draft_MainVideo.tsx`.
8. **Step 8 — Bima (Code QC) + Lint + Render**:
   - Read [08_bima_qc.md](../../../employees/08_bima_qc.md). Audit `workspace/07_draft_MainVideo.tsx` against all 10 checkpoints (including `--concurrency=1` for 6GB RAM safety and valid `staticFile` paths).
   - Save report JSON to `workspace/08_qc_report.json` and write clean TSX to `remotion_project/src/MainVideo.tsx`.
   - Verify TypeScript & Remotion ESLint rules pass with zero errors and zero warnings:
     ```powershell
     cd remotion_project; npm run lint
     ```
   - Render final MP4 (enforces `--concurrency=1`):
     ```powershell
     python run_office.py --render
     ```
9. **Step 9 — Tara (Visual QA)**:
   - Capture one midpoint PNG per scene, plus Hook, Bridge, and CTA endpoints when not already represented, to `workspace/preview_frames/`:
     ```powershell
     python run_office.py --preview
     ```
   - Inspect every PNG file using `read_file` alongside `workspace/05_storyboard.json` and `workspace/04_script.json`, verifying Hook-First opening, mascot expression variations, full-bleed stages, slanted stamps, top-left yellow context badge, top-right Zulfi watermark, and bottom 1–2 word outlined yellow-pill subtitles never overlap inside the 9:16 safe zone (`top >= 250, bottom >= 350, left >= 80, right >= 140`).
   - Follow [09_tara_visual_qa.md](../../../employees/09_tara_visual_qa.md) and save `workspace/09_visual_qa.json`. Fix and re-render if any visual defect is found.
10. **Step 10 — Kevin (Social Media Strategist)**: Read [10_kevin_social.md](../../../employees/10_kevin_social.md) plus `01_brief.json`, `03_concept.json`, and `04_script.json`. Save raw JSON to `workspace/10_publish_pack.json`, ensuring caption and pinned comment echo the audience question for future topic ideas and include `#XentraProject`.

## Verification Checklist

- Every JSON file in `workspace/` (`01_brief.json` .. `10_publish_pack.json`) parses cleanly as valid JSON.
- `total_frames` is between `5400` and `7200` (`90–120s` / 1.5–2 minutes at 60 fps), Scene 1 is Hook-First (`scene_role: "hook"`), Scene 2 is Zulfi Hook-Bridge (`scene_role: "cio_intro"`), and final scene has `scene_role: "audience_cta"`.
- `npm run lint` in `remotion_project/` exits 0 with 0 warnings/errors.
- Final MP4 exists in `output/<project_id>.mp4` rendered with `--concurrency=1`.
- Every scene preview frame inspected visually (`visual_qa_passed: true`).
