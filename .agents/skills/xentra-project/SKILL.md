---
name: xentra-project
description: >-
  Run the full 10-step Xentra Project 2.5D Full-Scene Storytelling Reels/TikTok
  production pipeline directly in chat (lightweight for 6GB RAM without Three.js)
  or inspect and verify its stages via run_office.py utility modes. Activate whenever
  the user asks to produce, create, or run a Xentra Project video for a topic.
---

# Xentra Project 2.5D Full-Scene Storytelling Production Pipeline

Execute the 10 employee SOPs in [employees/](../../../employees/) **strictly in order from 01 to 10**, passing each step's output into the next. Keep the pipeline generic for any topic (science, history, society, technology, how-to, or sensitive legal/political issues) without domain-specific assumptions, persona/mascot references, or raw LLM SVG strings.

## Technical Baseline

- **Canvas & Render**: `1080x1920`, `60 fps`, JPEG (`quality=95`) frame format + `crf=16` + `yuv420p` (`remotion.config.ts`), default `--concurrency=1` (override via `REMOTION_CONCURRENCY` in CI), NO Three.js / WebGL / CSS transitions / heavy blur.
- **Timeline**: **15–18 scenes**, **110–120 seconds** (`6600–7200` frames at 60 fps, with hard post-revision fallback tolerance `95–130s` / `5700–7800` frames in `run_office.py`).
- **Voiceover**: Single full-track `voiceover.mp3` using Azure AI Speech `id-ID-ArdiNeural` (`rate="+6%"`, `pitch="+1Hz"`, 150 ms comma / 250 ms sentence SSML breath breaks, `azure_bookmark_word_boundaries`).
- **Safe Zones**: top `250px`, bottom `350px`, left `80px`, right `140px`.

## Sequential Workflow

1. **Step 1 — Zulfi (CIO Role)**: Read [01_zulfi_cio.md](../../../employees/01_zulfi_cio.md). Generate `workspace/01_brief.json` (`project_id` format `XP_YYYYMMDD_XXX`, `visual_style_mode: "2.5d_full_scene_storytelling"`, `fps: 60`, `110–120` seconds / `6600–7200` frames, `render_concurrency: 1`). Hook starts at frame 0 with no self-intro.
2. **Step 2 — Nadia (Researcher)**: Read [02_nadia_researcher.md](../../../employees/02_nadia_researcher.md) and `workspace/01_brief.json`. Verify 6–8 core facts and 2–3 metrics via authoritative sources, assigning `claim_confidence` (`kuat | sedang | lemah | diperdebatkan`) and `safe_wording`. Weak/debated claims cannot become big number stamps. Save raw JSON to `workspace/02_research.json`.
3. **Step 3 — Zibyan (Creative Director)**: Read [03_zibyan_kadep.md](../../../employees/03_zibyan_kadep.md), `01_brief.json`, and `02_research.json`. Define topic-fitted palette (`design_system.palette`), structured `content_outline` (Hook -> explicit framework -> single-claim points -> myth vs fact if applicable -> payoff -> specific CTA linked to hook), and optional `scene_plan`. Save raw JSON to `workspace/03_concept.json`.
4. **Step 4 — Hafidatus (Scriptwriter) + Azure Speech Sync**:
   - Read [04_hafidatus_script.md](../../../employees/04_hafidatus_script.md) plus `01_brief.json`, `02_research.json`, `03_concept.json`. Write **15–18 scenes** totaling **270–290 words**: Scene 1 (`hook`) at 0s, middle scenes (`content`, one new claim per scene, no repeated numbers or terms, no ungrounded absolutes), final scene (`audience_cta` ending with a `?` question inviting future topic ideas).
   - Provide natural `tts_phonetic_text` (1:1 word token parity) for foreign/loanwords without letter-by-letter hyphenation; `full_tts_script` must match concatenated `voiceover_text`. Save draft to `workspace/04_script.json`.
   - Synthesize full-track Azure `public/voiceover.mp3` & extract bookmark timings:
     ```powershell
     python run_office.py --tts-only
     ```
