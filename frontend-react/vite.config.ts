import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { TanStackRouterVite } from "@tanstack/router-plugin/vite";
import path from "node:path";

// Dev-server proxy target only (Node-side, never bundled — no VITE_ prefix).
// Local: http://127.0.0.1:8000 · Safe Demo: EDVIDURA_API_TARGET=https://<demo-host>
const apiTarget = (process.env["EDVIDURA_API_TARGET"] || "http://127.0.0.1:8000").replace(
  /\/+$/,
  "",
);
const backendProxy = { target: apiTarget, changeOrigin: true, secure: true };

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
      "/api": backendProxy,
      "/lti": backendProxy,
      "/moodle": backendProxy,
      "/studio-books": backendProxy,
      "/health": backendProxy,
      "/ready": backendProxy,
      "/admin": backendProxy,
      "/ops": backendProxy,
      "/onboard": backendProxy,
    },
  },
});
