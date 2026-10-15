import { describe, it, expect } from 'vitest';

/** Calculate luminance from sRGB channel. */
function sRgbLuminance(c: number): number {
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

/** Compute relative luminance from hex code. */
function relativeLuminance(hex: string): number {
  const cleanHex = hex.replace('#', '');
  const r = parseInt(cleanHex.substring(0, 2), 16) / 255;
  const g = parseInt(cleanHex.substring(2, 4), 16) / 255;
  const b = parseInt(cleanHex.substring(4, 6), 16) / 255;
  return 0.2126 * sRgbLuminance(r) + 0.7152 * sRgbLuminance(g) + 0.0722 * sRgbLuminance(b);
}

/** Compute contrast ratio between two hex colors. */
function contrastRatio(hex1: string, hex2: string): number {
  const l1 = relativeLuminance(hex1);
  const l2 = relativeLuminance(hex2);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

describe('Oat Studio Design Tokens WCAG Contrast', () => {
  // WHY: Design system requires body text contrast on oat and on night to be at least 4.5:1
  it('verifies moss-ink on oat exceeds 4.5:1', () => {
    const ratio = contrastRatio('#1D2A23', '#F4EEE2');
    expect(ratio).toBeGreaterThanOrEqual(4.5);
    expect(ratio).toBeCloseTo(12.91, 1);
  });

  it('verifies moss-soft on oat exceeds 4.5:1', () => {
    const ratio = contrastRatio('#5B6B61', '#F4EEE2');
    expect(ratio).toBeGreaterThanOrEqual(4.5);
    expect(ratio).toBeCloseTo(4.88, 1);
  });

  it('verifies night-text on night exceeds 4.5:1', () => {
    const ratio = contrastRatio('#F1ECDF', '#111815');
    expect(ratio).toBeGreaterThanOrEqual(4.5);
    expect(ratio).toBeCloseTo(15.28, 1);
  });

  it('verifies night-soft on night exceeds 4.5:1', () => {
    const ratio = contrastRatio('#A3B0A8', '#111815');
    expect(ratio).toBeGreaterThanOrEqual(4.5);
    expect(ratio).toBeCloseTo(8.01, 1);
  });
});
