import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { getContrastTextColor, getTheme } from '../theme';

export interface KaraokeWordTiming {
  text?: string;
  word?: string;
  startFrame: number;
  endFrame: number;
  highlightKeyword?: string | boolean;
  isKeyword?: boolean;
}

interface KaraokeSubtitleProps {
  wordTimings: KaraokeWordTiming[];
}

export const KaraokeSubtitle: React.FC<KaraokeSubtitleProps> = ({
  wordTimings,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { palette } = getTheme();
  const activeIndex = wordTimings.findIndex(
    ({ startFrame, endFrame }) =>
      frame >= startFrame && frame < endFrame,
  );

  if (activeIndex < 0) {
    return null;
  }

  const firstVisibleIndex = Math.floor(activeIndex / 2) * 2;
  const visibleWords = wordTimings.slice(
    firstVisibleIndex,
    firstVisibleIndex + 2,
  );
  const activeWord = wordTimings[activeIndex];
  const wordPop = spring({
    frame: Math.max(0, frame - activeWord.startFrame),
    fps,
    config: { damping: 12, stiffness: 190, mass: 0.7 },
  });
  const outlineShadow =
    `-3px -3px 0 ${palette.ink_dark}, 3px -3px 0 ${palette.ink_dark}, ` +
    `-3px 3px 0 ${palette.ink_dark}, 3px 3px 0 ${palette.ink_dark}`;

  return (
    <div
      style={{
        position: 'absolute',
        left: 80,
        right: 140,
        bottom: 356,
        minHeight: 102,
        zIndex: 30,
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 14,
        fontFamily: "'Plus Jakarta Sans', sans-serif",
        fontSize: 48,
        fontWeight: 800,
        lineHeight: 1.08,
        textAlign: 'center',
        textShadow: outlineShadow,
      }}
    >
      {visibleWords.map((item, index) => {
        const wordIndex = firstVisibleIndex + index;
        const isActive = wordIndex === activeIndex;
        const text = item.text ?? item.word ?? '';
        const normalizedText = text
          .toLowerCase()
          .replace(/^[^a-z0-9]+|[^a-z0-9]+$/g, '');
        const isKeyword =
          item.isKeyword === true ||
          item.highlightKeyword === true ||
          (typeof item.highlightKeyword === 'string' &&
            item.highlightKeyword.trim().length > 0 &&
            normalizedText ===
              item.highlightKeyword
                .trim()
                .toLowerCase()
                .replace(/^[^a-z0-9]+|[^a-z0-9]+$/g, ''));
        const pillColor = isKeyword
          ? palette.primary_accent
          : palette.secondary_accent;
        const activeTextColor = getContrastTextColor(
          pillColor,
          palette.ink_dark,
          palette.text_primary,
        );

        return (
          <span
            key={`${wordIndex}-${text}`}
            style={{
              display: 'inline-block',
              padding: isActive ? '8px 18px 10px' : '5px 2px',
              borderRadius: 14,
              border: isActive
                ? `3px solid ${palette.ink_dark}`
                : '3px solid transparent',
              backgroundColor: isActive ? pillColor : 'transparent',
              color: isActive ? activeTextColor : palette.text_primary,
              WebkitTextStroke: isActive
                ? '0px transparent'
                : `1.5px ${palette.ink_dark}`,
              textShadow: isActive ? 'none' : undefined,
              transform: isActive
                ? `scale(${0.92 + wordPop * 0.08})`
                : 'scale(1)',
            }}
          >
            {text}
          </span>
        );
      })}
    </div>
  );
};
