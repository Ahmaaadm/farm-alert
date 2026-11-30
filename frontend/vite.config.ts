/// <reference types="vitest" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Port 5180 so it does not clash with other projects on Vite's default 5173.
// envDir ".." reads VITE_API_URL from the repo-root .env file.
export default defineConfig({
  plugins: [react()],
  envDir: "..",
  server: { port: 5180 },
  test: { environment: "jsdom", globals: true, setupFiles: ["./src/setupTests.ts"] },
});
