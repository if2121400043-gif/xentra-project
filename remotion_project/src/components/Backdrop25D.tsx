import React from 'react';
import { interpolate, useCurrentFrame } from 'remotion';

interface Backdrop25DProps {
  accent?: string;
}

const PARTICLES = Array.from({ length: 22 }, (_, index) => ({
  left: (index * 47 + 11) % 100,
  top: (index * 67 + 19) % 100,
  size: 3 + (index % 4),
  speed: 0.4 + (index % 5) * 0.12,
  phase: index * 17,
}));

export const Backdrop25D: React.FC<Backdrop25DProps> = ({
  accent = '#38BDF8',
}) => {
  const frame = useCurrentFrame();
  const gridOffset = interpolate(frame % 180, [0, 180], [0, -72]);

  return (
    <div
      aria-hidden="true"
      style={{
        position: 'absolute',
        inset: 0,
        overflow: 'hidden',
        background:
          `radial-gradient(ellipse at 50% 43%, ${accent}38 0%, transparent 48%), ` +
          'radial-gradient(ellipse at 14% 12%, rgba(34, 197, 94, 0.16) 0%, transparent 36%), ' +
          'linear-gradient(155deg, #07111F 0%, #14253B 48%, #101827 100%)',
      }}
    >
      <div
        style={{
          position: 'absolute',
          inset: '-20%',
          opacity: 0.16,
          backgroundImage:
            'linear-gradient(rgba(226,232,240,0.22) 1px, transparent 1px), linear-gradient(90deg, rgba(226,232,240,0.22) 1px, transparent 1px)',
          backgroundSize: '84px 84px',
          transform: `perspective(900px) rotateX(58deg) translateY(${gridOffset}px) scale(1.3)`,
          transformOrigin: 'center 72%',
        }}
      />
      {PARTICLES.map((particle, index) => {
        const drift = Math.sin((frame + particle.phase) / 34) * 18;
        const rise = (frame * particle.speed + particle.phase) % 210;
        return (
          <span
            key={index}
            style={{
              position: 'absolute',
              left: `${particle.left}%`,
              top: `${(particle.top + 100 - rise / 10) % 100}%`,
              width: particle.size,
              height: particle.size,
              borderRadius: '50%',
              backgroundColor: index % 3 === 0 ? '#FACC15' : '#E2E8F0',
              opacity: 0.2 + ((index + frame) % 5) * 0.045,
              transform: `translateX(${drift}px)`,
            }}
          />
        );
      })}
    </div>
  );
};
