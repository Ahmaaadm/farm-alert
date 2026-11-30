/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#2F5233", dark: "#1F3A23", light: "#F1F4EF", mid: "#4E7A53", soft: "#E3EBDF" },
        watch: "#C8811A",
        stress: "#A8432F",
        ink: "#1C2A1E",
      },
      boxShadow: {
        card: "0 1px 2px rgba(16,24,16,0.04), 0 10px 28px -14px rgba(31,58,35,0.22)",
        lift: "0 2px 4px rgba(16,24,16,0.06), 0 18px 40px -16px rgba(31,58,35,0.32)",
      },
      maxWidth: { page: "1600px" },
    },
  },
  plugins: [],
};
