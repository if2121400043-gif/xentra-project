import React from 'react';
import { loadFont } from '@remotion/google-fonts/PlusJakartaSans';
import { Img, staticFile } from 'remotion';

const { fontFamily } = loadFont('normal', {
  weights: ['600', '700', '800'],
  subsets: ['latin'],
});

interface TopProgressHeaderProps {
  topic: string;
  sceneIndex: number;
  sceneCount: number;
}

export const TopProgressHeader: React.FC<TopProgressHeaderProps> = ({
  topic,
  sceneIndex,
  sceneCount,
}) => (
  <header
    style={{
      position: 'absolute',
      top: 140,
      left: 80,
      right: 80,
      paddingTop: 110,
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'flex-start',
      gap: 24,
      zIndex: 20,
      fontFamily: `${fontFamily}, sans-serif`,
    }}
  >
    <div
      style={{
        maxWidth: 560,
        padding: '15px 22px',
        borderRadius: 18,
        border: '3px solid #0F172A',
        backgroundColor: '#FACC15',
        color: '#0F172A',
        boxShadow: '0 8px 0 rgba(15, 23, 42, 0.62)',
        fontSize: 27,
        fontWeight: 800,
        lineHeight: 1.15,
        overflow: 'hidden',
        textOverflow: 'ellipsis',
        whiteSpace: 'nowrap',
      }}
    >
      {topic}
    </div>
    <div
      aria-label={`Scene ${sceneIndex + 1} of ${sceneCount}`}
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'flex-end',
        flexWrap: 'wrap',
        gap: 8,
        maxWidth: 250,
        padding: '12px 14px',
        border: '1px solid rgba(255,255,255,0.22)',
        borderRadius: 18,
        backgroundColor: 'rgba(7, 17, 31, 0.72)',
      }}
    >
      <Img
        src={staticFile('mascot/zulfi_avatar.png')}
        style={{
          width: 44,
          height: 44,
          flexShrink: 0,
          borderRadius: '50%',
          border: '2px solid #FACC15',
          objectFit: 'cover',
        }}
      />
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(8, 10px)',
          alignItems: 'center',
          justifyItems: 'center',
          gap: 8,
        }}
      >
        {Array.from({ length: sceneCount }, (_, index) => {
          const isCurrent = index === sceneIndex;
          const isComplete = index < sceneIndex;
          return (
            <span
              key={index}
              style={{
                width: isCurrent ? 16 : 10,
                height: isCurrent ? 16 : 10,
                borderRadius: '50%',
                backgroundColor: isCurrent
                  ? '#FACC15'
                  : isComplete
                    ? '#22C55E'
                    : 'rgba(226,232,240,0.42)',
                border: isCurrent
                  ? '2px solid #FFFFFF'
                  : '1px solid transparent',
                boxShadow: isCurrent
                  ? '0 0 0 4px rgba(250,204,21,0.2)'
                  : 'none',
              }}
            />
          );
        })}
      </div>
    </div>
  </header>
);
