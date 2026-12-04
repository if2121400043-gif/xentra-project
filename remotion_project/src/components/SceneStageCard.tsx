import React from 'react';
import {
  Brain,
  CircleCheck,
  CircleQuestionMark,
  Clock,
  Dna,
  Eye,
  Shield,
  Skull,
  Sparkles,
  Triangle,
  Zap,
  type LucideIcon,
} from 'lucide-react';
import { loadFont } from '@remotion/google-fonts/Inter';
import {
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

const { fontFamily: interFontFamily } = loadFont('normal', {
  weights: ['400', '600', '700', '800'],
  subsets: ['latin'],
});

type MascotExpression = 'kaget' | 'mikir' | 'senyum';

interface SceneCardData {
  scene_id?: number;
  scene_role?: string;
  duration_frames?: number;
  on_screen_headline?: string;
  on_screen_subtext?: string;
  [key: string]: any;
}

interface SceneBlueprintData {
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
    camera_motion?: string;
    important_stamp?: string;
    callout_value?: string;
    headline?: string;
    subtext?: string;
  };
}

interface SceneStageCardProps {
  scene?: SceneCardData | null;
  blueprint?: SceneBlueprintData;
}

const ICONS: Record<string, LucideIcon> = {
  Eye,
  Skull,
  Dna,
  AlertTriangle: Triangle,
  Triangle,
  Zap,
  Sparkles,
  Shield,
  Brain,
  Clock,
  CheckCircle2: CircleCheck,
  CircleCheck,
  CircleQuestionMark,
};

const DEFAULT_ICONS = [
  Eye,
  Brain,
  Zap,
  Sparkles,
  Brain,
  Eye,
  Dna,
  CircleQuestionMark,
  Clock,
  Triangle,
  Dna,
  Shield,
  CircleCheck,
  Brain,
  Sparkles,
  CircleQuestionMark,
];

const MASCOT_ASSETS: Record<MascotExpression, string> = {
  kaget: 'mascot/zulfi_kaget.png',
  mikir: 'mascot/zulfi_mikir.png',
  senyum: 'mascot/zulfi_senyum.png',
};

const normalizeExpression = (value?: string): MascotExpression =>
  value === 'kaget' || value === 'mikir' || value === 'senyum'
    ? value
    : 'mikir';

