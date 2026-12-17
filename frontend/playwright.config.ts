import { defineConfig } from "@playwright/test";

// 로컬에 설치된 Edge 를 사용한다(브라우저 별도 다운로드 없음). CI 에서는 CHANNEL=chromium 으로 바꿀 수 있다.
export default defineConfig({
  testDir: "./e2e",
  testMatch: "*.spec.ts",
  timeout: 60_000,
  workers: 1, // 같은 백엔드·IP 레이트리밋을 공유하므로 직렬 실행
  retries: 0,
  reporter: "list",
  use: {
    baseURL: "http://localhost:5173",
    channel: process.env.CHANNEL ?? "msedge",
    trace: "off",
    acceptDownloads: true,
  },
  webServer: {
    command: "npm run dev -- --port 5173",
    url: "http://localhost:5173",
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
