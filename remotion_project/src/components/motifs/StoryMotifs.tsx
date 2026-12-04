import React from 'react';
import {
  ArrowDown,
  ArrowRight,
  Ban,
  CheckCircle,
  MessageSquare,
  XCircle,
} from 'lucide-react';
import { interpolate, spring } from 'remotion';
import { getContrastTextColor, hexToRgba } from '../../theme';
import { parseValidSplitItems } from './beatUtils';
import {
  AnimatedCounter,
  IconOrb,
  SlantedStampPill,
  StageHeadline,
  StageSubtext,
} from './SharedPrimitives';
import type { MotifRenderContext, SplitItem } from './types';

const cardShellStyle = (
  ctx: MotifRenderContext,
  borderColor: string,
  highlight = false,
): React.CSSProperties => ({
  borderRadius: 30,
  border: `4px solid ${borderColor}`,
  background: `linear-gradient(155deg, ${hexToRgba(
    ctx.palette.surface,
    0.96,
  )}, ${hexToRgba(ctx.palette.background, 0.95)})`,
  boxShadow: highlight
    ? `0 14px 0 ${hexToRgba(ctx.palette.ink_dark, 0.82)}, 0 0 0 6px ${hexToRgba(
        borderColor,
        0.24,
      )}`
    : `0 14px 0 ${hexToRgba(ctx.palette.ink_dark, 0.82)}`,
});

const dedupeDistinctRows = (candidates: string[], limit = 3): string[] => {
  const seen = new Set<string>();
  const rows: string[] = [];
  for (const raw of candidates) {
    const clean = raw.trim();
    const key = clean.toLowerCase();
    if (clean && !seen.has(key)) {
      seen.add(key);
      rows.push(clean);
      if (rows.length >= limit) {
        break;
      }
    }
  }
  return rows;
};

const getBeatProgress = (
  ctx: MotifRenderContext,
  triggerFrame: number | null,
): number => {
  if (triggerFrame === null) {
    return 0;
  }
  return spring({
    frame: Math.max(0, ctx.frame - triggerFrame),
    fps: ctx.fps,
    config: { damping: 12, stiffness: 170, mass: 0.72 },
  });
};

export const BigNumberMotif: React.FC<{ ctx: MotifRenderContext }> = ({
  ctx,
}) => {
  const statText =
    ctx.highlightStat || ctx.stamp || ctx.elements?.callout_value || '';
  const highlightBoost = getBeatProgress(ctx, ctx.beats.highlightFrame);
  const metricLen = statText.trim().length;
  const metricSize = metricLen > 14 ? 76 : metricLen > 8 ? 98 : 132;

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-evenly',
        gap: 24,
      }}
    >
      <div
        style={{
          ...cardShellStyle(ctx, ctx.toneColor, highlightBoost > 0.2),
          padding: '38px 34px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 18,
          transform: `perspective(1000px) rotateX(${Math.sin(ctx.frame / 36) * 2.5}deg) scale(${
            1 + highlightBoost * 0.03
          })`,
        }}
      >
        <IconOrb
          size={190}
          icon={ctx.icon}
          accentColor={ctx.toneColor}
          palette={ctx.palette}
          iconEntry={ctx.iconEntry}
          highlightBoost={highlightBoost}
        />
        {statText ? (
          <div
            style={{
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: metricSize,
              fontWeight: 900,
              lineHeight: 0.98,
              color: ctx.toneColor,
              letterSpacing: -2.2,
              textAlign: 'center',
              textShadow: `0 7px 0 ${hexToRgba(ctx.palette.ink_dark, 0.8)}`,
            }}
          >
            <AnimatedCounter
              value={statText}
              startFrame={ctx.beats.counterFrame}
            />
          </div>
        ) : null}
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <StageHeadline
          text={ctx.headline}
          palette={ctx.palette}
          headingFontFamily={ctx.headingFontFamily}
          centered
        />
        <StageSubtext
          text={ctx.subtext}
          palette={ctx.palette}
          bodyFontFamily={ctx.bodyFontFamily}
          centered
        />
      </div>
    </div>
  );
};

