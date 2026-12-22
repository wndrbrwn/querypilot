import { defineConfig } from "@playwright/test";

// 로컬에 설치된 Edge 를 사용한다(브라우저 별도 다운로드 없음). CI 에서는 CHANNEL=chromium 으로 바꿀 수 있다.
// 5173 을 다른 개발 서버가 쓰고 있으면 E2E_PORT 로 바꾼다. 백엔드의 CSRF 허용 Origin 도 이 값을 따른다(docker-compose.e2e.yml).
const PORT = process.env.E2E_PORT ?? "5173";
const BASE_URL = `http://localhost:${PORT}`;

export default defineConfig({
  testDir: "./e2e",
  testMatch: process.env.DEMO ? "demo.video.ts" : process.env.SHOTS ? "screenshots.shots.ts" : "*.spec.ts",
  timeout: 60_000,
  workers: 1, // 같은 백엔드·IP 레이트리밋을 공유하므로 직렬 실행
  retries: 0,
  reporter: "list",
  use: {
    baseURL: BASE_URL,
    channel: process.env.CHANNEL ?? "msedge",
    trace: "off",
    acceptDownloads: true,
  },
  webServer: {
    command: `npm run dev -- --port ${PORT} --strictPort`,
    url: BASE_URL,
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
