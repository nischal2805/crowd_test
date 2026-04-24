import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// VITE_BACKEND_URL = Jetson IP (set by run_frontend.sh/bat, default 10.30.157.240)
const backendHost = process.env.VITE_BACKEND_URL ?? "10.30.157.240";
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
