/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        gemini: {
          bg: "#131314",
          surface: "#1E1F20",
          elevated: "#282A2C",
          hover: "#333537",
          border: "#3C4043",
          accent: "#8AB4F8",
          accentHover: "#A8C7FA",
          purple: "#C58AF9",
          text: "#E3E3E3",
          muted: "#9AA0A6",
          code: "#111214",
          userBubble: "#2B2D30",
          success: "#81C995",
          warn: "#FDD663",
          danger: "#F28B82",
        },
      },
      fontFamily: {
        sans: ['"Inter"', '"Segoe UI"', "system-ui", "-apple-system", "sans-serif"],
        mono: ['"JetBrains Mono"', '"Cascadia Code"', '"Fira Code"', "monospace"],
      },
    },
  },
  plugins: [],
};
