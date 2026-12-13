/// <reference types="vitest" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Vite runs the website while we work on it (npm run dev) and builds it (npm run build).
// Port 5180 so it doesn't clash with other projects that use Vite's default 5173.
// envDir ".." reads VITE_API_URL from the .env one folder up, if there is one. If there isn't
// (for example when only the frontend folder is downloaded), the site uses its built-in data.
export default defineConfig({
  plugins: [react()],
  envDir: "..",
  server: { port: 5180 },
  test: { environment: "jsdom", globals: true, setupFiles: ["./src/setupTests.ts"] },
});
