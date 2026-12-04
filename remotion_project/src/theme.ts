import designSystemRaw from './designSystem.json';

export const POSITIVE_COLOR = '#22C55E';

export interface XentraPalette {
  background: string;
  surface: string;
  primary_accent: string;
  secondary_accent: string;
  stamp_red: string;
  ink_dark: string;
  text_primary: string;
  text_muted: string;
}

export type SemanticTone = 'danger' | 'info' | 'positive' | 'neutral';

export const DEFAULT_PALETTE: XentraPalette = {
  background: '#0B1120',
  surface: '#1E293B',
  primary_accent: '#38BDF8',
  secondary_accent: '#FACC15',
  stamp_red: '#EF4444',
  ink_dark: '#0F172A',
  text_primary: '#FFFFFF',
  text_muted: '#CBD5E1',
};

interface DesignSystemShape {
  palette?: Partial<Record<keyof XentraPalette, unknown>>;
  design_system?: {
    palette?: Partial<Record<keyof XentraPalette, unknown>>;
  };
}

const isValidHexColor = (value: unknown): value is string =>
  typeof value === 'string' &&
  /^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/.test(value.trim());

const expandHex = (hex: string): string => {
  const cleaned = hex.trim();
  if (cleaned.length === 4) {
    return (
      '#' +
      cleaned
        .slice(1)
        .split('')
        .map((ch) => ch + ch)
        .join('')
    );
  }
  return cleaned;
};

export const hexToRgba = (hex: string, alpha: number): string => {
  const clamped = Math.max(0, Math.min(1, alpha));
  if (!isValidHexColor(hex)) {
    return `rgba(56, 189, 248, ${clamped})`;
  }
  const full = expandHex(hex).slice(1);
  const r = Number.parseInt(full.slice(0, 2), 16);
  const g = Number.parseInt(full.slice(2, 4), 16);
  const b = Number.parseInt(full.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${clamped})`;
};

export const getContrastTextColor = (
  bgHex: string,
  darkText = '#0F172A',
  lightText = '#FFFFFF',
): string => {
  if (!isValidHexColor(bgHex)) {
    return darkText;
  }
  const full = expandHex(bgHex).slice(1);
  const toLinear = (channel: number): number => {
    const s = channel / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  const r = toLinear(Number.parseInt(full.slice(0, 2), 16));
  const g = toLinear(Number.parseInt(full.slice(2, 4), 16));
  const b = toLinear(Number.parseInt(full.slice(4, 6), 16));
  const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return luminance > 0.34 ? darkText : lightText;
};

const pickColor = (candidate: unknown, fallback: string): string =>
  isValidHexColor(candidate) ? candidate.trim() : fallback;

export const getTheme = () => {
  const root = (designSystemRaw ?? {}) as DesignSystemShape;
  const rawPalette = root?.design_system?.palette ?? root?.palette ?? {};

  const palette: XentraPalette = {
    background: pickColor(rawPalette?.background, DEFAULT_PALETTE.background),
    surface: pickColor(rawPalette?.surface, DEFAULT_PALETTE.surface),
    primary_accent: pickColor(
      rawPalette?.primary_accent,
      DEFAULT_PALETTE.primary_accent,
    ),
    secondary_accent: pickColor(
      rawPalette?.secondary_accent,
      DEFAULT_PALETTE.secondary_accent,
    ),
    stamp_red: pickColor(rawPalette?.stamp_red, DEFAULT_PALETTE.stamp_red),
    ink_dark: pickColor(rawPalette?.ink_dark, DEFAULT_PALETTE.ink_dark),
    text_primary: pickColor(
      rawPalette?.text_primary,
      DEFAULT_PALETTE.text_primary,
    ),
    text_muted: pickColor(rawPalette?.text_muted, DEFAULT_PALETTE.text_muted),
  };

  return {
    palette,
    positiveColor: POSITIVE_COLOR,
  };
};

export const normalizeTone = (tone: unknown): SemanticTone => {
  if (
    tone === 'danger' ||
    tone === 'info' ||
    tone === 'positive' ||
    tone === 'neutral'
  ) {
    return tone;
  }
  return 'neutral';
};

export const getToneColor = (
  tone: unknown,
  palette: XentraPalette = getTheme().palette,
): string => {
  switch (normalizeTone(tone)) {
    case 'danger':
      return palette.stamp_red;
    case 'info':
      return palette.primary_accent;
    case 'positive':
      return POSITIVE_COLOR;
    case 'neutral':
    default:
      return palette.secondary_accent;
  }
};