export const VersusCardsMotif: React.FC<{
  ctx: MotifRenderContext;
  items: [SplitItem, SplitItem];
}> = ({ ctx, items }) => {
  const swapBoost = getBeatProgress(ctx, ctx.beats.swapFrame);
  const [leftItem, rightItem] = items;
  const leftBorder =
    swapBoost > 0.5 ? ctx.palette.text_muted : ctx.palette.primary_accent;
  const rightBorder = swapBoost > 0.5 ? ctx.toneColor : ctx.palette.secondary_accent;

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        gap: 22,
      }}
    >
      <StageHeadline
        text={ctx.headline}
        palette={ctx.palette}
        headingFontFamily={ctx.headingFontFamily}
      />

      <div
        style={{
          position: 'relative',
          flex: 1,
          minHeight: 420,
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: 26,
          alignItems: 'stretch',
        }}
      >
        <div
          style={{
            ...cardShellStyle(ctx, leftBorder, swapBoost < 0.4),
            padding: '28px 24px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
            gap: 18,
            transform: `perspective(950px) rotateY(4deg) translateX(${
              (1 - ctx.iconEntry) * -28
            }px)`,
          }}
        >
          <span
            style={{
              alignSelf: 'flex-start',
              padding: '7px 14px',
              borderRadius: 12,
              backgroundColor: leftBorder,
              color: getContrastTextColor(
                leftBorder,
                ctx.palette.ink_dark,
                ctx.palette.text_primary,
              ),
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: 0.6,
            }}
          >
            {leftItem.label}
          </span>
          <p
            style={{
              margin: 0,
              color: ctx.palette.text_primary,
              fontFamily: `${ctx.bodyFontFamily}, sans-serif`,
              fontSize: 38,
              fontWeight: 700,
              lineHeight: 1.24,
            }}
          >
            {leftItem.text}
          </p>
        </div>

        <div
          style={{
            ...cardShellStyle(ctx, rightBorder, swapBoost >= 0.4),
            padding: '28px 24px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'center',
            gap: 18,
            transform: `perspective(950px) rotateY(-4deg) translateX(${
              (1 - ctx.iconEntry) * 28
            }px) scale(${1 + swapBoost * 0.03})`,
          }}
        >
          <span
            style={{
              alignSelf: 'flex-start',
              padding: '7px 14px',
              borderRadius: 12,
              backgroundColor: rightBorder,
              color: getContrastTextColor(
                rightBorder,
                ctx.palette.ink_dark,
                ctx.palette.text_primary,
              ),
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: 0.6,
            }}
          >
            {rightItem.label}
          </span>
          <p
            style={{
              margin: 0,
              color: ctx.palette.text_primary,
              fontFamily: `${ctx.bodyFontFamily}, sans-serif`,
              fontSize: 38,
              fontWeight: 700,
              lineHeight: 1.24,
            }}
          >
            {rightItem.text}
          </p>
        </div>

        <div
          style={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            width: 58,
            height: 58,
            borderRadius: '50%',
            border: `4px solid ${ctx.palette.ink_dark}`,
            backgroundColor: ctx.palette.secondary_accent,
            color: getContrastTextColor(
              ctx.palette.secondary_accent,
              ctx.palette.ink_dark,
              ctx.palette.text_primary,
            ),
            display: 'grid',
            placeItems: 'center',
            fontFamily: `${ctx.headingFontFamily}, sans-serif`,
            fontSize: 24,
            fontWeight: 900,
            boxShadow: `0 6px 0 ${hexToRgba(ctx.palette.ink_dark, 0.82)}`,
            transform: `translate(-50%, -50%) scale(${0.8 + ctx.iconEntry * 0.2})`,
          }}
        >
          VS
        </div>
      </div>

      <StageSubtext
        text={ctx.subtext}
        palette={ctx.palette}
        bodyFontFamily={ctx.bodyFontFamily}
      />
    </div>
  );
};

