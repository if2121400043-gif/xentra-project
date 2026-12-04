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

const SCENES = (scriptData.scenes ?? []) as Scene[];
const STORYBOARD = (storyboardData.scenes_blueprint ?? []) as StoryboardScene[];
const SFX_BY_SCENE = (soundDesignData.scene_sfx_events ??
  []) as SceneSoundEvents[];
const TOPIC =
  conceptData.concept?.angle_title || 'Xentra Project • Cerita Sains';

const toKaraokeWordTimings = (scene: Scene): KaraokeWordTiming[] =>
  (scene.word_timings ?? []).map((timing) => ({
    text: timing.text,
    word: timing.word,
    startFrame: timing.start_frame,
    endFrame: timing.end_frame,
    highlightKeyword: timing.highlight_keyword ?? scene.highlight_keyword,
    isKeyword: timing.is_keyword,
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
        (item) => item.scene_id === scene.scene_id,
      );
      const events =
        SFX_BY_SCENE.find((entry) => entry.scene_id === scene.scene_id)
          ?.events ?? [];
      const wordTimings = toKaraokeWordTimings(scene);

      return (
        <Sequence
          key={scene.scene_id}
          from={scene.start_frame}
          durationInFrames={Math.max(1, scene.duration_frames)}
          name={`Scene ${scene.scene_id}: ${scene.scene_role}`}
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
                event.offset_frame >= 0 &&
                event.offset_frame < scene.duration_frames,
            )
            .map((event, eventIndex) => (
              <Sequence
                key={`${scene.scene_id}-${eventIndex}`}
                from={event.offset_frame}
                durationInFrames={Math.max(
                  1,
                  scene.duration_frames - event.offset_frame,
                )}
                name={`${event.sfx_file} scene ${scene.scene_id}`}
              >
                <Audio
                  src={staticFile(event.sfx_file)}
                  volume={event.volume}
                />
              </Sequence>
            ))}
        </Sequence>
      );
    })}
  </AbsoluteFill>
);
