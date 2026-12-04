import type { SemanticTone, XentraPalette } from '../../theme';

export type SceneCardLayout =
  | 'hero_center'
  | 'stat_gauge'
  | 'split_compare'
  | 'kinetic_callout';

export type VisualMotif =
  | 'big_number'
  | 'versus_cards'
  | 'myth_vs_fact'
  | 'process_flow'
  | 'signal_wave'
  | 'dot_map'
  | 'list_reveal'
  | 'cta_comment';

export type BeatEffect = 'stamp' | 'counter' | 'punch' | 'swap' | 'highlight';

export interface SceneBeatItem {
  keyword?: string;
  effect?: BeatEffect | string;
}

export interface SplitItem {
  label?: string;
  text?: string;
}

export interface RawWordTiming {
  word?: string;
  text?: string;
  start_frame?: number;
  startFrame?: number;
  end_frame?: number;
  endFrame?: number;
}

export interface SceneCardData {
  scene_id?: number;
  scene_role?: string;
  start_frame?: number;
  duration_frames?: number;
  on_screen_headline?: string;
  on_screen_subtext?: string;
  highlight_keyword?: string;
  word_timings?: RawWordTiming[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [key: string]: any;
}

export interface SceneBlueprintData {
  scene_id?: number;
  context_badge_text?: string;
  layout_template?: string;
  animation_preset?: {
    camera_motion?: string;
    camera_shake_frame?: number | null;
    stamp_style?: string;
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
    tone?: SemanticTone | string;
    important_stamp?: string;
    callout_value?: string;
    headline?: string;
    subtext?: string;
    context_badge_text?: string;
    split_labels?: string[];
    split_items?: SplitItem[];
    beats?: SceneBeatItem[];
    steps?: string[];
    list_items?: string[];
  };
}

export interface ResolvedBeatFrames {
  stampFrame: number;
  counterFrame: number;
  punchFrames: number[];
  swapFrame: number | null;
  highlightFrame: number | null;
}

export interface MotifRenderContext {
  frame: number;
  fps: number;
  durationFrames: number;
  palette: XentraPalette;
  positiveColor: string;
  toneColor: string;
  headline: string;
  subtext: string;
  highlightStat: string;
  stamp: string;
  beats: ResolvedBeatFrames;
  headingFontFamily: string;
  bodyFontFamily: string;
  elements?: SceneBlueprintData['elements'];
  icon: React.ComponentType<{
    size?: number;
    strokeWidth?: number;
    color?: string;
  }>;
  iconEntry: number;
  textEntry: number;
  stampEntry: number;
}
