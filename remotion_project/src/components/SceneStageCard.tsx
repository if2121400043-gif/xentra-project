import React from 'react';
import {
  Activity,
  AlertTriangle,
  BatteryCharging,
  BookOpen,
  Brain,
  CheckCircle,
  Clock3,
  Cloud,
  Compass,
  Cpu,
  Dna,
  Eye,
  Flame,
  Gauge,
  Globe,
  Heart,
  Layers,
  Lightbulb,
  Lock,
  Moon,
  Radio,
  Scale,
  Search,
  Shield,
  Smartphone,
  Sparkles,
  Sun,
  Target,
  TrendingUp,
  Triangle,
  Unlock,
  Users,
  Wifi,
  Zap,
  type LucideIcon,
} from 'lucide-react';
import { loadFont as loadInter } from '@remotion/google-fonts/Inter';
import { loadFont as loadPlusJakartaSans } from '@remotion/google-fonts/PlusJakartaSans';
import {
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

const { fontFamily: interFontFamily } = loadInter('normal', {
  weights: ['400', '500', '600', '700', '800'],
  subsets: ['latin'],
});
const { fontFamily: headingFontFamily } = loadPlusJakartaSans('normal', {
  weights: ['600', '700', '800'],
  subsets: ['latin'],
});

type SceneCardLayout =
  | 'hero_center'
  | 'stat_gauge'
  | 'split_compare'
  | 'kinetic_callout';

interface SceneCardData {
  scene_id?: number;
  scene_role?: string;
  duration_frames?: number;
  on_screen_headline?: string;
  on_screen_subtext?: string;
  // Required for dynamic storyboard fields passed through to this component.
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [key: string]: any;
}

interface SceneBlueprintData {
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
    card_layout?: string;
    important_stamp?: string;
    callout_value?: string;
    headline?: string;
    subtext?: string;
    split_labels?: string[];
  };
}

interface SceneStageCardProps {
  scene?: SceneCardData | null;
  blueprint?: SceneBlueprintData;
}

const ICONS: Record<string, LucideIcon> = {
  Activity,
  AlertTriangle,
  BatteryCharging,
  BookOpen,
  Brain,
  CheckCircle,
  CheckCircle2: CheckCircle,
  Clock: Clock3,
  Clock3,
  Cloud,
  Compass,
  Cpu,
  Dna,
  Eye,
  Flame,
  Gauge,
  Globe,
  Heart,
  Layers,
  Lightbulb,
  Lock,
  Moon,
  Radio,
  Scale,
  Search,
  Shield,
  Smartphone,
  Sparkles,
  Sun,
  Target,
  TrendingUp,
  Triangle,
  Unlock,
  Users,
  Wifi,
  Zap,
};

const LAYOUTS: SceneCardLayout[] = [
  'hero_center',
  'stat_gauge',
  'split_compare',
  'kinetic_callout',
];

