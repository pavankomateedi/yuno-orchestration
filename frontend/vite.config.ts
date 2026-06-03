import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The backend serves REST + WebSocket on :8000 with permissive CORS, so the dev
// server talks to it directly via VITE_API (default below).
export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
});
