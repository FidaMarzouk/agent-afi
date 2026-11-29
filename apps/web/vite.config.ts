import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Servi par FastAPI sur /v2 (même origine : cookies HttpOnly SameSite=Strict, CSP stricte sans script en ligne).
const api = "http://127.0.0.1:8000";
export default defineConfig({
  base: "/v2/",
  plugins: [react(), tailwindcss()],
  build: { outDir: "dist", modulePreload: { polyfill: false }, assetsInlineLimit: 0 },
  server: { port: 5173, proxy: { "/api": api, "/health": api, "/static": api } },
});