const getLayout = (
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

  return (
    <span>
      {prefix}
      {Math.round(target * progress)}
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
  const headline = String(
    elements?.headline ?? scene?.on_screen_headline ?? '',
  );
  const subtext = String(elements?.subtext ?? scene?.on_screen_subtext ?? '');
  const highlightStat = String(
    elements?.highlight_stat ??
      elements?.callout_value ??
      elements?.important_stamp ??
      '',
  );
  const stamp = String(
    elements?.important_stamp ?? elements?.callout_value ?? highlightStat,
  );
  const requestedLayout =
    elements?.card_layout ?? blueprint?.layout_template;
  const layout = getLayout(requestedLayout, sceneId);
  const Icon =
    (elements?.lucide_icon && ICONS[elements.lucide_icon]) ||
    [Eye, Brain, Zap, Lightbulb][(sceneId - 1) % 4];
  const propsDelay =
    blueprint?.animation_preset?.stagger_delays?.props ?? 4;
  const stampDelay =
    blueprint?.animation_preset?.stagger_delays?.stamp ?? propsDelay + 6;
  const entry = spring({
    frame,
    fps,
    config: { damping: 15, stiffness: 130, mass: 0.82 },
  });
  const iconEntry = spring({
    frame: Math.max(0, frame - propsDelay),
    fps,
    config: { damping: 13, stiffness: 165, mass: 0.74 },
  });
  const textEntry = spring({
    frame: Math.max(0, frame - propsDelay - 4),
    fps,
    config: { damping: 15, stiffness: 125, mass: 0.84 },
  });
  const stampEntry = spring({
    frame: Math.max(0, frame - stampDelay),
    fps,
    config: { damping: 10, stiffness: 190, mass: 0.68 },
  });
  const cameraMotion =
    blueprint?.animation_preset?.camera_motion ?? 'slow_zoom_in';
  const cameraPush = interpolate(
    frame,
    [0, durationFrames],
    [1, cameraMotion === 'punch_zoom' ? 1.065 : 1.035],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const cameraTiltX = Math.sin(frame / 48) * 1.4;
  const cameraTiltY =
    cameraMotion === 'gentle_pan_left'
      ? -1.5
      : cameraMotion === 'gentle_pan_right'
        ? 1.5
        : Math.cos(frame / 60) * 0.8;
  const exitOpacity = interpolate(
    frame,
    [Math.max(0, durationFrames - 8), durationFrames],
    [1, 0],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const exitScale = interpolate(
    frame,
    [Math.max(0, durationFrames - 8), durationFrames],
    [1, 0.96],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const counterDelay = stampDelay;
  const numericStat = Number(
    highlightStat.match(/\d+(?:[.,]\d+)?/)?.[0]?.replace(',', '.') ?? '',
  );
  const gaugeTarget = Number.isFinite(numericStat)
    ? Math.min(1, Math.max(0.12, numericStat / 100))
    : 0.72;
  const gaugeProgress = interpolate(
    frame,
    [propsDelay, propsDelay + 36],
    [0, gaugeTarget],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const splitLabels = Array.isArray(elements?.split_labels)
    ? elements.split_labels
    : [];
  const splitParts = `${headline} ${subtext}`
    .split(/\s+(?:vs\.?|versus|dibanding|berbanding)\s+|\s*[|/]\s*/i)
    .map((part) => part.trim())
    .filter(Boolean);
  const leftLabel = splitLabels[0] ?? splitParts[0] ?? 'FAKTA';
  const rightLabel = splitLabels[1] ?? splitParts[1] ?? 'DAMPAK';
  const dividerHeight = interpolate(
    iconEntry,
    [0, 1],
    [0, 430],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );

  const stageStyle: React.CSSProperties = {
    position: 'absolute',
    left: '50%',
    top: '57%',
    width: 920,
    maxWidth: 'calc(100vw - 120px)',
    minHeight: 700,
    boxSizing: 'border-box',
    padding: 34,
    perspective: 1200,
    transform:
      `translate(-50%, -50%) rotateX(${cameraTiltX}deg) ` +
      `rotateY(${cameraTiltY}deg) scale(${cameraPush * exitScale * (0.9 + entry * 0.1)})`,
    opacity: entry * exitOpacity,
    zIndex: 5,
    color: '#FFFFFF',
    fontFamily: `${interFontFamily}, sans-serif`,
  };

  const roleBadge = (
    <div
      style={{
        alignSelf: 'flex-start',
        padding: '9px 16px',
        border: '2px solid #0F172A',
        borderRadius: 999,
        backgroundColor: '#FACC15',
        color: '#0F172A',
        fontFamily: `${headingFontFamily}, sans-serif`,
        fontSize: 17,
        fontWeight: 800,
        letterSpacing: 1.1,
        textTransform: 'uppercase',
      }}
    >
      {sceneRole.replace(/[_-]+/g, ' ')}
    </div>
  );

  const metricStamp = highlightStat ? (
    <div
      style={{
        display: 'inline-flex',
        alignSelf: 'flex-start',
        padding: '10px 19px',
        border: '3px solid #0F172A',
        borderRadius: 16,
        backgroundColor: '#FACC15',
        color: '#0F172A',
        boxShadow: '0 8px 0 rgba(2, 6, 23, 0.55)',
        fontFamily: `${headingFontFamily}, sans-serif`,
        fontSize: layout === 'stat_gauge' ? 46 : 28,
        fontWeight: 800,
        transform: `rotate(-2deg) scale(${0.82 + stampEntry * 0.18})`,
      }}
    >
      <AnimatedCounter value={highlightStat} delay={counterDelay} />
    </div>
  ) : null;

  const title = (
    <h1
      style={{
        maxWidth: 570,
        margin: 0,
        color: '#FFFFFF',
        fontFamily: `${headingFontFamily}, sans-serif`,
        fontSize: headline.length > 30 ? 43 : 54,
        fontWeight: 800,
        lineHeight: 1.04,
        letterSpacing: -1.4,
        textShadow: '0 5px 0 rgba(2, 6, 23, 0.6)',
      }}
    >
      {headline}
    </h1>
  );

  const description = (
    <p
      style={{
        maxWidth: 560,
        margin: 0,
        color: '#CBD5E1',
        fontSize: 25,
        fontWeight: 600,
        lineHeight: 1.3,
      }}
    >
      {subtext}
    </p>
  );

  const iconStage = (size: number) => (
    <div
      style={{
        position: 'relative',
        width: size,
        height: size,
        flexShrink: 0,
        display: 'grid',
        placeItems: 'center',
        borderRadius: '50%',
        background:
          'radial-gradient(circle, rgba(250,204,21,0.22), rgba(56,189,248,0.12) 58%, transparent 72%)',
        transform: `translateY(${Math.sin(frame / 11) * 5}px) scale(${0.7 + iconEntry * 0.3})`,
      }}
    >
      <div
        style={{
          position: 'absolute',
          inset: 12,
          border: '2px solid rgba(250,204,21,0.62)',
          borderRadius: '50%',
          transform: `rotate(${frame * 0.35}deg) scaleX(0.86)`,
        }}
      />
      <div
        style={{
          position: 'absolute',
          inset: 35,
          border: '1px dashed rgba(255,255,255,0.5)',
          borderRadius: '50%',
          transform: `rotate(${-frame * 0.55}deg) scaleY(0.84)`,
        }}
      />
      <div
        style={{
          width: size * 0.58,
          height: size * 0.58,
          display: 'grid',
          placeItems: 'center',
          border: '2px solid rgba(255,255,255,0.55)',
          borderRadius: 34,
          background:
            'linear-gradient(145deg, rgba(30,41,59,0.96), rgba(15,23,42,0.82))',
          boxShadow: '0 22px 40px rgba(2,6,23,0.42)',
        }}
      >
        <Icon size={size * 0.32} strokeWidth={1.7} color="#F8FAFC" />
      </div>
    </div>
  );

  let content: React.ReactNode;

  if (layout === 'stat_gauge') {
    content = (
      <div
        style={{
          minHeight: 620,
          display: 'grid',
          gridTemplateColumns: '1fr 300px',
          alignItems: 'center',
          gap: 30,
        }}
      >
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'flex-start',
            gap: 22,
            transform: `translateY(${(1 - textEntry) * 24}px)`,
            opacity: textEntry,
          }}
        >
          {roleBadge}
          {metricStamp}
          {title}
          {description}
        </div>
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
            gap: 26,
            minHeight: 460,
            padding: 28,
            border: '2px solid rgba(255,255,255,0.3)',
            borderRadius: 34,
            background:
              'linear-gradient(145deg, rgba(15,23,42,0.82), rgba(30,41,59,0.62))',
            boxShadow: '0 28px 54px rgba(2,6,23,0.36)',
            transform: `translateY(${Math.sin(frame / 15) * 4}px)`,
          }}
        >
          {iconStage(170)}
          {[0.44, 0.66, 0.52, gaugeProgress].map((value, index) => (
            <div
              key={index}
              style={{
                height: 18,
                overflow: 'hidden',
                border: '1px solid rgba(255,255,255,0.34)',
                borderRadius: 999,
                backgroundColor: 'rgba(2,6,23,0.6)',
                transform: `translateX(${index % 2 === 0 ? 1 : -1}px)`,
              }}
            >
              <div
                style={{
                  width: `${Math.min(1, value) * 100}%`,
                  height: '100%',
                  borderRadius: 999,
                  background:
                    index === 3
                      ? 'linear-gradient(90deg, #FACC15, #22C55E)'
                      : 'linear-gradient(90deg, #38BDF8, #818CF8)',
                }}
              />
            </div>
          ))}
        </div>
      </div>
    );
  } else if (layout === 'split_compare') {
    content = (
      <div
        style={{
          minHeight: 620,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'center',
          gap: 28,
          transform: `translateY(${(1 - textEntry) * 20}px)`,
          opacity: textEntry,
        }}
      >
        {roleBadge}
        {title}
        <div
          style={{
            position: 'relative',
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gap: 28,
            alignItems: 'stretch',
          }}
        >
          <div
            style={{
              minHeight: 330,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              gap: 20,
              padding: 30,
              border: '2px solid rgba(56,189,248,0.8)',
              borderRadius: 30,
              background:
                'linear-gradient(145deg, rgba(14,116,144,0.4), rgba(15,23,42,0.72))',
              boxShadow: '0 22px 38px rgba(2,6,23,0.32)',
              transform: `translateX(${(1 - iconEntry) * -34}px)`,
            }}
          >
            <span style={{ color: '#7DD3FC', fontSize: 18, fontWeight: 800 }}>
              {leftLabel}
            </span>
            {iconStage(150)}
            <p style={{ margin: 0, fontSize: 22, lineHeight: 1.25 }}>
              {splitParts[0] ?? subtext}
            </p>
          </div>
          <div
            style={{
              minHeight: 330,
              display: 'flex',
              flexDirection: 'column',
              justifyContent: 'center',
              alignItems: 'flex-end',
              gap: 20,
              padding: 30,
              border: '2px solid rgba(250,204,21,0.78)',
              borderRadius: 30,
              background:
                'linear-gradient(145deg, rgba(161,98,7,0.3), rgba(15,23,42,0.72))',
              boxShadow: '0 22px 38px rgba(2,6,23,0.32)',
              textAlign: 'right',
              transform: `translateX(${(1 - iconEntry) * 34}px)`,
            }}
          >
            <span style={{ color: '#FDE68A', fontSize: 18, fontWeight: 800 }}>
              {rightLabel}
            </span>
            {iconStage(150)}
            <p style={{ margin: 0, fontSize: 22, lineHeight: 1.25 }}>
              {splitParts[1] ?? headline}
            </p>
          </div>
          <div
            style={{
              position: 'absolute',
              top: '50%',
              left: '50%',
              width: 4,
              height: dividerHeight,
              borderRadius: 4,
              backgroundColor: '#FACC15',
              boxShadow: '0 0 0 5px rgba(250,204,21,0.16)',
              transform: 'translate(-50%, -50%)',
            }}
          />
        </div>
        {description}
        {metricStamp}
      </div>
    );
  } else if (layout === 'kinetic_callout') {
    content = (
      <div
        style={{
          minHeight: 620,
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 18,
          textAlign: 'center',
          transform: `translateY(${(1 - textEntry) * 16}px)`,
          opacity: textEntry,
        }}
      >
        {roleBadge}
        {iconStage(260)}
        {stamp ? (
          <div
            style={{
              padding: '12px 24px',
              border: '4px solid #0F172A',
              borderRadius: 18,
              backgroundColor: '#FACC15',
              color: '#0F172A',
              boxShadow: '0 10px 0 rgba(2,6,23,0.55)',
              fontFamily: `${headingFontFamily}, sans-serif`,
              fontSize: 34,
              fontWeight: 800,
              transform: `rotate(-4deg) scale(${0.72 + stampEntry * 0.28})`,
            }}
          >
            <AnimatedCounter value={stamp} delay={counterDelay} />
          </div>
        ) : null}
        <h1
          style={{
            maxWidth: 820,
            margin: 0,
            color: '#FFFFFF',
            fontFamily: `${headingFontFamily}, sans-serif`,
            fontSize: headline.length > 24 ? 55 : 68,
            fontWeight: 800,
            lineHeight: 1,
            letterSpacing: -1.8,
            textShadow: '0 7px 0 rgba(2,6,23,0.62)',
            transform: `translateY(${Math.sin(frame / 8) * 3}px)`,
          }}
        >
          {headline}
        </h1>
        {description}
      </div>
    );
  } else {
    content = (
      <div
        style={{
          minHeight: 620,
          display: 'grid',
          gridTemplateColumns: '300px 1fr',
          alignItems: 'center',
          gap: 38,
        }}
      >
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 18,
            transform: `translateX(${(1 - iconEntry) * -24}px)`,
            opacity: iconEntry,
          }}
        >
          {iconStage(280)}
          {metricStamp}
        </div>
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'flex-start',
            gap: 20,
            transform: `translateX(${(1 - textEntry) * 28}px)`,
            opacity: textEntry,
          }}
        >
          {roleBadge}
          {stamp && !highlightStat ? (
            <div
              style={{
                padding: '9px 17px',
                border: '3px solid #0F172A',
                borderRadius: 14,
                backgroundColor: '#22C55E',
                color: '#0F172A',
                boxShadow: '0 7px 0 rgba(2,6,23,0.45)',
                fontSize: 24,
                fontWeight: 800,
                transform: `rotate(-2deg) scale(${0.82 + stampEntry * 0.18})`,
              }}
            >
              {stamp}
            </div>
          ) : null}
          {title}
          {description}
        </div>
      </div>
    );
  }

  return (
    <div style={stageStyle}>
      <div
        style={{
          position: 'absolute',
          inset: 0,
          zIndex: -1,
          pointerEvents: 'none',
          borderRadius: 44,
          background:
            'radial-gradient(ellipse at 18% 84%, rgba(56,189,248,0.18), transparent 45%), radial-gradient(ellipse at 90% 15%, rgba(250,204,21,0.15), transparent 42%)',
          transform: `translateZ(${Math.sin(frame / 28) * 8}px)`,
        }}
      />
      {content}
    </div>
  );
};
