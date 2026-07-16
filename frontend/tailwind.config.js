/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: '#04060f',
        panel: 'rgba(13, 17, 30, 0.75)',
        accent: {
          cyan: '#38bdf8',
          purple: '#818cf8',
          emerald: '#34d399',
          rose: '#f43f5e',
          amber: '#fbbf24',
        }
      }
    },
  },
  plugins: [],
}
