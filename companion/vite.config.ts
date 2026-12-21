import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      // generateSW avoids the Vite-6 injectManifest custom-SW build that hangs
      // indefinitely on "Building src/sw.ts service worker".
      strategies: "generateSW",
      registerType: "autoUpdate",
      workbox: {
        // development mode skips terser minify (needs global crypto; Node 18 lacks it).
        mode: "development",
        globPatterns: ["**/*.{js,css,html,ico,png,svg,webmanifest}"],
        importScripts: ["sw-push.js"],
      },
      manifest: {
        id: "/",
        name: "FS-Corporation CEO Companion",
        short_name: "FS-Corporation",
        description: "Mobile CEO dashboard for FS-Corporation",
        theme_color: "#070b14",
        background_color: "#070b14",
        display: "standalone",
        start_url: "/",
        icons: [
          { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
          { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
          { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
          { src: "/icons/apple-touch-icon.png", sizes: "180x180", type: "image/png", purpose: "any" },
        ],
      },
    }),
  ],
  server: { port: 5173 },
});
