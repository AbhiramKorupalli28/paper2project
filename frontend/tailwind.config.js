/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Space Grotesk"', 'Inter', 'system-ui', 'sans-serif'],
        serif: ['"Instrument Serif"', 'Georgia', 'serif'],
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      colors: {
        paper: {
          50: '#fcfbf9',
          100: '#f8f7f4',
          200: '#efede8',
          300: '#e2dfd7',
        },
        ink: {
          900: '#141413',
          700: '#373632',
          500: '#64625b',
          400: '#8a8880',
        },
        brand: {
          DEFAULT: '#b44a2f',
          hover: '#993d25',
          soft: '#f6ebe7',
          forest: '#1f4e3d',
          forestSoft: '#e9f0ec',
        },
      },
    },
  },
  plugins: [],
}
