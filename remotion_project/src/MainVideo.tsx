import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Sequence,
  staticFile,
} from 'remotion';
import conceptData from '../../workspace/03_concept.json';
import scriptData from '../../workspace/04_script.json';
import storyboardData from '../../workspace/05_storyboard.json';
import soundDesignData from '../../workspace/06_sound_design.json';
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
  audio_file: string;
  on_screen_headline: string;
  on_screen_subtext: string;
  highlight_keyword?: string;
  word_timings: ScriptWordTiming[];
}

interface StoryboardScene {
  scene_id: number;
  layout_template?: string;
  mascot_overlay?: {
    asset_file?: string;
    expression_context?: string;
  };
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
    card_layout?: string;
    mascot_expression?: string;
    important_stamp?: string;
    callout_value?: string;
    headline?: string;
    subtext?: string;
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
  CONCEPT_DATA?.concept?.angle_title ?? 'Xentra Project • Cerita Sains';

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
      const sceneId = scene?.scene_id ?? sceneIndex + 1;
      const sceneStart = scene?.start_frame ?? 0;
      const sceneDuration = Math.max(1, scene?.duration_frames ?? 1);
      const sceneRole = scene?.scene_role ?? 'Scene';
      const wordTimings = toKaraokeWordTimings(scene);

      return (
        <Sequence
          key={sceneId}
          from={sceneStart}
          durationInFrames={sceneDuration}
          name={`Scene ${sceneId}: ${sceneRole}`}
        >
          <AbsoluteFill style={{ overflow: 'hidden' }}>
            <Backdrop25D />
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
