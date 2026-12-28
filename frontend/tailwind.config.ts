import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "rgb(var(--bg-canvas) / <alpha-value>)",
        surface: "rgb(var(--bg-surface) / <alpha-value>)",
        "surface-muted": "rgb(var(--bg-surface-muted) / <alpha-value>)",
        ink: "rgb(var(--text-primary) / <alpha-value>)",
        "ink-muted": "rgb(var(--text-secondary) / <alpha-value>)",
        line: "rgb(var(--border-subtle) / <alpha-value>)",
        brand: {
          DEFAULT: "rgb(var(--brand-primary) / <alpha-value>)",
          navy: "rgb(var(--brand-navy) / <alpha-value>)",
          foreground: "rgb(var(--brand-foreground) / <alpha-value>)",
        },
        bull: "rgb(var(--accent-bull) / <alpha-value>)",
        bear: "rgb(var(--accent-bear) / <alpha-value>)",
        info: "rgb(var(--accent-info) / <alpha-value>)",
        warning: "rgb(var(--accent-warning) / <alpha-value>)",
      },
      fontFamily: {
        sans: [
          "Inter",
          "system-ui",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "Roboto",
          "sans-serif",
        ],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
