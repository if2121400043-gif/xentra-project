import React from 'react';
import { loadFont as loadInter } from '@remotion/google-fonts/Inter';
import { loadFont as loadPlusJakartaSans } from '@remotion/google-fonts/PlusJakartaSans';
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import { getTheme, getToneColor, hexToRgba } from '../theme';
import {
  computeBeatPunchScale,
  computeDampedStampShake,
  getFallbackLayout,
  parseValidSplitItems,
  resolveIcon,
  resolveMotif,
  resolveSceneBeats,
} from './motifs/beatUtils';
import { StageContextBadge } from './motifs/SharedPrimitives';
import {
  BigNumberMotif,
  CtaCommentMotif,
  DotMapMotif,
  HeroStageFallbackMotif,
  ListRevealMotif,
  MythVsFactMotif,
  ProcessFlowMotif,
  SignalWaveMotif,
  StatGaugeFallbackMotif,
  VersusCardsMotif,
} from './motifs/StoryMotifs';
import type {
  MotifRenderContext,
  SceneBlueprintData,
  SceneCardData,
} from './motifs/types';

export type {
  SceneBlueprintData,
  SceneCardData,
} from './motifs/types';

const { fontFamily: interFontFamily } = loadInter('normal', {
  weights: ['400', '500', '600', '700', '800'],
  subsets: ['latin'],
});
const { fontFamily: headingFontFamily } = loadPlusJakartaSans('normal', {
  weights: ['600', '700', '800'],
  subsets: ['latin'],
});

interface SceneStageCardProps {
  scene?: SceneCardData | null;
  blueprint?: SceneBlueprintData;
}

const renderStageMotif = (
  motif: ReturnType<typeof resolveMotif>,
  fallbackLayout: ReturnType<typeof getFallbackLayout>,
  ctx: MotifRenderContext,
): React.ReactNode => {
  const splitItems = parseValidSplitItems(ctx.elements?.split_items);

  if (motif === 'big_number') {
    return <BigNumberMotif ctx={ctx} />;
  }
  if (motif === 'versus_cards') {
    return splitItems ? (
      <VersusCardsMotif ctx={ctx} items={splitItems} />
    ) : (
      <HeroStageFallbackMotif ctx={ctx} />
    );
  }
  if (motif === 'myth_vs_fact') {
    return <MythVsFactMotif ctx={ctx} />;
  }
  if (motif === 'process_flow') {
    return <ProcessFlowMotif ctx={ctx} />;
  }
  if (motif === 'signal_wave') {
    return <SignalWaveMotif ctx={ctx} />;
  }
  if (motif === 'dot_map') {
    return <DotMapMotif ctx={ctx} />;
  }
  if (motif === 'list_reveal') {
    return <ListRevealMotif ctx={ctx} />;
  }
  if (motif === 'cta_comment') {
    return <CtaCommentMotif ctx={ctx} />;
  }

  if (fallbackLayout === 'stat_gauge') {
    return <StatGaugeFallbackMotif ctx={ctx} />;
  }
  if (fallbackLayout === 'split_compare') {
    return splitItems ? (
      <VersusCardsMotif ctx={ctx} items={splitItems} />
    ) : (
      <HeroStageFallbackMotif ctx={ctx} />
    );
  }
  if (fallbackLayout === 'kinetic_callout') {
    return <HeroStageFallbackMotif ctx={ctx} centered />;
  }
  return <HeroStageFallbackMotif ctx={ctx} />;
};

