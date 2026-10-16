import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  darkMode: ['class', '[data-theme="dark"]'],
  theme: {
    // WHY: Setting colors directly eliminates default Tailwind palette (blue, slate, gray, etc.)
    colors: {
      transparent: 'transparent',
      current: 'currentColor',
      // Roastery Palette (Alpha-aware RGB format)
      espresso: 'rgb(44 24 16 / <alpha-value>)',
      roast:    'rgb(74 44 42 / <alpha-value>)',
      latte:    'rgb(111 78 55 / <alpha-value>)',
      cream:    'rgb(245 240 230 / <alpha-value>)',
      oat:      'rgb(232 220 196 / <alpha-value>)',
      biscuit:  'rgb(217 195 176 / <alpha-value>)',
      caramel:  'rgb(200 125 85 / <alpha-value>)',

      // Oat Studio design system tokens preserved for /styleguide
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
      butter: {
        DEFAULT: 'var(--color-butter)',
        dark: 'var(--color-butter-dark)',
      },
      'butter-dark': 'var(--color-butter-dark)',
      rose: {
        DEFAULT: 'var(--color-rose)',
        dark: 'var(--color-rose-dark)',
      },
      'rose-dark': 'var(--color-rose-dark)',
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
    extend: {
      fontFamily: {
        serif: ['"Playfair Display"', 'Georgia', 'serif'],
        sans: ['"Plus Jakarta Sans"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
        heading: ['"Playfair Display"', 'Georgia', 'serif'],
        body: ['"Plus Jakarta Sans"', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        'warm': '0 20px 40px -15px rgba(44, 24, 16, 0.12)',
        'warm-lg': '0 25px 50px -12px rgba(44, 24, 16, 0.22)',
        'soft': 'var(--shadow-warm-soft)',
      },
      maxWidth: {
        content: '1200px',
      },
      borderRadius: {
        'xl': '16px',
        '2xl': '20px',
        '3xl': '24px',
      },
      transitionDuration: {
        fast: '180ms',
        panel: '420ms',
      },
    },
  },
  plugins: [],
};

export default config;
