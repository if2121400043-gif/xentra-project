import React from 'react';
import { interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { getContrastTextColor, hexToRgba, type XentraPalette } from '../../theme';

export const AnimatedCounter: React.FC<{
  value: string;
  startFrame: number;
  duration?: number;
}> = ({ value, startFrame, duration = 26 }) => {
  const frame = useCurrentFrame();
  const match = value.match(/^([^0-9]*)(\d+(?:[.,]\d+)?)(.*)$/);
  if (!match) {
    return <span>{value}</span>;
  }

  const [, prefix, rawNumber, suffix] = match;
  const normalized = rawNumber.replace(',', '.');
  const decimals = normalized.includes('.') ? normalized.split('.')[1].length : 0;
  const target = Number(normalized);
  const progress = interpolate(
    frame,
    [startFrame, startFrame + duration],
    [0, 1],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const current = target * progress;
  const formatted =
    decimals > 0 ? current.toFixed(decimals) : String(Math.round(current));

  return (
    <span>
      {prefix}
      {rawNumber.includes(',') ? formatted.replace('.', ',') : formatted}
      {suffix}
    </span>
  );
};

export const StageContextBadge: React.FC<{
  text: string;
  accentColor: string;
  palette: XentraPalette;
  headingFontFamily: string;
}> = ({ text, accentColor, palette, headingFontFamily }) => {
  const trimmed = text.trim();
  if (!trimmed) {
    return null;
  }
  const textColor = getContrastTextColor(
    accentColor,
    palette.ink_dark,
    palette.text_primary,
  );
  return (
    <div
      style={{
        display: 'inline-flex',
        alignSelf: 'flex-start',
        padding: '10px 20px',
        border: `3px solid ${palette.ink_dark}`,
        borderRadius: 999,
        backgroundColor: accentColor,
        color: textColor,
        boxShadow: `0 6px 0 ${hexToRgba(palette.ink_dark, 0.72)}`,
        fontFamily: `${headingFontFamily}, sans-serif`,
        fontSize: 22,
        fontWeight: 800,
        letterSpacing: 0.9,
        textTransform: 'uppercase',
      }}
    >
      {trimmed}
    </div>
  );
};

export const StageHeadline: React.FC<{
  text: string;
  palette: XentraPalette;
  headingFontFamily: string;
  centered?: boolean;
  maxWidth?: number;
}> = ({
  text,
  palette,
  headingFontFamily,
  centered = false,
  maxWidth = 820,
}) => {
  const len = text.trim().length;
  const fontSize = len > 32 ? 64 : len > 20 ? 74 : 88;
  return (
    <h1
      style={{
        maxWidth,
        margin: 0,
        color: palette.text_primary,
        fontFamily: `${headingFontFamily}, sans-serif`,
        fontSize,
        fontWeight: 800,
        lineHeight: 1.04,
        letterSpacing: -1.8,
        textAlign: centered ? 'center' : 'left',
        textShadow: `0 6px 0 ${hexToRgba(palette.ink_dark, 0.75)}`,
        wordBreak: 'break-word',
      }}
    >
      {text}
    </h1>
  );
};

export const StageSubtext: React.FC<{
  text: string;
  palette: XentraPalette;
  bodyFontFamily: string;
  centered?: boolean;
  maxWidth?: number;
}> = ({
  text,
  palette,
  bodyFontFamily,
  centered = false,
  maxWidth = 800,
}) => {
  if (!text.trim()) {
    return null;
  }
  const fontSize = text.trim().length > 68 ? 38 : 42;
  return (
    <p
      style={{
        maxWidth,
        margin: 0,
        color: palette.text_muted,
        fontFamily: `${bodyFontFamily}, sans-serif`,
        fontSize,
        fontWeight: 600,
        lineHeight: 1.26,
        textAlign: centered ? 'center' : 'left',
      }}
    >
      {text}
    </p>
  );
};

export const SlantedStampPill: React.FC<{
  label: string;
  stampFrame: number;
  accentColor: string;
  palette: XentraPalette;
  headingFontFamily: string;
  counterFrame: number;
  tiltDeg?: number;
  fontSize?: number;
}> = ({
  label,
  stampFrame,
  accentColor,
  palette,
  headingFontFamily,
  counterFrame,
  tiltDeg = -2.5,
  fontSize = 36,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!label.trim()) {
    return null;
  }
  const slam = spring({
    frame: Math.max(0, frame - stampFrame),
    fps,
    config: { damping: 10, stiffness: 200, mass: 0.65 },
  });
  const textColor = getContrastTextColor(
    accentColor,
    palette.ink_dark,
    palette.text_primary,
  );
  const scale = interpolate(slam, [0, 1], [1.28, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const visible = stampFrame <= 0 || frame >= stampFrame ? 1 : 0;

  return (
    <div
      style={{
        display: 'inline-flex',
        alignSelf: 'flex-start',
        padding: '12px 24px',
        border: `4px solid ${palette.ink_dark}`,
        borderRadius: 18,
        backgroundColor: accentColor,
        color: textColor,
        boxShadow: `0 10px 0 ${hexToRgba(palette.ink_dark, 0.72)}`,
        fontFamily: `${headingFontFamily}, sans-serif`,
        fontSize,
        fontWeight: 800,
        letterSpacing: 0.6,
        opacity: visible,
        transform: `rotate(${tiltDeg}deg) scale(${scale})`,
      }}
    >
      <AnimatedCounter value={label} startFrame={counterFrame} />
    </div>
  );
};

export const IconOrb: React.FC<{
  size: number;
  icon: React.ComponentType<{
    size?: number;
    strokeWidth?: number;
    color?: string;
  }>;
  accentColor: string;
  palette: XentraPalette;
  iconEntry: number;
  highlightBoost?: number;
}> = ({
  size,
  icon: Icon,
  accentColor,
  palette,
  iconEntry,
  highlightBoost = 0,
}) => {
  const frame = useCurrentFrame();
  const floatY = Math.sin(frame / 12) * 6;
  const glowScale = 1 + highlightBoost * 0.08;

  return (
    <div
      style={{
        position: 'relative',
        width: size,
        height: size,
        flexShrink: 0,
        display: 'grid',
        placeItems: 'center',
        borderRadius: '50%',
        background: `radial-gradient(circle, ${hexToRgba(
          accentColor,
          0.32 + highlightBoost * 0.16,
        )}, ${hexToRgba(palette.primary_accent, 0.14)} 60%, transparent 74%)`,
        transform: `translateY(${floatY}px) scale(${(0.86 + iconEntry * 0.14) * glowScale})`,
      }}
    >
      <div
        style={{
          position: 'absolute',
          inset: 10,
          border: `3px solid ${hexToRgba(accentColor, 0.72)}`,
          borderRadius: '50%',
          transform: `rotate(${frame * 0.4}deg) scaleX(0.88)`,
        }}
      />
      <div
        style={{
          position: 'absolute',
          inset: 30,
          border: `2px dashed ${hexToRgba(palette.text_primary, 0.45)}`,
          borderRadius: '50%',
          transform: `rotate(${-frame * 0.6}deg) scaleY(0.86)`,
        }}
      />
      <div
        style={{
          width: size * 0.56,
          height: size * 0.56,
          display: 'grid',
          placeItems: 'center',
          border: `3px solid ${hexToRgba(accentColor, 0.85)}`,
          borderRadius: 34,
          background: `linear-gradient(155deg, ${hexToRgba(
            palette.surface,
            0.96,
          )}, ${hexToRgba(palette.ink_dark, 0.92)})`,
          boxShadow: `0 18px 0 ${hexToRgba(palette.ink_dark, 0.52)}`,
        }}
      >
        <Icon
          size={Math.round(size * 0.31)}
          strokeWidth={1.85}
          color={accentColor}
        />
      </div>
    </div>
  );
};
