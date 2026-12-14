import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { TanStackRouterVite } from "@tanstack/router-plugin/vite";
import path from "node:path";

export default defineConfig({
  plugins: [
    TanStackRouterVite({
      target: "react",
      autoCodeSplitting: true,
      routesDirectory: "./src/routes",
      generatedRouteTree: "./src/routeTree.gen.ts",
      quoteStyle: "double",
    }),
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: [
      { find: "@/i18n", replacement: path.resolve(__dirname, "./src/i18n/index.ts") },
      { find: "@", replacement: path.resolve(__dirname, "./src") },
    ],
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  server: {
    port: 3000,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/lti": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/moodle": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/studio-books": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
});
