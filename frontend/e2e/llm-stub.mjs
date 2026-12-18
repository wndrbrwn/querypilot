// E2E 전용 OpenAI 호환 스텁 서버. 프롬프트 종류로 결정적인 JSON 을 돌려준다 (실제 LLM·비용 없음).
import http from "node:http";

const SQL =
  "SELECT r.name AS region, count(*) AS n FROM customers c JOIN regions r ON r.id = c.region_id GROUP BY r.name ORDER BY n DESC";

function content(system) {
  if (system.startsWith("You are an intent classifier")) return { intent: "simple", clarification: null };
  if (system.startsWith("You plan SQL analyses")) return { steps: ["지역별로 고객을 묶어 센다"] };
  if (system.startsWith("You write short data insights")) return { insight: "E2E 인사이트: 지역별 고객 수를 집계했습니다." };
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
        const system = JSON.parse(body).messages?.[0]?.content ?? "";
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(
          JSON.stringify({
            id: "stub-1",
            object: "chat.completion",
            created: 0,
            model: "stub",
            choices: [{ index: 0, finish_reason: "stop", message: { role: "assistant", content: JSON.stringify(content(system)) } }],
            usage: { prompt_tokens: 10, completion_tokens: 5, total_tokens: 15 },
          }),
        );
      }, delay);
    });
  })
  .listen(4010, "0.0.0.0", () => console.log("llm stub on :4010"));