5. **Step 5 — Sofi (Storyboard & Visual Motifs)**: Read [05_sofi_storyboard.md](../../../employees/05_sofi_storyboard.md) plus `02_research.json`, `03_concept.json`, and synced `04_script.json`. Assign content-appropriate `elements.visual_motif` (`big_number`, `versus_cards`, `myth_vs_fact`, `process_flow`, `signal_wave`, `dot_map`, `list_reveal`, `cta_comment`), `tone` (`danger | info | positive | neutral`), `lucide_icon`, `split_items`, and `beats` (`keyword` + `effect`). Pipeline calls `_normalize_storyboard`, `_snap_storyboard_to_word_timings`, and `_lint_script` before saving `workspace/05_storyboard.json`.
6. **Step 6 — Dimas (Sound Designer)**: Read [06_dimas_sound.md](../../../employees/06_dimas_sound.md). Use ONLY existing files in `remotion_project/public/sfx/` (`whoosh.wav`, `pop.wav`, `ding.wav`, `chime.wav`, `click.wav`, `glitch.wav`) matching Sofi's snapped `sfx_moments[].offset_frame` without shifting them. Save to `workspace/06_sound_design.json`.
7. **Step 7 — Reza (Motion Coder)**: Read [07_reza_coder.md](../../../employees/07_reza_coder.md). Render compositions using `./designSystem.json`, `./scriptData.json`, `./scenesBlueprint.json`, `./soundDesign.json` (synced via `_sync_remotion_json_assets()`) and the four permanent components in `remotion_project/src/components/` (`<Backdrop25D />`, `<TopProgressHeader />`, `<SceneStageCard />`, `<KaraokeSubtitle />`) backed by `src/theme.ts`. Single track `<Audio src={staticFile('voiceover.mp3')} />`. Write `workspace/07_draft_MainVideo.tsx`.
8. **Step 8 — Bima (Code QC) + Lint + Render**:
   - Read [08_bima_qc.md](../../../employees/08_bima_qc.md). Audit `07_draft_MainVideo.tsx`, save `workspace/08_qc_report.json`, and install clean code to `remotion_project/src/MainVideo.tsx`.
   - Verify TypeScript & ESLint:
     ```powershell
     cd remotion_project; npm run lint
     ```
   - Render MP4 (enforces `--concurrency=1` unless overridden by `REMOTION_CONCURRENCY`):
     ```powershell
     python run_office.py --render
     ```
9. **Step 9 — Tara (Visual QA)**:
   - Capture preview frames across scenes to `workspace/preview_frames/`:
     ```powershell
     python run_office.py --preview
     ```
   - Visually inspect captured frames using `read_file` against `05_storyboard.json` and `04_script.json`, checking frame-0 hook visibility, non-duplicated card text, semantic palette colors, safe zone compliance, segmented progress bar, and subtitle legibility. Save `workspace/09_visual_qa.json`.
10. **Step 10 — Kevin (Social Media Strategist)**: Read [10_kevin_social.md](../../../employees/10_kevin_social.md). Generate `workspace/10_publish_pack.json` with thumbnail text, 3 hook titles, balanced caption linking CTA question to next topic, pinned comment idea, and 5–8 hashtags including `#XentraProject`.

## Verification Checklist

- `cd remotion_project && npm run lint` exits 0 with zero errors or warnings.
- `python -m py_compile run_office.py` and `python -m unittest discover tests` pass completely.
- Total duration is `6600–7200` frames (`110–120s` at `60 fps`), `15–18` scenes, `scene_role` starts with `hook` and ends with `audience_cta`.
- `output/<project_id>.mp4` renders with `--concurrency=1` and still previews pass safe-zone & zero-duplication inspection.
