/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { existsSync, readFileSync } from "node:fs";

// HTTPS on the LAN (the phone's live camera needs it): `npm run cert` once, then `npm run dev`.
const cert = existsSync(".cert/cert.pem") ? { key: readFileSync(".cert/key.pem"), cert: readFileSync(".cert/cert.pem") } : undefined;

export default defineConfig({
  plugins: [react()],
  // fs.allow: CarDiagram imports the SVG from core/ (single source with the report).
  server: { host: true, https: cert, fs: { allow: [".."] }, proxy: { "/api": "http://localhost:8000" } },
  test: { environment: "jsdom", globals: true, setupFiles: ["./src/test-setup.ts"], css: false },
});
