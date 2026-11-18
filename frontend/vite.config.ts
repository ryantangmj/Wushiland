import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  // /api goes to the backend, so the page and the API share one origin, as in the packaged app.
  server: { port: 5173, strictPort: true, proxy: { "/api": "http://localhost:8000" } },
});
