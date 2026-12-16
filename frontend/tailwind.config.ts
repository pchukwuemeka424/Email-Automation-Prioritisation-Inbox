import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: "#14181F",
          soft: "#1E2430",
          muted: "#2A3140",
        },
        brand: {
          DEFAULT: "#B8860B",
          soft: "#C9A227",
          faint: "#F6EDD2",
          deep: "#8B6914",
        },
        surface: {
          DEFAULT: "#F3F1EB",
          raised: "#FFFFFF",
          inset: "#E8E4DA",
        },
        background: "#F3F1EB",
        foreground: "#14181F",
        muted: {
          DEFAULT: "#E8E4DA",
          foreground: "#5C6570",
        },
        border: "#E4DFD3",
        card: "#FFFFFF",
        destructive: "#B42318",
        success: "#067647",
        warning: "#B54708",
        accent: {
          purple: "#6941C6",
          red: "#B42318",
        },
      },
      fontFamily: {
        sans: ["var(--font-manrope)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        panel: "0 1px 2px rgba(20, 24, 31, 0.04)",
        soft: "0 10px 28px rgba(20, 24, 31, 0.10)",
        card: "0 1px 2px rgba(20, 24, 31, 0.04)",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.28s ease-out both",
      },
    },
  },
  plugins: [],
};
export default config;