const AnimatedCounter: React.FC<{ value: string; delay: number }> = ({
  value,
  delay,
}) => {
  const frame = useCurrentFrame();
  const match = value.match(/^([^0-9]*)(\d+(?:[.,]\d+)?)(.*)$/);

  if (!match) {
    return <span>{value}</span>;
  }

  const [, prefix, rawNumber, suffix] = match;
  const target = Number(rawNumber.replace(',', '.'));
  const progress = interpolate(
    frame,
    [delay, delay + 24],
    [0, 1],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const current = Math.round(target * progress);

  return (
    <span>
      {prefix}
      {current}
      {suffix}
    </span>
  );
};

export const SceneStageCard: React.FC<SceneStageCardProps> = ({
  scene,
  blueprint,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const elements = blueprint?.elements;
  const sceneId = scene?.scene_id ?? 1;
  const sceneRole = scene?.scene_role ?? 'content';
  const durationFrames = Math.max(1, scene?.duration_frames ?? 1);
  const headline = elements?.headline ?? scene?.on_screen_headline ?? '';
  const subtext = elements?.subtext ?? scene?.on_screen_subtext ?? '';
  const highlightStat =
    elements?.highlight_stat ||
    elements?.callout_value ||
    elements?.important_stamp ||
    '';
  const iconName = elements?.lucide_icon || '';
  const Icon =
    ICONS[iconName] ||
    DEFAULT_ICONS[(sceneId - 1) % DEFAULT_ICONS.length];
  const expression = normalizeExpression(
    elements?.mascot_expression ||
      blueprint?.mascot_overlay?.expression_context ||
      (sceneRole === 'hook'
        ? 'kaget'
        : sceneRole === 'audience_cta'
          ? 'senyum'
          : 'mikir'),
  );
  const mascotAsset = MASCOT_ASSETS[expression];
  const cardLayout =
    elements?.card_layout || blueprint?.layout_template || '';
  const mascotFirst = cardLayout === 'mascot_left';
  const cameraMotion =
    elements?.camera_motion ||
    blueprint?.animation_preset?.camera_motion ||
    (cardLayout.includes('split') ? 'pan_up' : 'zoom_in');
  const stampDelay =
    blueprint?.animation_preset?.stagger_delays?.stamp ?? 8;
  const shakeFrame =
    blueprint?.animation_preset?.camera_shake_frame ??
    (cameraMotion === 'stamp_shake' ? stampDelay + 8 : null);
  const propsDelay =
    blueprint?.animation_preset?.stagger_delays?.props ?? 4;

  const cardEntry = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 118, mass: 0.82 },
  });
  const iconEntry = spring({
    frame: Math.max(0, frame - propsDelay),
    fps,
    config: { damping: 11, stiffness: 175, mass: 0.72 },
  });
  const contentEntry = spring({
    frame: Math.max(0, frame - propsDelay - 4),
    fps,
    config: { damping: 14, stiffness: 135, mass: 0.82 },
  });
  const stampEntry = spring({
    frame: Math.max(0, frame - stampDelay),
    fps,
    config: { damping: 10, stiffness: 190, mass: 0.7 },
  });
  const cameraPush = interpolate(
    frame,
    [0, durationFrames],
    [
      1,
      cameraMotion === 'zoom_in' ||
      cameraMotion === 'slow_zoom_in' ||
      cameraMotion === 'punch_zoom'
        ? 1.055
        : 1.025,
    ],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const elapsedShake =
    shakeFrame === null || shakeFrame === undefined
      ? -1
      : frame - shakeFrame;
  const shake =
    elapsedShake < 0
      ? 0
      : Math.sin(elapsedShake * 2.2) *
        Math.exp(-elapsedShake * 0.18) *
        5;
  const cameraY =
    cameraMotion === 'pan_up' ||
    cameraMotion === 'gentle_pan_left' ||
    cameraMotion === 'gentle_pan_right'
      ? interpolate(
          frame,
          [0, durationFrames],
          cameraMotion === 'gentle_pan_left'
            ? [8, -16]
            : cameraMotion === 'gentle_pan_right'
              ? [-8, 16]
              : [8, -16],
          { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
        )
      : 0;
  const counterDelay = stampDelay;
  const iconSize = 184;
  const isCta = sceneRole === 'audience_cta';
  const mascotWidth = isCta ? 380 : 340;

  return (
    <div
      style={{
        position: 'absolute',
        left: '50%',
        top: '57%',
        width: 900,
        minHeight: 700,
        boxSizing: 'border-box',
        padding: 38,
        borderRadius: 38,
        border: '2px solid rgba(255,255,255,0.32)',
        background:
          'linear-gradient(145deg, rgba(30, 41, 59, 0.94), rgba(15, 23, 42, 0.84))',
        boxShadow:
          '0 30px 80px rgba(2, 6, 23, 0.5), inset 0 1px 0 rgba(255,255,255,0.22)',
        transform:
          `translate(-50%, -50%) translate3d(${shake}px, ${cameraY}px, 0) ` +
          `scale(${cameraPush * interpolate(cardEntry, [0, 1], [0.86, 1])})`,
        opacity: cardEntry,
        display: 'grid',
        gridTemplateColumns: mascotFirst ? '320px 1fr' : '1fr 320px',
        alignItems: 'center',
        overflow: 'hidden',
        zIndex: 5,
      }}
    >
      <div
        style={{
          position: 'absolute',
          inset: 0,
          pointerEvents: 'none',
          background:
            'linear-gradient(120deg, rgba(250,204,21,0.1), transparent 42%, rgba(34,197,94,0.08))',
        }}
      />
      <div
        style={{
          position: 'relative',
          zIndex: 1,
          gridColumn: mascotFirst ? '2' : '1',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'flex-start',
          justifyContent: 'center',
          gap: 20,
          minWidth: 0,
          padding: '22px 10px 22px 20px',
          transform: `translateY(${interpolate(contentEntry, [0, 1], [26, 0])}px)`,
          opacity: contentEntry,
        }}
      >
        <div
          style={{
            width: 228,
            height: 228,
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
            borderRadius: 34,
            border: '2px solid rgba(250,204,21,0.75)',
            background:
              'linear-gradient(145deg, rgba(250,204,21,0.18), rgba(34,197,94,0.1))',
            boxShadow: '0 14px 32px rgba(2,6,23,0.3)',
            transform:
              `translateY(${Math.sin(frame / 10) * 7}px) ` +
              `scale(${interpolate(iconEntry, [0, 1], [0.55, 1])})`,
          }}
        >
          <Icon
            size={iconSize}
            strokeWidth={1.8}
            color="#F8FAFC"
          />
        </div>
        {highlightStat ? (
          <div
            style={{
              alignSelf: 'flex-start',
              padding: '9px 18px',
              borderRadius: 15,
              border: '3px solid #0F172A',
              backgroundColor: '#22C55E',
              color: '#0F172A',
              fontFamily: "'Plus Jakarta Sans', sans-serif",
              fontSize: cardLayout === 'stat_focus' ? 34 : 26,
              fontWeight: 800,
              letterSpacing: 0.5,
              transform: `rotate(-2deg) scale(${0.82 + stampEntry * 0.18})`,
              boxShadow: '0 7px 0 rgba(2,6,23,0.4)',
            }}
          >
            <AnimatedCounter value={highlightStat} delay={counterDelay} />
          </div>
        ) : null}
        <h1
          style={{
            maxWidth: 535,
            margin: 0,
            color: '#FFFFFF',
            fontFamily: "'Plus Jakarta Sans', sans-serif",
            fontSize: headline.length > 28 ? 43 : 52,
            fontWeight: 800,
            lineHeight: 1.04,
            letterSpacing: -1.2,
            textShadow: '0 4px 0 rgba(2,6,23,0.55)',
          }}
        >
          {headline}
        </h1>
        <p
          style={{
            maxWidth: 520,
            margin: 0,
            color: '#CBD5E1',
            fontFamily: `${interFontFamily}, sans-serif`,
            fontSize: 27,
            fontWeight: 600,
            lineHeight: 1.25,
          }}
        >
          {subtext}
        </p>
        {isCta ? (
          <div
            style={{
              padding: '11px 18px',
              borderRadius: 14,
              border: '2px solid #0F172A',
              backgroundColor: '#FACC15',
              color: '#0F172A',
              fontFamily: "'Plus Jakarta Sans', sans-serif",
              fontSize: 20,
              fontWeight: 800,
            }}
          >
            TULIS IDE TOPIK BERIKUTNYA
          </div>
        ) : null}
      </div>
      <div
        style={{
          position: 'relative',
          zIndex: 1,
          gridColumn: mascotFirst ? '1' : '2',
          alignSelf: 'end',
          justifySelf: 'center',
          width: mascotWidth,
          height: 500,
          transform:
            `translateY(${Math.sin(frame / 12) * 7}px) ` +
            `scale(${interpolate(cardEntry, [0, 1], [0.9, 1])})`,
        }}
      >
        <Img
          src={staticFile(mascotAsset)}
          style={{
            width: '100%',
            height: '100%',
            objectFit: 'contain',
            objectPosition: 'center bottom',
          }}
        />
      </div>
    </div>
  );
};