export const SceneStageCard: React.FC<SceneStageCardProps> = ({
  scene,
  blueprint,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { palette, positiveColor } = getTheme();

  const elements = blueprint?.elements;
  const sceneId = scene?.scene_id ?? blueprint?.scene_id ?? 1;
  const sceneRole = scene?.scene_role ?? 'content';
  const sceneStart = scene?.start_frame ?? 0;
  const durationFrames = Math.max(1, scene?.duration_frames ?? 1);
  const isHookScene = sceneRole === 'hook' || sceneStart === 0;

  const toneColor = getToneColor(elements?.tone, palette);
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
  const contextBadgeText = String(
    blueprint?.context_badge_text ?? elements?.context_badge_text ?? '',
  );

  const requestedMotif = resolveMotif(elements?.visual_motif);
  const requestedLayout = elements?.card_layout ?? blueprint?.layout_template;
  const fallbackLayout = getFallbackLayout(requestedLayout, sceneId);
  const Icon = resolveIcon(elements?.lucide_icon);

  const propsDelay = blueprint?.animation_preset?.stagger_delays?.props ?? 4;
  const defaultStampDelay =
    blueprint?.animation_preset?.camera_shake_frame ??
    blueprint?.animation_preset?.stagger_delays?.stamp ??
    propsDelay + 8;

  const beats = resolveSceneBeats(
    scene?.word_timings,
    elements?.beats,
    scene?.highlight_keyword ?? elements?.highlight_keyword,
    defaultStampDelay,
    durationFrames,
  );

  const rawIconEntry = spring({
    frame: Math.max(0, frame - (isHookScene ? 0 : propsDelay)),
    fps,
    config: { damping: 13, stiffness: 175, mass: 0.72 },
  });
  const iconEntry = isHookScene ? Math.max(0.85, rawIconEntry) : rawIconEntry;

  const rawTextEntry = spring({
    frame: Math.max(0, frame - (isHookScene ? 0 : Math.max(0, propsDelay - 2))),
    fps,
    config: { damping: 14, stiffness: 155, mass: 0.78 },
  });
  const textEntry = isHookScene ? 1 : rawTextEntry;

  const stampEntry = spring({
    frame: Math.max(0, frame - beats.stampFrame),
    fps,
    config: { damping: 10, stiffness: 195, mass: 0.66 },
  });

  const whipX = isHookScene
    ? 0
    : interpolate(frame, [0, 5], [sceneId % 2 === 0 ? 46 : -46, 0], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      });
  const whipScale = isHookScene
    ? 1
    : interpolate(frame, [0, 5], [1.045, 1], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      });

  const cameraMotion =
    blueprint?.animation_preset?.camera_motion ?? 'slow_zoom_in';
  const cameraPush = interpolate(
    frame,
    [0, durationFrames],
    [1, cameraMotion === 'punch_zoom' ? 1.05 : 1.028],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const cameraTiltY =
    cameraMotion === 'gentle_pan_left'
      ? -1.4
      : cameraMotion === 'gentle_pan_right'
        ? 1.4
        : Math.cos(frame / 64) * 0.7;
  const cameraTiltX = Math.sin(frame / 52) * 1.1;

  const punchScale = computeBeatPunchScale(frame, beats.punchFrames);
  const shake = computeDampedStampShake(frame, beats.stampFrame);

  const ctx: MotifRenderContext = {
    frame,
    fps,
    durationFrames,
    palette,
    positiveColor,
    toneColor,
    headline,
    subtext,
    highlightStat,
    stamp,
    beats,
    headingFontFamily,
    bodyFontFamily: interFontFamily,
    elements,
    icon: Icon,
    iconEntry,
    textEntry,
    stampEntry,
  };

  return (
    <AbsoluteFill style={{ overflow: 'hidden', zIndex: 5 }}>
      <div
        aria-hidden="true"
        style={{
          position: 'absolute',
          inset: -80,
          background:
            `radial-gradient(ellipse at 50% 34%, ${hexToRgba(toneColor, 0.24)} 0%, transparent 56%), ` +
            `linear-gradient(180deg, ${hexToRgba(toneColor, 0.08)} 0%, ${hexToRgba(palette.background, 0.45)} 100%)`,
          pointerEvents: 'none',
        }}
      />

      <div
        aria-hidden="true"
        style={{
          position: 'absolute',
          left: -140,
          right: -140,
          bottom: -12,
          height: 364,
          borderTop: `3px solid ${hexToRgba(toneColor, 0.3)}`,
          background: `linear-gradient(180deg, ${hexToRgba(
            palette.surface,
            0.42,
          )} 0%, ${hexToRgba(palette.background, 0.14)} 100%)`,
          transform: 'perspective(960px) rotateX(18deg)',
          transformOrigin: 'bottom center',
          pointerEvents: 'none',
        }}
      />

      <div
        style={{
          position: 'absolute',
          top: 365,
          bottom: 472,
          left: 80,
          right: 140,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          gap: 18,
          perspective: 1200,
          color: palette.text_primary,
          fontFamily: `${interFontFamily}, sans-serif`,
          transform:
            `translate3d(${whipX + shake.x}px, ${shake.y}px, 0) ` +
            `rotateX(${cameraTiltX}deg) rotateY(${cameraTiltY}deg) ` +
            `scale(${cameraPush * whipScale * punchScale})`,
        }}
      >
        <StageContextBadge
          text={contextBadgeText}
          accentColor={toneColor}
          palette={palette}
          headingFontFamily={headingFontFamily}
        />

        <div
          style={{
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            transform: isHookScene
              ? 'none'
              : `translateY(${(1 - textEntry) * 14}px)`,
          }}
        >
          {renderStageMotif(requestedMotif, fallbackLayout, ctx)}
        </div>
      </div>
    </AbsoluteFill>
  );
};
