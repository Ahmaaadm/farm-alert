// The website's colours, shadows and page width.
// You can use these names in any class, like "bg-brand" (green) or "text-stress" (red).
// Change a colour here and it changes everywhere.
/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],   // files where Tailwind looks for class names
  theme: {
    extend: {
      colors: {
        // green of the website: brand (main), dark (top bar), light (soft backgrounds), mid, soft
        brand: { DEFAULT: "#2F5233", dark: "#1F3A23", light: "#F1F4EF", mid: "#4E7A53", soft: "#E3EBDF" },
        watch: "#C8811A",    // orange (watch level)
        stress: "#A8432F",   // red (stress level)
        ink: "#1C2A1E",      // dark text for titles
      },
      boxShadow: {
        card: "0 1px 2px rgba(16,24,16,0.04), 0 10px 28px -14px rgba(31,58,35,0.22)",
        lift: "0 2px 4px rgba(16,24,16,0.06), 0 18px 40px -16px rgba(31,58,35,0.32)",
      },
      maxWidth: { page: "1600px" },   // the page content is never wider than this
    },
  },
  plugins: [],
};
