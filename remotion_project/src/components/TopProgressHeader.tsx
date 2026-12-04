import React from 'react';
import { loadFont } from '@remotion/google-fonts/PlusJakartaSans';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { getContrastTextColor, getTheme, hexToRgba } from '../theme';

const { fontFamily } = loadFont('normal', {
  weights: ['600', '700', '800'],
  subsets: ['latin'],
});

interface TopProgressHeaderProps {
  topic: string;
  sceneIndex: number;
  sceneCount: number;
}

const fitTopicWithoutEllipsis = (rawTopic: string, maxChars = 64): string => {
  const clean = rawTopic.trim().replace(/\s+/g, ' ');
  if (!clean) {
    return 'Xentra Project';
  }
  if (clean.length <= maxChars) {
    return clean;
  }
  const words = clean.split(' ');
  const kept: string[] = [];
  for (const word of words) {
    const candidate = kept.length > 0 ? `${kept.join(' ')} ${word}` : word;
    if (candidate.length <= maxChars) {
      kept.push(word);
    } else {
      break;
    }
  }
  return kept.length > 0 ? kept.join(' ') : clean.slice(0, maxChars);
};

export const TopProgressHeader: React.FC<TopProgressHeaderProps> = ({
  topic,
  sceneIndex,
  sceneCount,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { palette, positiveColor } = getTheme();
  const safeCount = Math.max(1, sceneCount);
  const safeIndex = Math.max(0, Math.min(safeCount - 1, sceneIndex));
  const displayTopic = fitTopicWithoutEllipsis(topic);
  const topicTextColor = getContrastTextColor(
    palette.secondary_accent,
    palette.ink_dark,
    palette.text_primary,
  );
  const activePulse = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 180, mass: 0.7 },
  });

  return (
    <header
      style={{
        position: 'absolute',
        top: 252,
        left: 80,
        right: 140,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'flex-start',
        gap: 10,
        zIndex: 20,
        fontFamily: `${fontFamily}, sans-serif`,
      }}
    >
      <div
        aria-label={`Scene ${safeIndex + 1} of ${safeCount}`}
        style={{
          width: '100%',
          display: 'grid',
          gridTemplateColumns: `repeat(${safeCount}, 1fr)`,
          gap: 5,
          padding: '5px 7px',
          borderRadius: 999,
          border: `2px solid ${hexToRgba(palette.text_primary, 0.2)}`,
          backgroundColor: hexToRgba(palette.background, 0.78),
          boxSizing: 'border-box',
        }}
      >
        {Array.from({ length: safeCount }, (_, index) => {
          const isCurrent = index === safeIndex;
          const isComplete = index < safeIndex;
          const fillColor = isCurrent
            ? palette.secondary_accent
            : isComplete
              ? positiveColor
              : hexToRgba(palette.text_primary, 0.24);
          return (
            <span
              key={index}
              style={{
                height: 8,
                borderRadius: 999,
                backgroundColor: fillColor,
                transform: isCurrent
                  ? `scaleY(${1 + activePulse * 0.25})`
                  : 'scaleY(1)',
              }}
            />
          );
        })}
      </div>

      <div
        style={{
          maxWidth: 820,
          padding: '9px 18px',
          borderRadius: 14,
          border: `3px solid ${palette.ink_dark}`,
          backgroundColor: palette.secondary_accent,
          color: topicTextColor,
          boxShadow: `0 6px 0 ${hexToRgba(palette.ink_dark, 0.68)}`,
          fontSize: 22,
          fontWeight: 800,
          lineHeight: 1.18,
          display: '-webkit-box',
          WebkitLineClamp: 2,
          WebkitBoxOrient: 'vertical',
          overflow: 'hidden',
        }}
      >
        {displayTopic}
      </div>
    </header>
  );
};
