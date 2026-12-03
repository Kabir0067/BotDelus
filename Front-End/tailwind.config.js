/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        display: ["Unbounded", "Inter", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
      colors: {
        ink: { 950: "#05040f", 900: "#0b0a1d", 800: "#13112b", 700: "#1d1a3d" },
        brand: { 300: "#b9b2ff", 400: "#9d92ff", 500: "#7c6cff", 600: "#5b4cf0", 700: "#4338ca" },
        aqua: { 300: "#67e8f9", 400: "#22d3ee", 500: "#06b6d4" },
        rose: { 400: "#fb7185" },
      },
      boxShadow: {
        glass: "0 8px 32px rgba(0,0,0,.35), inset 0 1px 0 rgba(255,255,255,.08)",
        glow: "0 0 0 1px rgba(124,108,255,.35), 0 10px 40px -10px rgba(124,108,255,.65)",
        "glow-aqua": "0 10px 40px -12px rgba(34,211,238,.6)",
      },
      keyframes: {
        aurora: {
          "0%,100%": { transform: "translate3d(0,0,0) scale(1)" },
          "33%": { transform: "translate3d(6%,-4%,0) scale(1.08)" },
          "66%": { transform: "translate3d(-5%,5%,0) scale(.95)" },
        },
        float: { "0%,100%": { transform: "translateY(0)" }, "50%": { transform: "translateY(-10px)" } },
        shimmer: { "0%": { backgroundPosition: "-200% 0" }, "100%": { backgroundPosition: "200% 0" } },
        "pulse-ring": { "0%": { transform: "scale(.9)", opacity: ".7" }, "100%": { transform: "scale(1.6)", opacity: "0" } },
        "page-in": { "0%": { opacity: "0", transform: "translateY(12px)" }, "100%": { opacity: "1", transform: "translateY(0)" } },
      },
      animation: {
        aurora: "aurora 22s ease-in-out infinite",
        "aurora-slow": "aurora 34s ease-in-out infinite reverse",
        float: "float 6s ease-in-out infinite",
        shimmer: "shimmer 2.4s linear infinite",
        "pulse-ring": "pulse-ring 1.8s cubic-bezier(.2,.6,.4,1) infinite",
        "page-in": "page-in .35s ease-out backwards",
      },
    },
  },
  plugins: [],
};
