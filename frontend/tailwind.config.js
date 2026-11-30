/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        leaf: { 50: '#f1f8ee', 100: '#dcefd3', 200: '#b9dfa8', 300: '#8fc977', 400: '#68b04d', 500: '#4a9433', 600: '#3a7727', 700: '#2f5e22', 800: '#284b1f', 900: '#223f1c' },
        soil: { 50: '#faf6f1', 100: '#f1e8dc', 200: '#e2cfb6', 300: '#cfb08a', 400: '#b98e62', 500: '#a47448', 600: '#8a5d3b', 700: '#6f4a32', 800: '#5c3e2d', 900: '#4d3528' },
        harvest: { 400: '#f5b83d', 500: '#e9a21b', 600: '#c98412' },
      },
      fontSize: { base: ['1.0625rem', '1.6rem'] },
    },
  },
  plugins: [],
}
