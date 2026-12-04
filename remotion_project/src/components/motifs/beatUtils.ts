import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Award,
  Ban,
  BarChart3,
  BatteryCharging,
  BookOpen,
  Brain,
  Camera,
  Check,
  CheckCircle,
  Clock3,
  Cloud,
  Code2,
  Compass,
  Cpu,
  Crosshair,
  Database,
  Dna,
  Droplets,
  Eye,
  FileText,
  Fingerprint,
  Flame,
  Gauge,
  Gavel,
  Globe,
  Hammer,
  Heart,
  HeartPulse,
  HelpCircle,
  History,
  Hourglass,
  Info,
  KeyRound,
  Landmark,
  Layers,
  Lightbulb,
  Lock,
  MapPin,
  Megaphone,
  MessageSquare,
  Microscope,
  Moon,
  Newspaper,
  Orbit,
  PieChart,
  Radio,
  Scale,
  ScrollText,
  Search,
  Server,
  Shield,
  Siren,
  Smartphone,
  Sparkles,
  Sun,
  Target,
  Terminal,
  Thermometer,
  Timer,
  TrendingDown,
  TrendingUp,
  Triangle,
  Unlock,
  Users,
  Volume2,
  Waves,
  Wifi,
  Wind,
  Wrench,
  XCircle,
  Zap,
  type LucideIcon,
} from 'lucide-react';
import { interpolate } from 'remotion';
import type {
  BeatEffect,
  RawWordTiming,
  ResolvedBeatFrames,
  SceneBeatItem,
  SceneCardLayout,
  SplitItem,
  VisualMotif,
} from './types';

export const ICONS: Record<string, LucideIcon> = {
  Activity,
  AlertTriangle,
  ArrowRight,
  Award,
  Ban,
  BarChart3,
  BatteryCharging,
  BookOpen,
  Brain,
  Camera,
  Check,
  CheckCircle,
  CheckCircle2: CheckCircle,
  Clock: Clock3,
  Clock3,
  Cloud,
  Code2,
  Compass,
  Cpu,
  Crosshair,
  Database,
  Dna,
  Droplets,
  Eye,
  FileText,
  Fingerprint,
  Flame,
  Gauge,
  Gavel,
  Globe,
  Hammer,
  Heart,
  HeartPulse,
  HelpCircle,
  History,
  Hourglass,
  Info,
  KeyRound,
  Landmark,
  Layers,
  Lightbulb,
  Lock,
  MapPin,
  Megaphone,
  MessageSquare,
  Microscope,
  Moon,
  Newspaper,
  Orbit,
  PieChart,
  Radio,
  Scale,
  ScrollText,
  Search,
  Server,
  Shield,
  Siren,
  Smartphone,
  Sparkles,
  Sun,
  Target,
  Terminal,
  Thermometer,
  Timer,
  TrendingDown,
  TrendingUp,
  Triangle,
  Unlock,
  Users,
  Volume2,
  Waves,
  Wifi,
  Wind,
  Wrench,
  XCircle,
  Zap,
};

export const VALID_MOTIFS: ReadonlySet<VisualMotif> = new Set([
  'big_number',
  'versus_cards',
  'myth_vs_fact',
  'process_flow',
  'signal_wave',
  'dot_map',
  'list_reveal',
  'cta_comment',
]);

export const resolveIcon = (iconName: unknown): LucideIcon => {
  if (typeof iconName === 'string' && iconName in ICONS) {
    return ICONS[iconName];
  }
  return Sparkles;
};

export const resolveMotif = (motif: unknown): VisualMotif | null => {
  if (typeof motif === 'string' && VALID_MOTIFS.has(motif as VisualMotif)) {
    return motif as VisualMotif;
  }
  return null;
};

const LAYOUTS: SceneCardLayout[] = [
  'hero_center',
  'stat_gauge',
  'split_compare',
  'kinetic_callout',
];

export const getFallbackLayout = (
  requestedLayout: string | undefined,
  sceneId: number,
): SceneCardLayout => {
  if (
    requestedLayout === 'hero_center' ||
    requestedLayout === 'stat_gauge' ||
    requestedLayout === 'split_compare' ||
    requestedLayout === 'kinetic_callout'
  ) {
    return requestedLayout;
  }
  return LAYOUTS[(Math.max(1, sceneId) - 1) % LAYOUTS.length];
};

