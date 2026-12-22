import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  build: {
    // Plotly alone is about 1.2 MB minified; it gets its own long-cached chunk.
    chunkSizeWarningLimit: 1300,
    rollupOptions: {
      output: {
        manualChunks: {
          plotly: ["plotly.js-basic-dist-min", "react-plotly.js/factory"],
          katex: ["katex"],
          react: ["react", "react-dom", "react-dom/client", "react-router-dom"],
        },
      },
    },
  },
});
