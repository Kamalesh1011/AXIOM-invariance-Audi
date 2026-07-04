/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        axiom: {
          bg: '#0b1020',
          panel: '#121a2f',
          border: '#1f2a44',
          accent: '#6366f1',
          ok: '#22c55e',
          warn: '#facc15',
          bad: '#f97316',
          crit: '#dc2626',
        },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
    },
  },
  plugins: [],
}
