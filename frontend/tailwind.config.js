/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: { navy: '#0b2e59', blueaccent: '#1d64a8' },
      boxShadow: { panel: '0 6px 24px rgba(15, 35, 60, 0.08)' }
    }
  },
  plugins: []
}
