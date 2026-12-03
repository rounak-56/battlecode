/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        dungeon: {
          950: "#08090c",
          900: "#0d0f14",
          850: "#12151c",
          800: "#181c25",
          700: "#232936",
          600: "#333c4d",
        },
        parchment: {
          DEFAULT: "#d9c9a3",
          dim: "#a99a78",
          bright: "#f0e4c3",
        },
        blood: "#b6403c",
        ember: "#e0a84f",
        verdant: "#4fbf8b",
        arcane: "#9b6fe0",
      },
      fontFamily: {
        display: ["Silkscreen", "ui-monospace", "monospace"],
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        panel: "0 20px 60px rgba(0,0,0,.55), inset 0 1px 0 rgba(255,255,255,.04)",
        glow: "0 0 24px rgba(224,168,79,.25)",
      },
    },
  },
  plugins: [],
};