export const MythVsFactMotif: React.FC<{ ctx: MotifRenderContext }> = ({
  ctx,
}) => {
  const splitItems = parseValidSplitItems(ctx.elements?.split_items);
  const swapProgress = getBeatProgress(
    ctx,
    ctx.beats.swapFrame ?? ctx.beats.stampFrame,
  );
  const strikeWidth = interpolate(swapProgress, [0, 1], [0, 100], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  const mythLabel = splitItems?.[0]?.label ?? 'ANGGAPAN UMUM';
  const mythText = splitItems?.[0]?.text ?? ctx.headline;
  const factLabel = splitItems?.[1]?.label ?? 'FAKTA TERVERIFIKASI';
  const factText = splitItems?.[1]?.text ?? ctx.subtext;

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        gap: 24,
      }}
    >
      <div
        style={{
          ...cardShellStyle(ctx, ctx.palette.stamp_red, false),
          position: 'relative',
          padding: '28px 30px',
          display: 'flex',
          flexDirection: 'column',
          gap: 14,
          opacity: interpolate(swapProgress, [0, 1], [1, 0.72], {
            extrapolateLeft: 'clamp',
            extrapolateRight: 'clamp',
          }),
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 12,
          }}
        >
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 10,
              padding: '8px 16px',
              borderRadius: 12,
              backgroundColor: ctx.palette.stamp_red,
              color: getContrastTextColor(
                ctx.palette.stamp_red,
                ctx.palette.ink_dark,
                ctx.palette.text_primary,
              ),
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: 22,
              fontWeight: 800,
            }}
          >
            <XCircle size={24} />
            {mythLabel}
          </span>
          <Ban size={32} color={ctx.palette.stamp_red} />
        </div>
        <div style={{ position: 'relative' }}>
          <p
            style={{
              margin: 0,
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: mythText.length > 36 ? 46 : 56,
              fontWeight: 800,
              lineHeight: 1.15,
              color: ctx.palette.text_primary,
            }}
          >
            {mythText}
          </p>
          <div
            style={{
              position: 'absolute',
              left: 0,
              top: '52%',
              height: 8,
              width: `${strikeWidth}%`,
              borderRadius: 99,
              backgroundColor: ctx.palette.stamp_red,
            }}
          />
        </div>
      </div>

      <div
        style={{
          display: 'flex',
          justifyContent: 'center',
        }}
      >
        <div
          style={{
            width: 56,
            height: 56,
            borderRadius: '50%',
            border: `3px solid ${
              swapProgress > 0.3 ? ctx.positiveColor : ctx.palette.text_muted
            }`,
            backgroundColor: hexToRgba(ctx.palette.surface, 0.92),
            color:
              swapProgress > 0.3 ? ctx.positiveColor : ctx.palette.text_muted,
            display: 'grid',
            placeItems: 'center',
            transform: `scale(${0.92 + swapProgress * 0.12})`,
          }}
        >
          <ArrowDown size={28} strokeWidth={2.8} />
        </div>
      </div>

      <div
        style={{
          ...cardShellStyle(ctx, ctx.positiveColor, swapProgress > 0.3),
          padding: '32px 30px',
          display: 'flex',
          flexDirection: 'column',
          gap: 16,
          transform: `scale(${0.96 + swapProgress * 0.05})`,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 10,
              padding: '8px 16px',
              borderRadius: 12,
              backgroundColor: ctx.positiveColor,
              color: getContrastTextColor(
                ctx.positiveColor,
                ctx.palette.ink_dark,
                ctx.palette.text_primary,
              ),
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: 22,
              fontWeight: 800,
            }}
          >
            <CheckCircle size={24} />
            {factLabel}
          </span>
        </div>
        <p
          style={{
            margin: 0,
            fontFamily: `${ctx.headingFontFamily}, sans-serif`,
            fontSize: factText.length > 52 ? 42 : 52,
            fontWeight: 800,
            lineHeight: 1.16,
            color: ctx.palette.text_primary,
          }}
        >
          {factText}
        </p>
      </div>

      {ctx.stamp ? (
        <SlantedStampPill
          label={ctx.stamp}
          stampFrame={ctx.beats.stampFrame}
          accentColor={ctx.toneColor}
          palette={ctx.palette}
          headingFontFamily={ctx.headingFontFamily}
          counterFrame={ctx.beats.counterFrame}
        />
      ) : null}
    </div>
  );
};

