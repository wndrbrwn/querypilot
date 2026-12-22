import { readFile } from "node:fs/promises";

import { expect, test, type Page } from "@playwright/test";

// 개발 DB 에 고유 이메일로 계정을 만든다(실행마다 새 계정). 비밀번호는 테스트 전용 값.
const PASSWORD = "e2e-test-password-1";
const uniqueEmail = () => `e2e-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;

async function signUpAndCreateWorkspace(page: Page, email: string) {
  await page.goto("/register");
  await page.getByLabel("이메일").fill(email);
  await page.getByLabel("비밀번호", { exact: true }).fill(PASSWORD);
  await page.getByLabel("비밀번호 확인").fill(PASSWORD);
  await page.getByRole("button", { name: "가입하기" }).click();
  await expect(page).toHaveURL(/\/workspaces$/);
  await page.getByLabel("새 Workspace 이름").fill("E2E Workspace");
  await page.getByRole("button", { name: "만들기" }).click();
  await page.getByRole("link", { name: /E2E Workspace/ }).first().click();
  await expect(page.getByRole("heading", { name: "E2E Workspace" })).toBeVisible();
}

const QUESTION = "지역별 고객 수를 보여줘";

async function askSampleQuestion(page: Page) {
  await page.getByRole("button", { name: "샘플 데이터 불러오기" }).click();
  await expect(page.getByRole("button", { name: /^orders/ })).toBeVisible();
  await page.getByRole("link", { name: "질문" }).click();
  await page.getByLabel("질문", { exact: true }).fill(QUESTION);
  await page.getByRole("button", { name: "질문하기" }).click();
  await expect(page.getByText("E2E 인사이트")).toBeVisible();
}

test("가입 → Workspace → 샘플 데이터 → 테이블 미리보기", async ({ page }) => {
  await signUpAndCreateWorkspace(page, uniqueEmail());
  await page.getByRole("button", { name: "샘플 데이터 불러오기" }).click();
  await expect(page.getByRole("button", { name: /^orders/ })).toBeVisible();
  await page.getByRole("button", { name: /^orders/ }).click();
  await expect(page.getByRole("heading", { name: "orders" })).toBeVisible();
  await expect(page.getByRole("heading", { name: /미리보기/ })).toBeVisible();
});

test("질문 → SQL·차트 → 기록 즐겨찾기 → CSV 내보내기", async ({ page }) => {
  await signUpAndCreateWorkspace(page, uniqueEmail());
  await page.getByRole("button", { name: "샘플 데이터 불러오기" }).click();
  await expect(page.getByRole("button", { name: /^orders/ })).toBeVisible();

  await page.getByRole("link", { name: "질문" }).click();
  await page.getByLabel("질문", { exact: true }).fill("지역별 고객 수를 보여줘");
  await page.getByRole("button", { name: "질문하기" }).click();
  await expect(page.getByText("E2E 인사이트")).toBeVisible();
  await expect(page.getByText(/SELECT/).first()).toBeVisible();
  await expect(page.getByRole("img", { name: /차트/ })).toBeVisible();
  await page.getByRole("tab", { name: "표" }).click();
  await expect(page.getByRole("cell", { name: "서울" })).toBeVisible();

  await page.getByRole("link", { name: "기록" }).click();
  await page.getByRole("button", { name: "즐겨찾기", exact: true }).click();
  await expect(page.getByRole("button", { name: "즐겨찾기 해제" })).toBeVisible();

  await page.getByText("지역별 고객 수를 보여줘").click();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "CSV 내보내기" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^analysis-.*\.csv$/);
});

test("기록 → 대시보드 카드 추가·제거", async ({ page }) => {
  await signUpAndCreateWorkspace(page, uniqueEmail());
  await askSampleQuestion(page);

  await page.getByRole("link", { name: "대시보드" }).click();
  await page.getByLabel("새 대시보드 이름").fill("고객 현황");
  await page.getByRole("button", { name: "만들기" }).click();
  await expect(page.getByRole("link", { name: /고객 현황/ })).toContainText("카드 0개");

  await page.getByRole("link", { name: "기록" }).click();
  await page.getByText(QUESTION).click();
  await page.getByLabel("대시보드 선택").selectOption({ label: "고객 현황" });
  await page.getByRole("button", { name: "대시보드에 추가" }).click();
  await expect(page.getByText("추가되었습니다.")).toBeVisible();

  // 카드는 저장된 SQL 을 다시 검증·실행해 그린다
  await page.getByRole("link", { name: "대시보드" }).click();
  await page.getByRole("link", { name: /고객 현황/ }).click();
  const card = page.getByRole("region", { name: QUESTION });
  await expect(card.getByRole("img", { name: /차트/ })).toBeVisible();
  await card.getByRole("tab", { name: "표" }).click();
  await expect(card.getByRole("cell", { name: "서울" })).toBeVisible();

  await card.getByRole("button", { name: "카드 제거" }).click();
  await expect(page.getByText("카드가 없습니다.")).toBeVisible();
});

test("기록 → 보고서 만들기 → HTML 내보내기 → 삭제", async ({ page }) => {
  await signUpAndCreateWorkspace(page, uniqueEmail());
  await askSampleQuestion(page);

  await page.getByRole("link", { name: "기록" }).click();
  await page.getByRole("checkbox", { name: `보고서에 포함: ${QUESTION}` }).check();
  // 제목의 HTML 은 내보낸 파일에서 이스케이프돼야 한다
  await page.getByLabel("보고서 제목").fill("월간 <script>alert(1)</script>");
  await page.getByRole("button", { name: "보고서 만들기" }).click();
  await page.getByRole("link", { name: "보고서 목록" }).click();
  await expect(page.getByText("분석 1개")).toBeVisible();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "HTML" }).click(),
  ]);
  const html = await readFile(await download.path(), "utf8");
  expect(html).toContain(QUESTION);
  expect(html).toContain("서울");
  expect(html).toContain("&lt;script&gt;");
  expect(html).not.toContain("<script>alert(1)");

  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: /삭제$/ }).click();
  await expect(page.getByText("보고서가 없습니다.")).toBeVisible();
});

test("로그아웃하면 이전 세션 쿠키는 서버에서 즉시 무효화된다", async ({ page, context }) => {
  await signUpAndCreateWorkspace(page, uniqueEmail());
  const cookies = await context.cookies();
  const session = cookies.find((c) => c.name === "qp_access_token");
  expect(session).toBeDefined();

  await page.getByRole("button", { name: "로그아웃", exact: true }).click();
  await expect(page).toHaveURL(/\/login$/);

  // 로그아웃 전에 확보해 둔 토큰을 다시 심어도 서버가 거부해야 한다
  await context.addCookies([session!]);
  const res = await page.request.get("/api/v1/auth/me");
  expect(res.status()).toBe(401);
  await page.goto("/workspaces");
  await expect(page).toHaveURL(/\/login$/);
});
