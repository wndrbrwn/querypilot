# Frontend

- 스택: React + TypeScript + Vite + Tailwind CSS v4 + React Router + TanStack Query + React Hook Form + Zod
- 개발 서버: `cd frontend && npm run dev` → http://localhost:5173 (`/api` 는 Vite 프록시로 백엔드 8000 포트에 전달, CORS 불필요)
- 인증: httpOnly 쿠키(`credentials: "include"`). 프론트는 토큰을 직접 다루지 않음
- API 타입: 백엔드 실행 후 `npm run gen:api` (openapi-typescript)
- 테스트: `npm test` (Vitest + Testing Library, fetch 모킹)

## 디자인 시스템 (Linear 스타일 다크)
- 색은 `src/index.css` 의 `@theme` 토큰만 사용: `app`(배경) `sidebar` `surface` `hover` `line`(테두리) `fg` `fg-muted` `fg-subtle` `accent` `accent-soft` `danger` `warn`. slate/indigo/white 를 직접 쓰지 않는다.
- 레이아웃: 좌측 고정 사이드바(Workspace, 현재 Workspace 의 질문/데이터) + 콘텐츠 최대 5xl. 본문 14px, 절제된 1px 테두리.
- 질문 화면: `pages/AskPage.tsx`, 결과 표 `features/query/ResultTable.tsx`. 뷰어는 입력 비활성.
