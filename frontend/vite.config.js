import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// VITE_BACKEND_URL = backend host (defaults to localhost — laptop runs everything)
const backendHost = process.env.VITE_BACKEND_URL ?? "localhost";
const backendUrl = `http://${backendHost}:8000`;

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      // All /api/* requests forwarded to Jetson backend
      "/api": {
        target: backendUrl,
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
  },
});
