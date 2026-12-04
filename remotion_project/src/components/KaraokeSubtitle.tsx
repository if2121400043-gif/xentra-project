import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';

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

  return (
    <div
      style={{
        position: 'absolute',
        left: 80,
        right: 80,
        bottom: 340,
        minHeight: 92,
        zIndex: 30,
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 12,
        fontFamily: "'Plus Jakarta Sans', sans-serif",
        fontSize: 46,
        fontWeight: 800,
        lineHeight: 1.08,
        textAlign: 'center',
        textShadow:
          '-3px -3px 0 #0F172A, 3px -3px 0 #0F172A, -3px 3px 0 #0F172A, 3px 3px 0 #0F172A',
      }}
    >
      {visibleWords.map((item, index) => {
        const wordIndex = firstVisibleIndex + index;
        const isActive = wordIndex === activeIndex;
        const text = item.text ?? item.word ?? '';
        const isKeyword =
          item.isKeyword === true ||
          item.highlightKeyword === true ||
          (typeof item.highlightKeyword === 'string' &&
            item.highlightKeyword.toLowerCase() === text.toLowerCase());
        const highlightColor =
          isKeyword || wordIndex % 2 === 0 ? '#FACC15' : '#22C55E';
        return (
          <span
            key={`${wordIndex}-${text}`}
            style={{
              display: 'inline-block',
              padding: isActive ? '8px 16px 10px' : '5px 0',
              borderRadius: 14,
              border: isActive
                ? '3px solid #0F172A'
                : '3px solid transparent',
              backgroundColor: isActive ? highlightColor : 'transparent',
              color: isActive ? '#0F172A' : '#FFFFFF',
              WebkitTextStroke: isActive ? '0px transparent' : '1px #0F172A',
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
