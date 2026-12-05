import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the API is proxied like nginx does in production (same origin, /api).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": { target: "http://localhost:8000", changeOrigin: false } },
  },
  build: { outDir: "dist", assetsDir: "assets", sourcemap: false },
});