export const ProcessFlowMotif: React.FC<{ ctx: MotifRenderContext }> = ({
  ctx,
}) => {
  const splitItems = parseValidSplitItems(ctx.elements?.split_items);
  const rawSteps = Array.isArray(ctx.elements?.steps)
    ? ctx.elements.steps
    : Array.isArray(ctx.elements?.list_items)
      ? ctx.elements.list_items
      : splitItems
        ? splitItems.map((item) => item.text ?? '')
        : [];
  const nodes = dedupeDistinctRows(
    [...rawSteps, ctx.headline, ctx.subtext],
    4,
  ).slice(0, Math.max(2, Math.min(4, rawSteps.length || 2)));

  const flowProgress = interpolate(
    ctx.frame,
    [0, Math.max(24, Math.round(ctx.durationFrames * 0.68))],
    [0, nodes.length],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        gap: 20,
      }}
    >
      <StageHeadline
        text={ctx.headline}
        palette={ctx.palette}
        headingFontFamily={ctx.headingFontFamily}
      />

      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          gap: 16,
        }}
      >
        {nodes.map((stepText, index) => {
          const isReached = flowProgress >= index + 0.35;
          const border = isReached ? ctx.toneColor : ctx.palette.surface;
          return (
            <React.Fragment key={`${index}-${stepText}`}>
              <div
                style={{
                  ...cardShellStyle(ctx, border, isReached),
                  padding: '22px 26px',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 20,
                  transform: `translateX(${isReached ? 0 : 14}px)`,
                }}
              >
                <div
                  style={{
                    width: 52,
                    height: 52,
                    borderRadius: 16,
                    backgroundColor: border,
                    color: getContrastTextColor(
                      border,
                      ctx.palette.ink_dark,
                      ctx.palette.text_primary,
                    ),
                    display: 'grid',
                    placeItems: 'center',
                    fontFamily: `${ctx.headingFontFamily}, sans-serif`,
                    fontSize: 26,
                    fontWeight: 900,
                    flexShrink: 0,
                  }}
                >
                  {index + 1}
                </div>
                <span
                  style={{
                    fontFamily: `${ctx.bodyFontFamily}, sans-serif`,
                    fontSize: 38,
                    fontWeight: 700,
                    lineHeight: 1.2,
                    color: ctx.palette.text_primary,
                  }}
                >
                  {stepText}
                </span>
              </div>
              {index < nodes.length - 1 ? (
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'center',
                    color:
                      flowProgress >= index + 1
                        ? ctx.toneColor
                        : ctx.palette.text_muted,
                    transform: 'rotate(90deg)',
                  }}
                >
                  <ArrowRight size={30} strokeWidth={3} />
                </div>
              ) : null}
            </React.Fragment>
          );
        })}
      </div>

      <StageSubtext
        text={ctx.subtext}
        palette={ctx.palette}
        bodyFontFamily={ctx.bodyFontFamily}
      />
    </div>
  );
};

export const SignalWaveMotif: React.FC<{ ctx: MotifRenderContext }> = ({
  ctx,
}) => {
  const highlightBoost = getBeatProgress(
    ctx,
    ctx.beats.highlightFrame ?? ctx.beats.stampFrame,
  );
  const bars = Array.from({ length: 14 }, (_, idx) => {
    const wave =
      0.38 +
      0.32 * Math.sin(ctx.frame / 10 + idx * 0.65) +
      highlightBoost * (idx >= 5 && idx <= 8 ? 0.28 : 0.1);
    return Math.max(0.18, Math.min(1, wave));
  });

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        gap: 24,
      }}
    >
      <div
        style={{
          ...cardShellStyle(ctx, ctx.toneColor, highlightBoost > 0.2),
          padding: '32px 28px',
          display: 'flex',
          flexDirection: 'column',
          gap: 22,
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <IconOrb
            size={128}
            icon={ctx.icon}
            accentColor={ctx.toneColor}
            palette={ctx.palette}
            iconEntry={ctx.iconEntry}
            highlightBoost={highlightBoost}
          />
          {ctx.highlightStat ? (
            <div
              style={{
                padding: '12px 22px',
                borderRadius: 16,
                border: `3px solid ${ctx.palette.ink_dark}`,
                backgroundColor: ctx.toneColor,
                color: getContrastTextColor(
                  ctx.toneColor,
                  ctx.palette.ink_dark,
                  ctx.palette.text_primary,
                ),
                fontFamily: `${ctx.headingFontFamily}, sans-serif`,
                fontSize: 38,
                fontWeight: 900,
              }}
            >
              <AnimatedCounter
                value={ctx.highlightStat}
                startFrame={ctx.beats.counterFrame}
              />
            </div>
          ) : null}
        </div>

        <div
          style={{
            height: 220,
            padding: '18px 16px',
            borderRadius: 22,
            backgroundColor: hexToRgba(ctx.palette.background, 0.72),
            border: `2px solid ${hexToRgba(ctx.toneColor, 0.45)}`,
            display: 'grid',
            gridTemplateColumns: 'repeat(14, 1fr)',
            alignItems: 'end',
            gap: 12,
          }}
        >
          {bars.map((heightRatio, index) => (
            <div
              key={index}
              style={{
                height: `${Math.round(heightRatio * 100)}%`,
                borderRadius: 999,
                background:
                  index % 4 === 2
                    ? ctx.toneColor
                    : ctx.palette.primary_accent,
              }}
            />
          ))}
        </div>
      </div>

      <StageHeadline
        text={ctx.headline}
        palette={ctx.palette}
        headingFontFamily={ctx.headingFontFamily}
      />
      <StageSubtext
        text={ctx.subtext}
        palette={ctx.palette}
        bodyFontFamily={ctx.bodyFontFamily}
      />
    </div>
  );
};

