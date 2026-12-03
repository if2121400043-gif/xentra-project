import React from 'react';
import { spring, useCurrentFrame, useVideoConfig } from 'remotion';

export interface KaraokeWordTiming {
  word: string;
  start_frame: number;
  end_frame: number;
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
    ({ start_frame, end_frame }) =>
      frame >= start_frame && frame < end_frame,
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
    frame: Math.max(0, frame - activeWord.start_frame),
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
        const highlightColor = wordIndex % 2 === 0 ? '#FACC15' : '#22C55E';
        return (
          <span
            key={`${wordIndex}-${item.word}`}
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
            {item.word}
          </span>
        );
      })}
    </div>
  );
};
