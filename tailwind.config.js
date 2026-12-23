/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#DEE5EE',
          900: '#E8EDF3', // Main background
          850: '#C9D5E2', // Sidebar (slightly darker muted blue-grey)
          800: '#DFEAf3'.replace('EAf', 'EAF').replace('#DFEAF3', '#DCE5EE'), // Subtle inner surface
          750: '#D6E0EA', // Cards and content surfaces
          700: '#C3D0DD', // Hover / nested chip surface
          600: '#B0C0D1', // Subtle active border/fill
        },
        brand: {
          purple: '#526E88',   // Primary muted-blue action accent
          violet: '#435D75',   // Slightly deeper muted blue (primary button)
          lavender: '#2E4963', // Strong readable muted-blue accent text
          blue: '#526E88',
          sky: '#3C6487',      // Subtle muted-blue link/chart accent
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 8px 24px rgba(38, 59, 80, 0.12)',
        glow: '0 0 0 1px rgba(82, 110, 136, 0.28), 0 6px 18px rgba(38, 59, 80, 0.10)',
      },
    },
  },
  plugins: [],
};