const resolveDotFillCount = (statText: string): number => {
  const ratioMatch = statText.match(/(\d+(?:[.,]\d+)?)\s*(?:dari|\/)\s*(\d+)/i);
  if (ratioMatch) {
    const num = Number(ratioMatch[1].replace(',', '.'));
    const den = Math.max(1, Number(ratioMatch[2]));
    return Math.max(1, Math.min(20, Math.round((num / den) * 20)));
  }
  const numMatch = statText.match(/\d+(?:[.,]\d+)?/);
  if (numMatch) {
    const val = Number(numMatch[0].replace(',', '.'));
    if (statText.includes('%')) {
      return Math.max(1, Math.min(20, Math.round((val / 100) * 20)));
    }
    if (val <= 20) {
      return Math.max(1, Math.round(val));
    }
    if (val <= 100) {
      return Math.max(1, Math.min(20, Math.round((val / 100) * 20)));
    }
  }
  return 12;
};

export const DotMapMotif: React.FC<{ ctx: MotifRenderContext }> = ({ ctx }) => {
  const statText = ctx.highlightStat || ctx.stamp;
  const activeCount = resolveDotFillCount(statText);
  const start = ctx.beats.counterFrame;

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        gap: 24,
      }}
    >
      <StageHeadline
        text={ctx.headline}
        palette={ctx.palette}
        headingFontFamily={ctx.headingFontFamily}
      />

      <div
        style={{
          ...cardShellStyle(ctx, ctx.toneColor, true),
          padding: '30px 32px',
          display: 'flex',
          flexDirection: 'column',
          gap: 22,
        }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <span
            style={{
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: 48,
              fontWeight: 900,
              color: ctx.toneColor,
            }}
          >
            {statText ? (
              <AnimatedCounter value={statText} startFrame={start} />
            ) : (
              `${activeCount * 5}%`
            )}
          </span>
          <ctx.icon size={48} color={ctx.toneColor} />
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(5, 1fr)',
            gap: 18,
            justifyItems: 'center',
          }}
        >
          {Array.from({ length: 20 }, (_, idx) => {
            const lit =
              idx < activeCount &&
              ctx.frame >= start + Math.floor(idx * 1.4);
            return (
              <div
                key={idx}
                style={{
                  width: 58,
                  height: 58,
                  borderRadius: '50%',
                  border: `3px solid ${ctx.palette.ink_dark}`,
                  backgroundColor: lit
                    ? ctx.toneColor
                    : hexToRgba(ctx.palette.text_primary, 0.16),
                  transform: `scale(${lit ? 1 : 0.85})`,
                }}
              />
            );
          })}
        </div>
      </div>

      <StageSubtext
        text={ctx.subtext}
        palette={ctx.palette}
        bodyFontFamily={ctx.bodyFontFamily}
      />
    </div>
  );
};

