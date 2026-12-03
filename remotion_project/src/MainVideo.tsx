import React from 'react';
import {
  AbsoluteFill,
  Audio,
  Img,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import scriptData from '../../workspace/04_script.json';
import storyboardData from '../../workspace/05_storyboard.json';
import soundDesignData from '../../workspace/06_sound_design.json';
import {
  XENTRA_SAFE_ZONE,
  ZulfiIntroScene,
  ZulfiWatermark,
} from './components/ZulfiMascot';

const COLORS = {
  ink: '#0F172A',
  yellow: '#FACC15',
  white: '#FFFFFF',
};

interface WordTiming {
  word: string;
  start_frame: number;
  end_frame: number;
}

interface Scene {
  scene_id: number;
  scene_role: 'hook' | 'cio_intro' | 'content' | 'audience_cta';
  start_frame: number;
  duration_frames: number;
  audio_file: string;
  voiceover_text: string;
  on_screen_headline: string;
  on_screen_subtext: string;
  highlight_keyword: string;
  word_timings: WordTiming[];
}

interface SfxEvent {
  sfx_file: string;
  offset_frame: number;
  volume: number;
  reason: string;
}

interface StoryboardScene {
  scene_id: number;
  context_badge_text: string;
  layout_template: string;
  mascot_overlay: {
    asset_file: string;
    expression_context: string;
  };
  sfx_moments: Array<{ offset_frame: number; suggested_sfx: string }>;
  animation_preset: {
    camera_shake_frame: number | null;
    camera_motion: string;
    stamp_style: string;
    stagger_delays?: {
      stamp?: number;
      props?: number;
    };
  };
  elements: {
    important_stamp: string;
    callout_value?: string;
    split_labels: string[];
  };
}

interface SceneSfxEntry {
  scene_id: number;
  events: SfxEvent[];
}

const SCENES = scriptData.scenes as Scene[];
const STORYBOARD = storyboardData.scenes_blueprint as StoryboardScene[];
const SFX_BY_SCENE = soundDesignData.scene_sfx_events as SceneSfxEntry[];

const sceneArt: Record<
  number,
  { icon: string; label: string; detail: string; accent: string }
> = {
  1: { icon: '🤚', label: 'SENTUHAN SENDIRI', detail: 'Kok terasa biasa saja?', accent: '#F97316' },
  2: { icon: '🧠', label: 'RAHASIA OTAK', detail: 'Prediksi sebelum terasa', accent: '#38BDF8' },
  3: { icon: '✋', label: 'BUKAN SOAL KUAT', detail: 'Tekanan bukan satu-satunya kunci', accent: '#FB7185' },
  4: { icon: '💡', label: 'KUNCINYA: KEJUTAN', detail: 'Otak lebih peka pada yang tak terduga', accent: '#FBBF24' },
  5: { icon: '🧠', label: 'PEMINDAIAN fMRI', detail: 'Blakemore • 1998', accent: '#A78BFA' },
  6: { icon: '📉', label: 'RESPONS MEREDUP', detail: 'Sentuhan diri lebih terprediksi', accent: '#38BDF8' },
  7: { icon: '🧠', label: 'OTAK KECIL', detail: 'Mengirim salinan perintah gerak', accent: '#34D399' },
  8: { icon: '💬', label: 'PESAN DARI DIRI SENDIRI', detail: 'Tak ada kejutan saat kita mengetik', accent: '#60A5FA' },
  9: { icon: '🤖', label: 'ROBOT PENGGELITIK', detail: 'Gerak tangan mengendalikan kuas', accent: '#22D3EE' },
  10: { icon: '⏱️', label: 'JEDA 0–200 ms', detail: 'Prediksi meleset, geli meningkat', accent: '#FB7185' },
  11: { icon: '🪶', label: 'KNISMESIS', detail: 'Geli ringan di permukaan kulit', accent: '#4ADE80' },
  12: { icon: '🛡️', label: 'GARGALESIS', detail: 'Geli kuat dan refleks menghindar', accent: '#F97316' },
  13: { icon: '🙂', label: 'SENYUM BUKAN BAHAGIA', detail: '84 peserta • respons campuran', accent: '#F472B6' },
  14: { icon: '🌙', label: 'ADA PENGECUALIAN', detail: 'Pemantauan diri dapat berubah', accent: '#818CF8' },
  15: { icon: '↗️', label: 'OTAK SUDAH MENDUGA', detail: 'Yang tak terduga terasa lebih kuat', accent: '#FACC15' },
  16: { icon: '💬', label: 'GILIRAN KAMU!', detail: 'Tulis ide topik berikutnya', accent: '#34D399' },
};

const stages = [
  { wall: 'linear-gradient(155deg, #16324f 0%, #337c8a 48%, #f5a65b 100%)', floor: '#c27b4b' },
  { wall: 'linear-gradient(155deg, #123449 0%, #2c8291 55%, #f0bf74 100%)', floor: '#9b6848' },
  { wall: 'linear-gradient(155deg, #492c42 0%, #b05b62 48%, #f6bc75 100%)', floor: '#9c574c' },
  { wall: 'linear-gradient(155deg, #243b55 0%, #4297a4 52%, #ffcd7b 100%)', floor: '#aa7350' },
  { wall: 'linear-gradient(155deg, #27264f 0%, #695ea3 48%, #f6b76d 100%)', floor: '#765d83' },
  { wall: 'linear-gradient(155deg, #174158 0%, #348a93 50%, #f2bf75 100%)', floor: '#996c54' },
  { wall: 'linear-gradient(155deg, #203e51 0%, #397f8a 54%, #f3bb76 100%)', floor: '#916b4e' },
  { wall: 'linear-gradient(155deg, #153d59 0%, #368ca7 50%, #f6c575 100%)', floor: '#96664c' },
  { wall: 'linear-gradient(155deg, #173b51 0%, #2c7581 52%, #edb974 100%)', floor: '#87614d' },
  { wall: 'linear-gradient(155deg, #472e43 0%, #b75b63 52%, #ffd077 100%)', floor: '#a35b4e' },
  { wall: 'linear-gradient(155deg, #204653 0%, #4d9b8a 52%, #f8d08c 100%)', floor: '#99724f' },
  { wall: 'linear-gradient(155deg, #54394a 0%, #c36c5b 50%, #f5c27d 100%)', floor: '#9b5b4c' },
  { wall: 'linear-gradient(155deg, #49304c 0%, #b76382 50%, #ffd08b 100%)', floor: '#9c6657' },
  { wall: 'linear-gradient(155deg, #252b55 0%, #666fa6 52%, #e8b77c 100%)', floor: '#735d7a' },
  { wall: 'linear-gradient(155deg, #163b52 0%, #39818a 52%, #f0c77e 100%)', floor: '#946a4f' },
  { wall: 'linear-gradient(155deg, #153c50 0%, #318b82 52%, #f3c67d 100%)', floor: '#94694d' },
];

const ContextBadge: React.FC<{ text: string }> = ({ text }) => (
  <div
    style={{
      position: 'absolute',
      top: XENTRA_SAFE_ZONE.top + 24,
      left: XENTRA_SAFE_ZONE.left,
      zIndex: 20,
      maxWidth: 430,
      padding: '10px 18px',
      backgroundColor: COLORS.yellow,
      border: `4px solid ${COLORS.ink}`,
      borderRadius: 16,
      color: COLORS.ink,
      fontFamily: "'Plus Jakarta Sans', sans-serif",
      fontSize: 22,
      fontWeight: 900,
      letterSpacing: 0.3,
      boxShadow: '0 7px 0 rgba(15, 23, 42, 0.88)',
    }}
  >
    {text}
  </div>
);

const LiveCaptions: React.FC<{ scene: Scene }> = ({ scene }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = scene.word_timings ?? [];
  const activeIndex = words.findIndex(
    (word) => frame >= word.start_frame && frame < word.end_frame,
  );
  if (activeIndex < 0) {
    return null;
  }
  const firstWordIndex = Math.floor(activeIndex / 2) * 2;
  const visibleWords = words.slice(firstWordIndex, firstWordIndex + 2);
  const pop = spring({ frame: Math.max(0, frame - (words[activeIndex]?.start_frame ?? 0)), fps, config: { damping: 12, stiffness: 190 } });

  return (
    <div
      style={{
        position: 'absolute',
        left: 80,
        right: 140,
        bottom: XENTRA_SAFE_ZONE.bottom + 22,
        minHeight: 82,
        zIndex: 30,
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        gap: 12,
        fontFamily: "'Plus Jakarta Sans', sans-serif",
        fontSize: 48,
        fontWeight: 900,
        lineHeight: 1.05,
        textAlign: 'center',
        textShadow: `-3px -3px 0 ${COLORS.ink}, 3px -3px 0 ${COLORS.ink}, -3px 3px 0 ${COLORS.ink}, 3px 3px 0 ${COLORS.ink}`,
      }}
    >
      {visibleWords.map((item) => {
        const wordIndex = words.indexOf(item);
        const isActive = wordIndex === activeIndex;
        return (
          <span
            key={`${wordIndex}-${item.word}`}
            style={{
              display: 'inline-block',
              padding: isActive ? '7px 15px 9px' : '5px 0',
              borderRadius: 14,
              border: isActive ? `3px solid ${COLORS.ink}` : '3px solid transparent',
              backgroundColor: isActive ? COLORS.yellow : 'transparent',
              color: isActive ? COLORS.ink : COLORS.white,
              WebkitTextStroke: isActive ? '0px transparent' : `1px ${COLORS.ink}`,
              transform: `scale(${isActive ? interpolate(pop, [0, 1], [0.92, 1]) : 1})`,
              textShadow: isActive ? 'none' : undefined,
            }}
          >
            {item.word}
          </span>
        );
      })}
    </div>
  );
};

const EvidenceVisual: React.FC<{
  sceneId: number;
  accent: string;
  frame: number;
  layoutTemplate?: string;
}> = ({ sceneId, accent, frame, layoutTemplate }) => {
  const { fps } = useVideoConfig();
  const reveal = spring({ frame, fps, config: { damping: 15, stiffness: 115 } });
  const progress = interpolate(frame, [0, 40], [0, 1], {
    extrapolateRight: 'clamp',
  });
  const pulse = 0.7 + Math.sin(frame / 8) * 0.18;
  const isSplit = layoutTemplate?.includes('split') || sceneId === 6 || sceneId === 13;

  return (
    <svg
      viewBox="0 0 440 250"
      width="520"
      height="295"
      role="img"
      aria-label={sceneArt[sceneId]?.label ?? 'Visualisasi konsep'}
      style={{
        overflow: 'visible',
        transform: `scale(${interpolate(reveal, [0, 1], [0.92, 1])})`,
        transformOrigin: 'center',
      }}
    >
      <ellipse cx="220" cy="220" rx="158" ry="15" fill="rgba(15,23,42,0.28)" />
      {isSplit ? (
        <>
          <path d="M220 36V204" stroke="rgba(255,255,255,0.45)" strokeWidth="4" strokeDasharray="8 8" />
          <rect x="48" y="52" width="132" height="130" rx="22" fill="rgba(15,23,42,0.62)" stroke={accent} strokeWidth="5" />
          <rect x="260" y="52" width="132" height="130" rx="22" fill="rgba(15,23,42,0.62)" stroke="#FACC15" strokeWidth="5" />
          <rect x="86" y={142 - progress * 56} width="56" height={progress * 56} rx="10" fill={accent} />
          <rect x="298" y={112 - progress * 26} width="56" height={progress * 26} rx="10" fill="#FACC15" />
          <text x="114" y="208" fill="#FFFFFF" fontSize="18" fontWeight="800" textAnchor="middle">
            {sceneId === 13 ? 'SENYUM' : 'DIRI SENDIRI'}
          </text>
          <text x="326" y="208" fill="#FFFFFF" fontSize="18" fontWeight="800" textAnchor="middle">
            {sceneId === 13 ? 'TAK NYAMAN' : 'ORANG LAIN'}
          </text>
          <circle cx="220" cy="116" r="25" fill="#FACC15" stroke="#0F172A" strokeWidth="5" />
          <text x="220" y="124" fill="#0F172A" fontSize="23" fontWeight="900" textAnchor="middle">VS</text>
        </>
      ) : sceneId === 9 ? (
        <>
          <rect x="48" y="174" width="344" height="22" rx="11" fill="#0F172A" opacity="0.72" />
          <rect x="182" y="146" width="76" height="28" rx="10" fill={accent} stroke="#0F172A" strokeWidth="5" />
          <g transform={`translate(${Math.sin(frame / 12) * 20}, 0)`}>
            <path d="M220 146V115" stroke="#FACC15" strokeWidth="18" strokeLinecap="round" />
            <g transform={`rotate(${Math.sin(frame / 14) * 18} 220 114)`}>
              <path d="M220 114L276 78" stroke={accent} strokeWidth="18" strokeLinecap="round" />
              <circle cx="220" cy="114" r="13" fill="#FFFFFF" stroke="#0F172A" strokeWidth="5" />
              <circle cx="276" cy="78" r="13" fill="#FFFFFF" stroke="#0F172A" strokeWidth="5" />
              <path d="M276 78L320 90" stroke="#FACC15" strokeWidth="12" strokeLinecap="round" />
              <path d="M320 90l18-13m-18 13 20 8" stroke="#0F172A" strokeWidth="5" strokeLinecap="round" />
            </g>
          </g>
          <path d="M74 122h54" stroke="#FFFFFF" strokeWidth="6" strokeLinecap="round" opacity={pulse} />
          <path d="M86 102h40" stroke="#FFFFFF" strokeWidth="4" strokeLinecap="round" opacity={pulse * 0.7} />
        </>
      ) : sceneId === 10 ? (
        <>
          <path d="M64 126H376" stroke="#0F172A" strokeWidth="14" strokeLinecap="round" />
          <path d={`M64 126H${64 + progress * 312}`} stroke={accent} strokeWidth="9" strokeLinecap="round" />
          <circle cx={64 + progress * 312} cy="126" r="23" fill="#FACC15" stroke="#0F172A" strokeWidth="6" />
          <text x="64" y="178" fill="#FFFFFF" fontSize="20" fontWeight="800" textAnchor="middle">0 ms</text>
          <text x="376" y="178" fill="#FFFFFF" fontSize="20" fontWeight="800" textAnchor="middle">200 ms</text>
          <text x="220" y="74" fill="#FFFFFF" fontSize="30" fontWeight="900" textAnchor="middle">JEDA ROBOT</text>
          <path d="M92 92l-16-16m16 16 16-16" stroke="#FACC15" strokeWidth="7" strokeLinecap="round" />
          <path d="M348 92l-16-16m16 16 16-16" stroke="#FACC15" strokeWidth="7" strokeLinecap="round" />
        </>
      ) : sceneId === 5 ? (
        <>
          <rect x="88" y="47" width="264" height="152" rx="76" fill="rgba(15,23,42,0.65)" stroke={accent} strokeWidth="8" />
          <rect x="123" y="70" width="194" height="104" rx="52" fill="rgba(255,255,255,0.12)" stroke="#FFFFFF" strokeWidth="4" />
          <circle cx="220" cy="121" r="42" fill="#FACC15" opacity={0.45 + progress * 0.4} />
          <path d="M220 86c-23 0-33 20-23 35-12 21 3 43 23 39 20 4 35-18 23-39 10-15 0-35-23-35z" fill={accent} stroke="#0F172A" strokeWidth="5" />
          <path d="M220 95v52m-18-35 18 10 18-10" fill="none" stroke="#FFFFFF" strokeWidth="5" strokeLinecap="round" />
        </>
      ) : sceneId === 3 ? (
        <>
          <path d="M84 160a136 136 0 0 1 272 0" fill="none" stroke="#FFFFFF" strokeWidth="18" strokeLinecap="round" opacity="0.72" />
          <path d="M84 160a136 136 0 0 1 272 0" fill="none" stroke={accent} strokeWidth="18" strokeLinecap="round" strokeDasharray={`${progress * 420} 430`} />
          <g transform={`rotate(${-78 + progress * 156} 220 160)`}>
            <path d="M220 160V64" stroke="#FACC15" strokeWidth="12" strokeLinecap="round" />
            <circle cx="220" cy="160" r="18" fill="#FFFFFF" stroke="#0F172A" strokeWidth="6" />
          </g>
          <text x="220" y="205" fill="#FFFFFF" fontSize="23" fontWeight="900" textAnchor="middle">TEKANAN ≠ SENSASI</text>
        </>
      ) : sceneId === 8 ? (
        <>
          <path d="M72 66h172a22 22 0 0 1 22 22v52a22 22 0 0 1-22 22h-85l-40 28v-28h-47a22 22 0 0 1-22-22V88a22 22 0 0 1 22-22z" fill={accent} stroke="#0F172A" strokeWidth="6" />
          <circle cx="112" cy="114" r="8" fill="#0F172A" opacity={pulse} />
          <circle cx="156" cy="114" r="8" fill="#0F172A" opacity={pulse} />
          <circle cx="200" cy="114" r="8" fill="#0F172A" opacity={pulse} />
          <path d="M268 105h78a22 22 0 0 1 22 22v38a22 22 0 0 1-22 22h-7v25l-30-25h-41a22 22 0 0 1-22-22v-38a22 22 0 0 1 22-22z" fill="#FACC15" stroke="#0F172A" strokeWidth="6" />
          <path d="M288 144h55" stroke="#0F172A" strokeWidth="7" strokeLinecap="round" />
        </>
      ) : sceneId === 7 || sceneId === 15 ? (
        <>
          <path d="M102 126L170 79l87 19 75 55-84 34-80-21z" fill="none" stroke="rgba(255,255,255,0.64)" strokeWidth="6" />
          <path d="M170 79l78 108M257 98l-9 89M102 126l121 40" fill="none" stroke="rgba(255,255,255,0.42)" strokeWidth="4" />
          {[
            [102, 126], [170, 79], [257, 98], [332, 153], [248, 187], [168, 166],
          ].map(([cx, cy], index) => (
            <circle
              key={index}
              cx={cx}
              cy={cy}
              r={index === Math.floor((frame / 8) % 6) ? 17 : 12}
              fill={index === Math.floor((frame / 8) % 6) ? '#FACC15' : accent}
              stroke="#0F172A"
              strokeWidth="5"
            />
          ))}
          <path d="M184 126h49" stroke="#FFFFFF" strokeWidth="6" strokeLinecap="round" markerEnd="url(#arrow)" />
          <defs>
            <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
              <path d="M0 0L6 3L0 6" fill="none" stroke="#FFFFFF" strokeWidth="2" />
            </marker>
          </defs>
        </>
      ) : sceneId === 1 ? (
        <>
          <path d="M112 180V112l22-22 20 18 20-30 20 18 18-25 20 20v91" fill="none" stroke="#FFFFFF" strokeWidth="14" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M102 183h156" stroke="#0F172A" strokeWidth="16" strokeLinecap="round" />
          <circle cx="236" cy="58" r="30" fill="#EF4444" opacity={0.45 + progress * 0.4} />
          <path d="M222 44l28 28m0-28-28 28" stroke="#FFFFFF" strokeWidth="8" strokeLinecap="round" />
          <path d="M282 88h66m-22-20 22 20-22 20" fill="none" stroke={accent} strokeWidth="9" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M292 132h48" stroke="#FFFFFF" strokeWidth="5" strokeDasharray="8 8" opacity={pulse} />
        </>
      ) : sceneId === 4 ? (
        <>
          <path d="M94 154h252" stroke="#FFFFFF" strokeWidth="8" strokeLinecap="round" />
          <circle cx="130" cy="154" r="20" fill="#FACC15" stroke="#0F172A" strokeWidth="5" />
          <circle cx="310" cy="154" r="20" fill={accent} stroke="#0F172A" strokeWidth="5" />
          <path d="M129 111c-22-7-28-30-13-41 13-9 32 0 34 15 3 19-9 27-21 26zm179 0c-22-7-28-30-13-41 13-9 32 0 34 15 3 19-9 27-21 26z" fill="rgba(255,255,255,0.82)" stroke="#0F172A" strokeWidth="5" />
          <path d="M220 68v48m-22-24h44" stroke="#FACC15" strokeWidth="8" strokeLinecap="round" />
          <text x="130" y="207" fill="#FFFFFF" fontSize="18" fontWeight="800" textAnchor="middle">ARISTOTELES</text>
          <text x="310" y="207" fill="#FFFFFF" fontSize="18" fontWeight="800" textAnchor="middle">DARWIN</text>
          <path d={`M130 154H${130 + progress * 180}`} stroke="#FACC15" strokeWidth="7" strokeLinecap="round" />
        </>
      ) : sceneId === 14 ? (
        <>
          <circle cx="220" cy="124" r="92" fill="rgba(15,23,42,0.45)" stroke="rgba(255,255,255,0.62)" strokeWidth="4" />
          <circle cx="220" cy="124" r="58" fill="none" stroke="rgba(255,255,255,0.42)" strokeWidth="4" />
          <path d="M220 32v184M128 124h184M155 59l130 130m0-130L155 189" stroke="rgba(255,255,255,0.32)" strokeWidth="3" />
          <path d={`M220 124L${220 + Math.cos(frame / 10) * 70} ${124 + Math.sin(frame / 10) * 70}`} stroke="#FACC15" strokeWidth="8" strokeLinecap="round" />
          <circle cx={220 + Math.cos(frame / 10) * 70} cy={124 + Math.sin(frame / 10) * 70} r="12" fill={accent} stroke="#0F172A" strokeWidth="4" />
          <path d="M305 58l26 26m0-26-26 26" stroke="#FACC15" strokeWidth="7" strokeLinecap="round" />
        </>
      ) : sceneId === 16 ? (
        <>
          <path d="M105 54h230a28 28 0 0 1 28 28v91a28 28 0 0 1-28 28H210l-64 32v-32h-41a28 28 0 0 1-28-28V82a28 28 0 0 1 28-28z" fill="#FACC15" stroke="#0F172A" strokeWidth="7" />
          <text x="220" y="147" fill="#0F172A" fontSize="84" fontWeight="900" textAnchor="middle">?</text>
          <circle cx="332" cy="54" r="19" fill={accent} stroke="#0F172A" strokeWidth="5" opacity={pulse} />
          <path d="M82 34l13 13m0-13L82 47" stroke="#FFFFFF" strokeWidth="6" strokeLinecap="round" />
        </>
      ) : sceneId === 11 || sceneId === 12 ? (
        <>
          <circle cx="220" cy="122" r="76" fill="rgba(255,255,255,0.12)" stroke="#FFFFFF" strokeWidth="5" />
          <circle cx="220" cy="122" r={34 + Math.sin(frame / 8) * 5} fill={accent} opacity={pulse} stroke="#0F172A" strokeWidth="5" />
          <path d="M94 122h43m-22-22v44M303 122h43m-22-22v44" stroke="#FACC15" strokeWidth="7" strokeLinecap="round" />
          <path d="M220 34v25m-62-4 14 21m96-21-14 21" stroke="#FFFFFF" strokeWidth="5" strokeLinecap="round" />
        </>
      ) : (
        <>
          <circle cx="220" cy="122" r="82" fill="rgba(15,23,42,0.5)" stroke={accent} strokeWidth="8" />
          <circle cx="220" cy="122" r={48 + Math.sin(frame / 10) * 7} fill="rgba(250,204,21,0.78)" stroke="#0F172A" strokeWidth="6" />
          <path d="M172 122h96m-48-48v96" stroke="#FFFFFF" strokeWidth="6" strokeLinecap="round" opacity={pulse} />
        </>
      )}
    </svg>
  );
};

const StageIllustration: React.FC<{
  scene: Scene;
  accent: string;
  blueprint?: StoryboardScene;
}> = ({ scene, accent, blueprint }) => {
  const frame = useCurrentFrame();
  const art = sceneArt[scene.scene_id] ?? sceneArt[15];
  const isComparison = scene.scene_id === 6 || scene.scene_id === 13;
  const isCta = scene.scene_role === 'audience_cta';
  const isCloseup = blueprint?.layout_template?.includes('closeup') ?? false;
  const isSplit = blueprint?.layout_template?.includes('split') ?? false;
  const width = isCta ? 620 : isCloseup ? 630 : isSplit ? 600 : 570;

  return (
    <div
      style={{
        position: 'absolute',
        top: isCta ? 830 : isCloseup ? 760 : isSplit ? 805 : 790,
        left: 112,
        width,
        minHeight: isCta ? 420 : 470,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'center',
        alignItems: isCta ? 'center' : 'flex-start',
        padding: isCta ? '32px 38px' : '12px 0',
        borderRadius: isCta ? 38 : 0,
        background: isCta
          ? 'linear-gradient(145deg, rgba(255,255,255,0.96), rgba(241,245,249,0.9))'
          : 'transparent',
        border: isCta ? `6px solid ${COLORS.ink}` : 'none',
        boxShadow: isCta ? '16px 20px 0 rgba(15, 23, 42, 0.32)' : 'none',
        transform: 'perspective(1200px) rotateY(-5deg) rotateX(2deg)',
      }}
    >
      {isComparison ? (
        <EvidenceVisual
          sceneId={scene.scene_id}
          accent={accent}
          frame={frame}
          layoutTemplate={blueprint?.layout_template}
        />
      ) : (
        <>
          <EvidenceVisual
            sceneId={scene.scene_id}
            accent={accent}
            frame={frame}
            layoutTemplate={blueprint?.layout_template}
          />
          <div style={{ color: COLORS.white, fontSize: 31, fontWeight: 1000, lineHeight: 1.1, textShadow: `3px 4px 0 ${COLORS.ink}` }}>
            {art.label}
          </div>
          <div style={{ marginTop: 12, color: COLORS.white, fontSize: 24, fontWeight: 700, textShadow: `2px 3px 0 ${COLORS.ink}` }}>
            {scene.scene_id === 10 ? sceneArt[10].detail : art.detail}
          </div>
        </>
      )}
      {isCta && (
        <div
          style={{
            marginTop: 28,
            maxWidth: 580,
            padding: '14px 24px',
            borderRadius: 18,
            backgroundColor: COLORS.yellow,
            border: `4px solid ${COLORS.ink}`,
            color: COLORS.ink,
            fontSize: 25,
            fontWeight: 900,
            textAlign: 'center',
          }}
        >
          TOPIK TUBUH APA LAGI?
        </div>
      )}
    </div>
  );
};

const SceneStage: React.FC<{ scene: Scene; blueprint?: StoryboardScene }> = ({
  scene,
  blueprint,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const stage = stages[(scene.scene_id - 1) % stages.length];
  const art = sceneArt[scene.scene_id] ?? sceneArt[15];
  const intro = scene.scene_role === 'cio_intro';
  const stampDelay = blueprint?.animation_preset.stagger_delays?.stamp ?? 14;
  const propDelay = blueprint?.animation_preset.stagger_delays?.props ?? 4;
  const stampPop = spring({ frame: Math.max(0, frame - stampDelay), fps, config: { damping: 11, stiffness: 170, mass: 0.72 } });
  const camera = interpolate(frame, [0, scene.duration_frames], [1, 1.045], {
    extrapolateRight: 'clamp',
  });
  const cameraProgress = interpolate(frame, [0, scene.duration_frames], [0, 1], {
    extrapolateRight: 'clamp',
  });
  const shakeAt = blueprint?.animation_preset.camera_shake_frame;
  const shakeTime = shakeAt === null || shakeAt === undefined ? 0 : Math.max(0, frame - shakeAt);
  const shake = shakeAt === null || shakeAt === undefined
    ? 0
    : Math.sin(shakeTime * 2.2) * Math.exp(-shakeTime * 0.012) * 7;
  const pan = blueprint?.animation_preset.camera_motion === 'gentle_pan_left'
    ? -18 * cameraProgress
    : blueprint?.animation_preset.camera_motion === 'gentle_pan_right'
      ? 18 * cameraProgress
      : Math.sin(cameraProgress * Math.PI) * 8;

  return (
    <AbsoluteFill style={{ overflow: 'hidden', backgroundColor: '#0F172A' }}>
      <AbsoluteFill
        style={{
          overflow: 'hidden',
          transform: `scale(${camera}) translate3d(${pan + shake}px, 0, 0)`,
          transformOrigin: 'center center',
        }}
      >
        <div
          style={{
            position: 'absolute',
            inset: -130,
            background: stage.wall,
            transform: `translate3d(${Math.sin(frame / 70) * 10}px, 0, 0)`,
          }}
        />
        <div
          style={{
            position: 'absolute',
            left: -100,
            right: -100,
            bottom: -25,
            height: 750,
            backgroundColor: stage.floor,
            borderTop: `7px solid ${COLORS.ink}`,
            backgroundImage:
              'repeating-linear-gradient(90deg, transparent 0 145px, rgba(15,23,42,0.12) 146px 149px)',
            transform: 'perspective(1000px) rotateX(17deg)',
            transformOrigin: 'bottom center',
          }}
        />
        <div
          style={{
            position: 'absolute',
            left: -90,
            right: -90,
            bottom: 540,
            height: 120,
            borderRadius: '50%',
            background: 'rgba(15, 23, 42, 0.14)',
            transform: 'scaleX(1.15)',
          }}
        />
        <div
          style={{
            position: 'absolute',
            top: 460,
            left: -220,
            width: 580,
            height: 580,
            borderRadius: '50%',
            border: '3px solid rgba(255,255,255,0.25)',
            transform: `translateX(${Math.sin((frame + propDelay) / 35) * 16}px)`,
          }}
        />
        <div
          style={{
            position: 'absolute',
            top: 550,
            right: -190,
            width: 460,
            height: 460,
            borderRadius: '50%',
            border: '3px solid rgba(255,255,255,0.2)',
          }}
        />

        {!intro && (
          <>
            <div
              style={{
                position: 'absolute',
                top: 540,
                left: 100,
                maxWidth: 800,
                padding: '16px 26px 18px',
                backgroundColor: scene.scene_id === 13 ? '#F472B6' : scene.scene_id === 16 ? '#34D399' : COLORS.yellow,
                border: `5px solid ${COLORS.ink}`,
                boxShadow: '0 12px 0 rgba(15,23,42,0.8)',
                transform: `rotate(-2.5deg) scale(${interpolate(stampPop, [0, 1], [0.82, 1])})`,
                opacity: stampPop,
                zIndex: 4,
                color: COLORS.ink,
                fontFamily: "'Plus Jakarta Sans', sans-serif",
                fontSize: scene.on_screen_headline.length > 23 ? 34 : 43,
                fontWeight: 1000,
                lineHeight: 1.08,
              }}
            >
              {blueprint?.elements.important_stamp || scene.on_screen_headline}
            </div>
            <div
              style={{
                position: 'absolute',
                top: 660,
                left: 118,
                maxWidth: 700,
                padding: '9px 16px',
                borderRadius: 13,
                backgroundColor: 'rgba(15,23,42,0.88)',
                border: `2px solid ${COLORS.white}`,
                color: COLORS.white,
                fontFamily: "'Inter', sans-serif",
                fontSize: 21,
                fontWeight: 800,
                zIndex: 4,
              }}
            >
              {blueprint?.elements.callout_value
                ? `${scene.on_screen_subtext}  •  ${blueprint.elements.callout_value}`
                : scene.on_screen_subtext}
            </div>
            <StageIllustration scene={scene} accent={art.accent} blueprint={blueprint} />
            {scene.scene_role === 'hook' || scene.scene_role === 'audience_cta' || scene.scene_id % 3 !== 0 ? (
              <Img
                src={staticFile(
                  scene.scene_role === 'hook'
                    ? 'mascot/zulfi_kaget.png'
                    : scene.scene_role === 'audience_cta'
                      ? 'mascot/zulfi_senyum.png'
                      : blueprint?.mascot_overlay.asset_file || 'mascot/zulfi_mikir.png',
                )}
                style={{
                  position: 'absolute',
                  right: 42,
                  bottom: 430,
                  width: scene.scene_role === 'audience_cta' ? 390 : 360,
                  height: 480,
                  objectFit: 'contain',
                  boxShadow: '8px 12px 0 rgba(15,23,42,0.26)',
                  transform: `translateY(${Math.sin(frame / 11) * 5}px)`,
                  zIndex: 5,
                }}
              />
            ) : null}
          </>
        )}

        <ContextBadge text={blueprint?.context_badge_text || `0${scene.scene_id} • SAINS TUBUH`} />
        {intro ? (
          <ZulfiIntroScene
            durationFrames={scene.duration_frames}
            layoutMode="full_stage"
            mascotAsset="mascot/zulfi_mikir.png"
            titleText={scene.on_screen_headline}
            subtitleText={scene.on_screen_subtext}
            primaryAccent={art.accent}
          />
        ) : (
          <ZulfiWatermark
            badgePosition="top_right"
            primaryAccent={art.accent}
            secondaryAccent={COLORS.yellow}
            showBadge
            showGhost
          />
        )}
      </AbsoluteFill>
      <LiveCaptions scene={scene} />
    </AbsoluteFill>
  );
};

export const MainVideo: React.FC = () => (
  <AbsoluteFill style={{ backgroundColor: '#0F172A' }}>
    <Audio src={staticFile('voiceover.mp3')} />
    <style>
      {`@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;800;900&family=Plus+Jakarta+Sans:wght@400;600;700;800;900&display=swap');`}
    </style>
    {SCENES.map((scene) => {
      const blueprint = STORYBOARD.find((item) => item.scene_id === scene.scene_id);
      const events =
        SFX_BY_SCENE.find((entry) => entry.scene_id === scene.scene_id)?.events ?? [];

      return (
        <Sequence
          key={scene.scene_id}
          from={scene.start_frame}
          durationInFrames={scene.duration_frames}
          name={`Scene ${scene.scene_id}: ${scene.scene_role}`}
        >
          <SceneStage scene={scene} blueprint={blueprint} />
          {events
            .filter(
              (event) =>
                event.offset_frame >= 0 &&
                event.offset_frame < scene.duration_frames,
            )
            .map((event, index) => (
              <Sequence
                key={`${scene.scene_id}-${index}`}
                from={event.offset_frame}
                durationInFrames={Math.max(1, scene.duration_frames - event.offset_frame)}
                name={`${event.sfx_file} scene ${scene.scene_id}`}
              >
                <Audio src={staticFile(event.sfx_file)} volume={event.volume} />
              </Sequence>
            ))}
        </Sequence>
      );
    })}
  </AbsoluteFill>
);
