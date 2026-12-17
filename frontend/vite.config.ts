import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    // 개발 중 /api 요청을 백엔드로 전달합니다 (same-origin이라 CORS 설정이 필요 없음).
    proxy: { "/api": "http://localhost:8000" },
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"], // e2e/*.spec.ts 는 Playwright 가 실행
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});