export const ListRevealMotif: React.FC<{ ctx: MotifRenderContext }> = ({
  ctx,
}) => {
  const splitItems = parseValidSplitItems(ctx.elements?.split_items);
  const rawList = Array.isArray(ctx.elements?.list_items)
    ? ctx.elements.list_items
    : Array.isArray(ctx.elements?.steps)
      ? ctx.elements.steps
      : splitItems
        ? splitItems.map((item) => item.text ?? '')
        : [];

  const items = dedupeDistinctRows(
    [...rawList, ctx.subtext, ctx.stamp],
    3,
  );
  const stepSpan = Math.max(16, Math.round(ctx.durationFrames * 0.22));

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        gap: 32,
      }}
    >
      <StageHeadline
        text={ctx.headline}
        palette={ctx.palette}
        headingFontFamily={ctx.headingFontFamily}
      />

      <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
        {items.map((itemText, idx) => {
          const trigger = idx * stepSpan;
          const reveal = spring({
            frame: Math.max(0, ctx.frame - trigger),
            fps: ctx.fps,
            config: { damping: 13, stiffness: 165, mass: 0.75 },
          });
          const active = ctx.frame >= trigger;
          return (
            <div
              key={`${idx}-${itemText}`}
              style={{
                ...cardShellStyle(
                  ctx,
                  active ? ctx.toneColor : ctx.palette.surface,
                  active,
                ),
                padding: '24px 26px',
                display: 'flex',
                alignItems: 'center',
                gap: 18,
                opacity: active ? Math.max(0.2, reveal) : 0.25,
                transform: `translateY(${(1 - reveal) * 20}px)`,
              }}
            >
              <CheckCircle size={36} color={ctx.toneColor} strokeWidth={2.4} />
              <span
                style={{
                  fontFamily: `${ctx.bodyFontFamily}, sans-serif`,
                  fontSize: 38,
                  fontWeight: 700,
                  lineHeight: 1.24,
                  color: ctx.palette.text_primary,
                }}
              >
                {itemText}
              </span>
            </div>
          );
        })}
      </div>

      {ctx.stamp && !items.includes(ctx.stamp) ? (
        <SlantedStampPill
          label={ctx.stamp}
          stampFrame={ctx.beats.stampFrame}
          accentColor={ctx.toneColor}
          palette={ctx.palette}
          headingFontFamily={ctx.headingFontFamily}
          counterFrame={ctx.beats.counterFrame}
        />
      ) : null}
    </div>
  );
};

export const CtaCommentMotif: React.FC<{ ctx: MotifRenderContext }> = ({
  ctx,
}) => {
  const showCursor = Math.floor(ctx.frame / 18) % 2 === 0;
  const buttonPulse = 1 + Math.sin(ctx.frame / 10) * 0.03;
  const promptText = ctx.subtext || ctx.headline;

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        gap: 28,
      }}
    >
      <StageHeadline
        text={ctx.headline}
        palette={ctx.palette}
        headingFontFamily={ctx.headingFontFamily}
        centered
      />

      <div
        style={{
          ...cardShellStyle(ctx, ctx.toneColor, true),
          padding: '34px 32px',
          display: 'flex',
          flexDirection: 'column',
          gap: 24,
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            color: ctx.toneColor,
            fontFamily: `${ctx.headingFontFamily}, sans-serif`,
            fontSize: 28,
            fontWeight: 800,
          }}
        >
          <MessageSquare size={32} />
          <span>PENDAPATMU DI KOMENTAR</span>
        </div>

        <div
          style={{
            padding: '24px 26px',
            borderRadius: 20,
            border: `3px solid ${hexToRgba(ctx.palette.text_primary, 0.35)}`,
            backgroundColor: hexToRgba(ctx.palette.background, 0.85),
            color: ctx.palette.text_primary,
            fontFamily: `${ctx.bodyFontFamily}, sans-serif`,
            fontSize: 38,
            fontWeight: 700,
            lineHeight: 1.3,
          }}
        >
          {promptText}
          <span style={{ opacity: showCursor ? 1 : 0, color: ctx.toneColor }}>
            |
          </span>
        </div>

        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 16,
          }}
        >
          <span
            style={{
              fontFamily: `${ctx.bodyFontFamily}, sans-serif`,
              fontSize: 26,
              fontWeight: 700,
              color: ctx.palette.text_muted,
            }}
          >
            #XentraProject
          </span>
          <div
            style={{
              padding: '14px 26px',
              borderRadius: 16,
              border: `3px solid ${ctx.palette.ink_dark}`,
              backgroundColor: ctx.toneColor,
              color: getContrastTextColor(
                ctx.toneColor,
                ctx.palette.ink_dark,
                ctx.palette.text_primary,
              ),
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: 28,
              fontWeight: 900,
              transform: `scale(${buttonPulse})`,
            }}
          >
            TULIS TOPIK BERIKUTNYA
          </div>
        </div>
      </div>
    </div>
  );
};

