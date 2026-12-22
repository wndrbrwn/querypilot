import { expect, test } from "@playwright/test";

// README 용 화면 캡처(LLM 은 스텁, 데이터·검증·실행·차트는 실제). 일반 E2E 에는 포함되지 않는다: SHOTS=1 npx playwright test
const OUT = "../docs/images";
const QUESTIONS = [
  "완료 주문 기준 매출이 가장 큰 지역 상위 3개와 매출을 보여 주세요. 매출은 수량 x 단가의 합입니다.",
  "월별 주문 건수를 보여 주세요.",
];

test.use({ viewport: { width: 1280, height: 960 }, deviceScaleFactor: 1.5 });

test("README 스크린샷", async ({ page }) => {
  test.setTimeout(150_000);
  const password = "shots-test-password-1";
  await page.goto("/register");
  await page.getByLabel("이메일").fill(`demo-${Date.now()}@example.com`);
  await page.getByLabel("비밀번호", { exact: true }).fill(password);
  await page.getByLabel("비밀번호 확인").fill(password);
  await page.getByRole("button", { name: "가입하기" }).click();
  await page.getByLabel("새 Workspace 이름").fill("데모");
  await page.getByRole("button", { name: "만들기" }).click();
  await page.getByRole("link", { name: /데모/ }).first().click();
  await page.getByRole("button", { name: "샘플 데이터 불러오기" }).click();
  await page.getByRole("button", { name: /^orders/ }).click();
  await expect(page.getByRole("heading", { name: /미리보기/ })).toBeVisible();
  await page.screenshot({ path: `${OUT}/data.png` });

  for (const [i, question] of QUESTIONS.entries()) {
    await page.getByRole("link", { name: "질문" }).click();
    await page.getByLabel("질문", { exact: true }).fill(question);
    await page.getByRole("button", { name: "질문하기" }).click();
    await expect(page.getByRole("img", { name: /차트/ })).toBeVisible({ timeout: 45_000 });
    await page.waitForTimeout(3000); // 차트 애니메이션
    if (i === 0) await page.screenshot({ path: `${OUT}/ask-1.png` });
  }

  await page.getByRole("link", { name: "대시보드" }).click();
  await page.getByLabel("새 대시보드 이름").fill("매출 현황");
  await page.getByRole("button", { name: "만들기" }).click();
  await expect(page.getByRole("link", { name: /매출 현황/ })).toBeVisible();
  await page.getByRole("link", { name: "기록" }).click();
  for (const question of QUESTIONS) {
    await page.getByText(question).click();
    await page.getByLabel("대시보드 선택").selectOption({ label: "매출 현황" });
    await page.getByRole("button", { name: "대시보드에 추가" }).click();
    await expect(page.getByText("추가되었습니다.")).toBeVisible();
    await page.getByRole("button", { name: question }).click();
  }
  await page.getByRole("link", { name: "대시보드" }).click();
  await page.getByRole("link", { name: /매출 현황/ }).click();
  await expect(page.getByRole("img", { name: /차트/ })).toHaveCount(2);
  await page.waitForTimeout(3000);
  await page.screenshot({ path: `${OUT}/dashboard.png` });
});
