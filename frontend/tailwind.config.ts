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
          faint: "#F5E8C0",
          deep: "#8B6914",
        },
        surface: {
          DEFAULT: "#F4F2EC",
          raised: "#FFFFFF",
          inset: "#EBE8E0",
        },
        background: "#F4F2EC",
        foreground: "#14181F",
        muted: {
          DEFAULT: "#EBE8E0",
          foreground: "#6B7280",
        },
        border: "#E5E1D6",
        card: "#FFFFFF",
        destructive: "#DC2626",
        success: "#16A34A",
        warning: "#EA580C",
        accent: {
          purple: "#7C3AED",
          red: "#EF4444",
        },
      },
      fontFamily: {
        sans: ["var(--font-manrope)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        panel: "0 1px 3px rgba(20, 24, 31, 0.06)",
        soft: "0 12px 32px rgba(20, 24, 31, 0.08)",
        card: "0 2px 8px rgba(20, 24, 31, 0.04)",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(8px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "fade-up": "fade-up 0.4s ease-out both",
      },
    },
  },
  plugins: [],
};
export default config;