export const StatGaugeFallbackMotif: React.FC<{ ctx: MotifRenderContext }> = ({
  ctx,
}) => {
  const numMatch = ctx.highlightStat.match(/\d+(?:[.,]\d+)?/);
  if (!numMatch) {
    return <BigNumberMotif ctx={ctx} />;
  }

  const rawNum = Number(numMatch[0].replace(',', '.'));
  const targetRatio = Math.min(
    1,
    Math.max(0.08, ctx.highlightStat.includes('%') || rawNum <= 100 ? rawNum / 100 : 0.78),
  );
  const progress = interpolate(
    ctx.frame,
    [ctx.beats.counterFrame, ctx.beats.counterFrame + 32],
    [0, targetRatio],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        gap: 24,
      }}
    >
      <StageHeadline
        text={ctx.headline}
        palette={ctx.palette}
        headingFontFamily={ctx.headingFontFamily}
      />

      <div
        style={{
          ...cardShellStyle(ctx, ctx.toneColor, true),
          padding: '36px 32px',
          display: 'flex',
          flexDirection: 'column',
          gap: 26,
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 20,
          }}
        >
          <IconOrb
            size={170}
            icon={ctx.icon}
            accentColor={ctx.toneColor}
            palette={ctx.palette}
            iconEntry={ctx.iconEntry}
          />
          <div
            style={{
              fontFamily: `${ctx.headingFontFamily}, sans-serif`,
              fontSize: 96,
              fontWeight: 900,
              color: ctx.toneColor,
              letterSpacing: -2,
            }}
          >
            <AnimatedCounter
              value={ctx.highlightStat}
              startFrame={ctx.beats.counterFrame}
            />
          </div>
        </div>

        <div
          style={{
            height: 34,
            borderRadius: 999,
            border: `3px solid ${ctx.palette.ink_dark}`,
            backgroundColor: hexToRgba(ctx.palette.background, 0.8),
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              width: `${Math.round(progress * 100)}%`,
              height: '100%',
              borderRadius: 999,
              background: `linear-gradient(90deg, ${ctx.palette.primary_accent}, ${ctx.toneColor})`,
            }}
          />
        </div>
      </div>

      <StageSubtext
        text={ctx.subtext}
        palette={ctx.palette}
        bodyFontFamily={ctx.bodyFontFamily}
      />
    </div>
  );
};

export const HeroStageFallbackMotif: React.FC<{
  ctx: MotifRenderContext;
  centered?: boolean;
}> = ({ ctx, centered = false }) => {
  const highlightBoost = getBeatProgress(ctx, ctx.beats.highlightFrame);

  return (
    <div
      style={{
        flex: 1,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        alignItems: centered ? 'center' : 'stretch',
        gap: 24,
      }}
    >
      <div
        style={{
          ...cardShellStyle(ctx, ctx.toneColor, highlightBoost > 0.2),
          padding: '38px 34px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: 24,
        }}
      >
        <IconOrb
          size={260}
          icon={ctx.icon}
          accentColor={ctx.toneColor}
          palette={ctx.palette}
          iconEntry={ctx.iconEntry}
          highlightBoost={highlightBoost}
        />
        {ctx.stamp ? (
          <SlantedStampPill
            label={ctx.stamp}
            stampFrame={ctx.beats.stampFrame}
            accentColor={ctx.toneColor}
            palette={ctx.palette}
            headingFontFamily={ctx.headingFontFamily}
            counterFrame={ctx.beats.counterFrame}
            fontSize={38}
          />
        ) : null}
      </div>

      <div
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: centered ? 'center' : 'flex-start',
          gap: 16,
        }}
      >
        <StageHeadline
          text={ctx.headline}
          palette={ctx.palette}
          headingFontFamily={ctx.headingFontFamily}
          centered={centered}
        />
        <StageSubtext
          text={ctx.subtext}
          palette={ctx.palette}
          bodyFontFamily={ctx.bodyFontFamily}
          centered={centered}
        />
      </div>
    </div>
  );
};
