// E2E 전용 OpenAI 호환 스텁 서버. 프롬프트 종류로 결정적인 JSON 을 돌려준다 (실제 LLM·비용 없음).
import http from "node:http";

const SQL =
  "SELECT r.name AS region, count(*) AS n FROM customers c JOIN regions r ON r.id = c.region_id GROUP BY r.name ORDER BY n DESC";

// README 스크린샷용 응답: SQL 은 평가 데이터셋의 정답, 인사이트는 고정 시드 샘플 데이터의 실제 조회값에 맞춘 문장.
const DEMO = [
  {
    match: "매출이 가장 큰 지역 상위 3개",
    sql: "SELECT r.name AS region, SUM(oi.quantity * oi.unit_price) AS revenue FROM order_items oi JOIN orders o ON o.id = oi.order_id JOIN customers c ON c.id = o.customer_id JOIN regions r ON r.id = c.region_id WHERE o.status = 'completed' GROUP BY r.name ORDER BY revenue DESC LIMIT 3",
    explanation: "완료 주문의 수량 x 단가를 지역별로 합산해 상위 3개를 고릅니다.",
    insight: "경기가 191,507,000으로 매출이 가장 크고, 제주(165,090,500)와 서울(134,441,500)이 뒤를 잇습니다.",
  },
  {
    match: "월별 주문 건수",
    sql: "SELECT date_trunc('month', order_date)::date AS month, COUNT(*) AS orders FROM orders GROUP BY 1 ORDER BY 1",
    explanation: "주문일을 월 단위로 묶어 주문 건수를 셉니다.",
    insight: "월별 주문은 107~141건 사이이며, 2026년 4월이 141건으로 가장 많고 10월이 107건으로 가장 적습니다.",
  },
];

function content(system, prompt) {
  const demo = DEMO.find((d) => prompt.includes(d.match));
  if (system.startsWith("You are an intent classifier")) return { intent: "simple", clarification: null };
  if (system.startsWith("You plan SQL analyses")) return { steps: ["지역별로 고객을 묶어 센다"] };
  if (system.startsWith("You write short data insights")) return { insight: demo?.insight ?? "E2E 인사이트: 지역별 고객 수를 집계했습니다." };
  if (demo) return { sql: demo.sql, explanation: demo.explanation, clarification: null };
  return { sql: SQL, explanation: "지역별 고객 수를 셉니다.", clarification: null };
}

http
  .createServer((req, res) => {
    let body = "";
    req.on("data", (c) => (body += c));
    req.on("end", () => {
      const delay = Number(process.env.STUB_DELAY_MS || 0); // 부하 테스트용 LLM 지연 흉내(기본 0)
      setTimeout(() => {
        if (req.method !== "POST" || !req.url.endsWith("/chat/completions")) {
          res.writeHead(404).end();
          return;
        }
        const messages = JSON.parse(body).messages ?? [];
        const system = messages[0]?.content ?? "";
        const prompt = messages.slice(1).map((m) => m.content).join("\n");
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(
          JSON.stringify({
            id: "stub-1",
            object: "chat.completion",
            created: 0,
            model: "stub",
            choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content: JSON.stringify(content(system, prompt)) } }],
            usage: { prompt_tokens: 10, completion_tokens: 5, total_tokens: 15 },
          }),
        );
      }, delay);
    });
  })
  .listen(4010, "0.0.0.0", () => console.log("llm stub on :4010"));
