/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        primary:          '#0A0A0A',
        'surface':        '#FFFFFF',
        'surface-1':      '#F7F7F7',
        'surface-2':      '#EFEFEF',
        'border':         '#E8E8E8',
        'border-strong':  '#C0C0C0',
        'text-primary':   '#0A0A0A',
        'text-secondary': '#6B6B6B',
        'text-muted':     '#A0A0A0',
        // Legacy aliases so existing component classes keep working
        'amex-blue':  '#0A0A0A',
        'amex-dark':  '#000000',
        'amex-light': '#6B6B6B',
        'bg-main':    '#FFFFFF',
        'surface-r':  '#F0F0F0',
        'text-sec':   '#6B6B6B',
      },
      keyframes: {
        fadeUp: {
          '0%':   { opacity: '0', transform: 'translateY(20px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideDown: {
          '0%':   { opacity: '0', transform: 'translateY(-8px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        slideRight: {
          '0%':   { opacity: '0', transform: 'translateX(24px)' },
          '100%': { opacity: '1', transform: 'translateX(0)' },
        },
        pulseDot: {
          '0%, 100%': { opacity: '1' },
          '50%':      { opacity: '0.3' },
        },
        bannerIn: {
          '0%':   { opacity: '0', transform: 'translateY(-100%)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
      animation: {
        'fade-up':    'fadeUp 0.5s ease-out forwards',
        'slide-down': 'slideDown 0.25s ease-out',
        'slide-right':'slideRight 0.3s ease-out',
        'pulse-dot':  'pulseDot 1.4s ease-in-out infinite',
        'banner-in':  'bannerIn 0.35s ease-out',
      },
    },
  },
  plugins: [],
}
