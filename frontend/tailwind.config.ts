import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  darkMode: ['class', '[data-theme="dark"]'],
  theme: {
    // WHY: Setting colors directly on theme replaces and disables default Tailwind colors
    colors: {
      transparent: 'transparent',
      current: 'currentColor',
      oat: 'var(--color-oat)',
      paper: 'var(--color-paper)',
      'moss-ink': 'var(--color-moss-ink)',
      'moss-soft': 'var(--color-moss-soft)',
      line: 'var(--color-line)',
      lilac: {
        DEFAULT: 'var(--color-lilac)',
        deep: 'var(--color-lilac-deep)',
      },
      peach: 'var(--color-peach)',
      mint: {
        DEFAULT: 'var(--color-mint)',
        deep: 'var(--color-mint-deep)',
      },
      butter: 'var(--color-butter)',
      rose: 'var(--color-rose)',
      flare: 'var(--color-flare)',
      warning: 'var(--color-warning)',
      danger: 'var(--color-danger)',
      night: {
        DEFAULT: '#111815',
        card: '#1A2420',
        line: '#2B3832',
        text: '#F1ECDF',
        soft: '#A3B0A8',
      },
      surface: 'var(--color-surface)',
      'surface-soft': 'var(--color-surface-soft)',
      border: 'var(--color-border)',
      text: 'var(--color-text)',
      'text-muted': 'var(--color-text-muted)',
    },
    fontFamily: {
      display: ['"Instrument Serif"', 'serif'],
      heading: ['"Instrument Serif"', 'serif'],
      sans: ['"DM Sans"', 'sans-serif'],
      mono: ['"JetBrains Mono"', 'monospace'],
    },
    fontSize: {
      xs: ['12px', { lineHeight: '1.55' }],
      sm: ['14px', { lineHeight: '1.55' }],
      base: ['16px', { lineHeight: '1.55' }],
      lg: ['18px', { lineHeight: '1.55' }],
      xl: ['22px', { lineHeight: '1.2' }],
      '2xl': ['28px', { lineHeight: '1.15' }],
      '3xl': ['40px', { lineHeight: '1.05' }],
      '4xl': ['56px', { lineHeight: '1.05' }],
      '5xl': ['72px', { lineHeight: '1.05' }],
    },
    borderRadius: {
      none: '0',
      sm: '8px',
      input: '14px',
      card: '24px',
      hero: '36px',
      pill: '9999px',
      full: '9999px',
    },
    boxShadow: {
      none: 'none',
      soft: 'var(--shadow-warm-soft)',
    },
    extend: {
      maxWidth: {
        content: '1200px',
      },
      transitionDuration: {
        fast: '180ms',
        panel: '420ms',
      },
      transitionTimingFunction: {
        smooth: 'cubic-bezier(0, 0, 0.2, 1)',
      },
    },
  },
  plugins: [],
};

export default config;
