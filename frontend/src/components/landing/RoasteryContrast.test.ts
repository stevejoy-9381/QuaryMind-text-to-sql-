import { describe, it, expect } from 'vitest';

/** Calculate luminance from sRGB channel value. */
function sRgbLuminance(c: number): number {
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

/** Compute relative luminance from RGB channels. */
function relativeLuminance(r: number, g: number, b: number): number {
  return (
    0.2126 * sRgbLuminance(r / 255) +
    0.7152 * sRgbLuminance(g / 255) +
    0.0722 * sRgbLuminance(b / 255)
  );
}

/** Compute contrast ratio between two RGB tuples. */
function contrastRatio(
  rgb1: [number, number, number],
  rgb2: [number, number, number]
): number {
  const l1 = relativeLuminance(...rgb1);
  const l2 = relativeLuminance(...rgb2);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

describe('Roastery Palette Contrast Verification (WCAG AA >= 4.5:1)', () => {
  const espresso: [number, number, number] = [44, 24, 16];
  const roast: [number, number, number] = [74, 44, 42];
  const cream: [number, number, number] = [245, 240, 230];
  const oat: [number, number, number] = [232, 220, 196];

  it('espresso on cream is at least 4.5:1', () => {
    const ratio = contrastRatio(espresso, cream);
    expect(ratio).toBeGreaterThanOrEqual(4.5);
    expect(ratio).toBeCloseTo(14.85, 1);
  });

  it('roast on cream is at least 4.5:1', () => {
    const ratio = contrastRatio(roast, cream);
    expect(ratio).toBeGreaterThanOrEqual(4.5);
    expect(ratio).toBeCloseTo(10.97, 1);
  });

  it('cream on espresso is at least 4.5:1', () => {
    const ratio = contrastRatio(cream, espresso);
    expect(ratio).toBeGreaterThanOrEqual(4.5);
    expect(ratio).toBeCloseTo(14.85, 1);
  });

  it('oat on espresso is at least 4.5:1', () => {
    const ratio = contrastRatio(oat, espresso);
    expect(ratio).toBeGreaterThanOrEqual(4.5);
    expect(ratio).toBeCloseTo(12.42, 1);
  });
});
