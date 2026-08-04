/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        pcb: {
          bg: '#0B1117',
          sidebar: '#0E171E',
          panel: '#131D25',
          'panel-secondary': '#18242D',
          border: '#26343E',
          text: '#F1F5F7',
          'text-secondary': '#9EABB5',
          green: '#35C76F',
          red: '#EF4444',
          yellow: '#F5B82E',
          blue: '#2F8FFF',
          cyan: '#26C6DA',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
