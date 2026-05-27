/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: '#0a0a0c',
        surface: 'rgba(20, 20, 25, 0.4)',
        surfaceLight: 'rgba(255, 255, 255, 0.03)',
        primary: '#22d3ee', // Neon Cyan
        primaryGlow: 'rgba(34, 211, 238, 0.3)',
        severe: '#ef4444', // Neon Red
        severeMedium: '#f59e0b', // Neon Amber
        severeGlow: 'rgba(239, 68, 68, 0.35)',
        textPrimary: '#ffffff',
        textSecondary: '#a1a1aa',
        borderGlass: 'rgba(255, 255, 255, 0.08)',
        borderGlassGlow: 'rgba(255, 255, 255, 0.15)',
      },
      fontFamily: {
        cairo: ['Cairo', 'sans-serif'],
        sans: ['Outfit', 'Inter', 'sans-serif'],
      },
      boxShadow: {
        cyber: '0 0 15px rgba(34, 211, 238, 0.2)',
        cyberSevere: '0 0 15px rgba(239, 68, 68, 0.25)',
      }
    },
  },
  plugins: [],
}
