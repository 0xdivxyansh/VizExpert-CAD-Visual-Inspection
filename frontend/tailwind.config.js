/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        app: {
          bg: '#F4F6F8',
          surface: '#FFFFFF',
          nav: '#152330',
          primary: '#245B78',
          'primary-hover': '#1C4860',
          text: '#172532',
          muted: '#64748B',
          border: '#DCE3E9',
          present: '#15803D',
          missing: '#DC2626',
          review: '#B7791F',
        },
      },
      fontFamily: {
        sans: ['Inter', 'IBM Plex Sans', 'Segoe UI', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Cascadia Code', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
};