export const parseValidSplitItems = (
  items: unknown,
): [SplitItem, SplitItem] | null => {
  if (!Array.isArray(items) || items.length < 2) {
    return null;
  }
  const clean = items
    .map((item) => ({
      label: typeof item?.label === 'string' ? item.label.trim() : '',
      text: typeof item?.text === 'string' ? item.text.trim() : '',
    }))
    .filter((item) => item.label.length > 0 && item.text.length > 0);

  if (clean.length < 2) {
    return null;
  }
  return [clean[0], clean[1]];
};

const normalizeToken = (value: string): string =>
  value
    .toLowerCase()
    .replace(/^[^a-z0-9]+|[^a-z0-9]+$/g, '');

export const findKeywordStartFrame = (
  wordTimings: RawWordTiming[] | undefined,
  keyword: string | undefined,
  durationFrames: number,
): number | null => {
  if (!Array.isArray(wordTimings) || !keyword) {
    return null;
  }
  const target = normalizeToken(keyword.trim());
  if (!target) {
    return null;
  }
  for (const timing of wordTimings) {
    const rawWord = String(timing?.word ?? timing?.text ?? '');
    const normalizedWord = normalizeToken(rawWord);
    const matches =
      normalizedWord === target ||
      normalizedWord.includes(target) ||
      (normalizedWord.length >= 3 && target.includes(normalizedWord));
    if (matches) {
      const start = timing?.start_frame ?? timing?.startFrame;
      if (typeof start === 'number' && Number.isFinite(start)) {
        return Math.max(0, Math.min(Math.max(1, durationFrames) - 1, start));
      }
    }
  }
  return null;
};

export const resolveSceneBeats = (
  wordTimings: RawWordTiming[] | undefined,
  rawBeats: SceneBeatItem[] | undefined,
  highlightKeyword: string | undefined,
  defaultStampDelay: number,
  durationFrames: number,
): ResolvedBeatFrames => {
  const safeDuration = Math.max(1, durationFrames);
  const clampedStampDefault = Math.max(
    0,
    Math.min(safeDuration - 1, defaultStampDelay),
  );
  const beatList: SceneBeatItem[] =
    Array.isArray(rawBeats) && rawBeats.length > 0
      ? rawBeats
      : highlightKeyword
        ? [{ keyword: highlightKeyword, effect: 'stamp' }]
        : [];

  let stampFrame: number | null = null;
  let counterFrame: number | null = null;
  let swapFrame: number | null = null;
  let highlightFrame: number | null = null;
  const punchFrames: number[] = [];

  for (const beat of beatList) {
    const matched = findKeywordStartFrame(
      wordTimings,
      beat?.keyword,
      safeDuration,
    );
    if (matched === null) {
      continue;
    }
    const effect = (beat?.effect ?? 'stamp') as BeatEffect;
    if (effect === 'stamp' && stampFrame === null) {
      stampFrame = matched;
    } else if (effect === 'counter' && counterFrame === null) {
      counterFrame = matched;
    } else if (effect === 'punch') {
      punchFrames.push(matched);
    } else if (effect === 'swap' && swapFrame === null) {
      swapFrame = matched;
    } else if (effect === 'highlight' && highlightFrame === null) {
      highlightFrame = matched;
    }
  }

  if (stampFrame === null && highlightKeyword) {
    stampFrame = findKeywordStartFrame(
      wordTimings,
      highlightKeyword,
      safeDuration,
    );
  }

  const resolvedStamp = stampFrame ?? clampedStampDefault;
  const resolvedCounter = counterFrame ?? Math.min(resolvedStamp, 18);

  return {
    stampFrame: resolvedStamp,
    counterFrame: resolvedCounter,
    punchFrames,
    swapFrame,
    highlightFrame,
  };
};

export const computeBeatPunchScale = (
  frame: number,
  punchFrames: number[],
): number => {
  let peak = 1;
  for (const pf of punchFrames) {
    const dt = frame - pf;
    if (dt >= 0 && dt <= 24) {
      const pulse = interpolate(
        dt,
        [0, 6, 16, 24],
        [1, 1.06, 1.02, 1],
        { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
      );
      if (pulse > peak) {
        peak = pulse;
      }
    }
  }
  return peak;
};

export const computeDampedStampShake = (
  frame: number,
  triggerFrame: number,
): { x: number; y: number } => {
  const dt = frame - triggerFrame;
  if (dt < 0 || dt > 22) {
    return { x: 0, y: 0 };
  }
  const decay = Math.exp(-dt * 0.16);
  return {
    x: Math.sin(dt * 0.52) * decay * 9,
    y: Math.cos(dt * 0.68) * decay * 5,
  };
};
