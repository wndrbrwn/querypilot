# Frontend

- 스택: React + TypeScript + Vite + Tailwind CSS v4 + React Router + TanStack Query + React Hook Form + Zod
- 개발 서버: `cd frontend && npm run dev` → http://localhost:5173 (`/api` 는 Vite 프록시로 백엔드 8000 포트에 전달, CORS 불필요)
- 인증: httpOnly 쿠키(`credentials: "include"`). 프론트는 토큰을 직접 다루지 않음
- API 타입: 백엔드 실행 후 `npm run gen:api` (openapi-typescript)
- 테스트: `npm test` (Vitest + Testing Library, fetch 모킹)
