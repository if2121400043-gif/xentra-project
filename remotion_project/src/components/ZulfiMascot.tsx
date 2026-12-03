import React from 'react';
import {
  AbsoluteFill,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';

export const XENTRA_SAFE_ZONE = {
  top: 250,
  bottom: 350,
  left: 80,
  right: 140,
} as const;

interface ZulfiWatermarkProps {
  primaryAccent?: string;
  secondaryAccent?: string;
  surfaceColor?: string;
  textPrimary?: string;
  inkDark?: string;
  badgeOpacity?: number;
  ghostOpacity?: number;
  showBadge?: boolean;
  showGhost?: boolean;
  badgePosition?: 'top_left' | 'top_right';
  avatarAsset?: string;
}

export const ZulfiWatermark: React.FC<ZulfiWatermarkProps> = ({
  primaryAccent = '#38BDF8',
  secondaryAccent = '#FACC15',
  surfaceColor = '#0F172A',
  textPrimary = '#FFFFFF',
  inkDark = '#0F172A',
  badgeOpacity = 0.92,
  ghostOpacity = 0.045,
  showBadge = true,
  showGhost = true,
  badgePosition = 'top_right',
  avatarAsset = 'mascot/zulfi_avatar.png',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 155, mass: 0.7 },
  });
  const mascotTilt = Math.sin(frame * 0.09) * 3;
  const shimmerX = interpolate(frame % 180, [0, 180], [-18, 18]);

  const positionStyle =
    badgePosition === 'top_right'
      ? {
          top: XENTRA_SAFE_ZONE.top + 18,
          right: XENTRA_SAFE_ZONE.right,
        }
      : {
          top: XENTRA_SAFE_ZONE.top + 18,
          left: XENTRA_SAFE_ZONE.left,
        };

  return (
    <AbsoluteFill style={{ pointerEvents: 'none' }}>
      {showGhost && (
        <div
          style={{
            position: 'absolute',
            top: '50%',
            left: '50%',
            transform: `translate(-50%, -50%) rotate(-18deg) translateX(${shimmerX}px)`,
            opacity: ghostOpacity,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 8,
            userSelect: 'none',
          }}
        >
          <Img
            src={staticFile(avatarAsset)}
            style={{ width: 200, height: 200, objectFit: 'contain' }}
          />
          <span
            style={{
              fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
              fontSize: 34,
              fontWeight: 900,
              letterSpacing: 3,
              color: textPrimary,
              whiteSpace: 'nowrap',
            }}
          >
            @xentraproject • ZULFI
          </span>
        </div>
      )}

      {showBadge && (
        <div
          style={{
            position: 'absolute',
            ...positionStyle,
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            padding: '5px 14px 5px 6px',
            borderRadius: 999,
            backgroundColor: 'rgba(15, 23, 42, 0.78)',
            border: `2.5px solid ${inkDark}`,
            boxShadow: `0 6px 18px rgba(0, 0, 0, 0.28), inset 0 0 0 1.5px ${primaryAccent}`,
            opacity: badgeOpacity * enter,
            transform: `perspective(900px) scale(${interpolate(enter, [0, 1], [0.85, 1])})`,
          }}
        >
          <div
            style={{
              width: 42,
              height: 42,
              borderRadius: '50%',
              overflow: 'hidden',
              backgroundColor: surfaceColor,
              border: `2px solid ${secondaryAccent}`,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              transform: `rotate(${mascotTilt}deg)`,
              flexShrink: 0,
            }}
          >
            <Img
              src={staticFile(avatarAsset)}
              style={{ width: 42, height: 42, objectFit: 'cover' }}
            />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 1 }}>
            <span
              style={{
                fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
                fontSize: 18,
                fontWeight: 900,
                color: secondaryAccent,
                lineHeight: 1.05,
              }}
            >
              @xentraproject
            </span>
            <span
              style={{
                fontFamily: "'Inter', system-ui, sans-serif",
                fontSize: 13,
                fontWeight: 700,
                color: textPrimary,
                letterSpacing: 0.3,
                lineHeight: 1.1,
              }}
            >
              Zulfi • CIO
            </span>
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

interface ZulfiIntroSceneProps {
  durationFrames: number;
  primaryAccent?: string;
  secondaryAccent?: string;
  surfaceColor?: string;
  surfaceLightColor?: string;
  textPrimary?: string;
  textMuted?: string;
  inkDark?: string;
  mascotAsset?: string;
  titleText?: string;
  subtitleText?: string;
  layoutMode?: 'card' | 'full_stage';
  morphTarget?: 'top_left' | 'top_right';
}

export const ZulfiIntroScene: React.FC<ZulfiIntroSceneProps> = ({
  durationFrames,
  primaryAccent = '#38BDF8',
  secondaryAccent = '#FACC15',
  surfaceColor = '#0F172A',
  surfaceLightColor = '#1E293B',
  textPrimary = '#FFFFFF',
  textMuted = '#CBD5E1',
  inkDark = '#0F172A',
  mascotAsset = 'mascot/zulfi_mikir.png',
  titleText = 'BIAR ZULFI BONGKAR!',
  subtitleText = 'Xentra Project',
  layoutMode = 'full_stage',
  morphTarget = 'top_right',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const mascotPop = spring({
    frame,
    fps,
    config: { damping: 10, stiffness: 165, mass: 0.72 },
  });
  const bannerPop = spring({
    frame: Math.max(0, frame - 6),
    fps,
    config: { damping: 11, stiffness: 155, mass: 0.75 },
  });
  const waveSway = Math.sin(frame * 0.25) * 3.5;

  const shrinkStart = Math.max(18, durationFrames - 12);
  const morphProgress = interpolate(
    frame,
    [shrinkStart, durationFrames],
    [0, 1],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' },
  );
  const morphScale = interpolate(morphProgress, [0, 1], [1, 0.28]);
  const morphX = interpolate(
    morphProgress,
    [0, 1],
    [0, morphTarget === 'top_right' ? 280 : -290],
  );
  const morphY = interpolate(morphProgress, [0, 1], [0, -390]);
  const bannerFade = interpolate(morphProgress, [0, 0.65], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });

  if (layoutMode === 'full_stage') {
    return (
      <AbsoluteFill
        style={{
          justifyContent: 'center',
          alignItems: 'center',
          pointerEvents: 'none',
        }}
      >
        {/* Lantai Meja Studio 2.5D Berbayang di Bagian Bawah Panggung */}
        <div
          style={{
            position: 'absolute',
            bottom: 0,
            left: -140,
            right: -140,
            height: 690,
            backgroundColor: '#8B5E3C',
            borderTop: `6px solid ${inkDark}`,
            transform: 'perspective(900px) rotateX(18deg)',
            transformOrigin: 'bottom center',
          }}
        />
        <div
          style={{
            position: 'absolute',
            bottom: 580,
            left: '50%',
            width: 390,
            height: 46,
            borderRadius: '50%',
            backgroundColor: 'rgba(15, 23, 42, 0.34)',
            transform: `translateX(-50%) scale(${mascotPop * bannerFade})`,
          }}
        />

        {/* Banner Nama Bergaya Stempel Kartun di Atas Panggung */}
        <div
          style={{
            position: 'absolute',
            top: XENTRA_SAFE_ZONE.top + 110,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 10,
            opacity: bannerPop * bannerFade,
            transform: `translateY(${(1 - bannerPop) * -22}px) rotate(-1.5deg)`,
          }}
        >
          <div
            style={{
              padding: '12px 28px',
              borderRadius: 18,
              backgroundColor: secondaryAccent,
              border: `4px solid ${inkDark}`,
              boxShadow: '0 10px 0 rgba(15, 23, 42, 0.9)',
              fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
              fontSize: 42,
              fontWeight: 900,
              color: inkDark,
              letterSpacing: -0.5,
            }}
          >
            {titleText}
          </div>
          <div
            style={{
              padding: '7px 20px',
              borderRadius: 12,
              backgroundColor: surfaceColor,
              border: `3px solid ${inkDark}`,
              fontFamily: "'Inter', system-ui, sans-serif",
              fontSize: 22,
              fontWeight: 800,
              color: textPrimary,
            }}
          >
            {subtitleText}
          </div>
        </div>

        {/* Maskot Zulfi Berdiri Besar di Panggung Lalu Menyusut ke Pojok Watermark */}
        <div
          style={{
            position: 'relative',
            marginTop: 80,
            width: 470,
            height: 470,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            transform: `translate(${morphX}px, ${morphY}px) scale(${mascotPop * morphScale}) rotate(${waveSway * (1 - morphProgress)}deg)`,
          }}
        >
          <Img
            src={staticFile(mascotAsset)}
            style={{
              width: 470,
              height: 470,
              objectFit: 'contain',
            }}
          />
        </div>
      </AbsoluteFill>
    );
  }

  return (
    <div
      style={{
        width: '100%',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: 20,
      }}
    >
      <div
        style={{
          position: 'relative',
          width: 340,
          height: 340,
          borderRadius: '50%',
          backgroundColor: surfaceLightColor,
          border: `4px solid ${secondaryAccent}`,
          boxShadow: '0 22px 60px rgba(0, 0, 0, 0.45)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          overflow: 'hidden',
          transform: `translate(${morphX}px, ${morphY}px) scale(${mascotPop * morphScale}) rotate(${waveSway * (1 - morphProgress)}deg)`,
        }}
      >
        <Img
          src={staticFile(mascotAsset)}
          style={{
            width: 330,
            height: 330,
            objectFit: 'contain',
          }}
        />
      </div>

      <div
        style={{
          width: '100%',
          padding: '22px 28px',
          borderRadius: 28,
          backgroundColor: surfaceColor,
          border: `2px solid ${primaryAccent}`,
          boxShadow: '0 18px 44px rgba(0, 0, 0, 0.42)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          textAlign: 'center',
          gap: 8,
          opacity: bannerPop * bannerFade,
          transform: `translateY(${(1 - bannerPop) * 24}px)`,
        }}
      >
        <span
          style={{
            fontFamily: "'Plus Jakarta Sans', system-ui, sans-serif",
            fontSize: 42,
            fontWeight: 900,
            color: secondaryAccent,
            letterSpacing: -0.5,
          }}
        >
          HAI, AKU ZULFI!
        </span>
        <span
          style={{
            fontFamily: "'Inter', system-ui, sans-serif",
            fontSize: 26,
            fontWeight: 700,
            color: textPrimary,
          }}
        >
          CIO • Xentra Project
        </span>
        <span
          style={{
            fontFamily: "'Inter', system-ui, sans-serif",
            fontSize: 21,
            fontWeight: 600,
            color: textMuted,
          }}
        >
          Siap kupas tuntas fakta menarik untukmu
        </span>
      </div>
    </div>
  );
};
