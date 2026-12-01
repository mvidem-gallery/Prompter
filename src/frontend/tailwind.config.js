/** @type {import('tailwindcss').Config} */
// `gemini-*` colors resolve to CSS variables defined in src/index.css
// (:root[data-theme="dark"] / :root[data-theme="light"]), so every component themes automatically.
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        gemini: {
          bg: "rgb(var(--gemini-bg) / <alpha-value>)",
          surface: "rgb(var(--gemini-surface) / <alpha-value>)",
          elevated: "rgb(var(--gemini-elevated) / <alpha-value>)",
          hover: "rgb(var(--gemini-hover) / <alpha-value>)",
          border: "rgb(var(--gemini-border) / <alpha-value>)",
          accent: "rgb(var(--gemini-accent) / <alpha-value>)",
          accentHover: "rgb(var(--gemini-accent-hover) / <alpha-value>)",
          purple: "rgb(var(--gemini-purple) / <alpha-value>)",
          text: "rgb(var(--gemini-text) / <alpha-value>)",
          muted: "rgb(var(--gemini-muted) / <alpha-value>)",
          code: "rgb(var(--gemini-code) / <alpha-value>)",
          userBubble: "rgb(var(--gemini-user-bubble) / <alpha-value>)",
          success: "rgb(var(--gemini-success) / <alpha-value>)",
          warn: "rgb(var(--gemini-warn) / <alpha-value>)",
          danger: "rgb(var(--gemini-danger) / <alpha-value>)",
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
