# ADR 0015: 보안 헤더와 프록시 신뢰 범위

## 배경
ADR 0014 의 운영 이미지가 프론트와 API 를 한 origin 으로 서빙하게 되면서, 브라우저 측 방어(CSP 등)를 API 서버가 책임지게 됐다. 또 AWS ALB 뒤에서는 모든 요청의 소스 IP 가 ALB 가 되므로 IP 기반 레이트리밋(ADR 0010)이 한 키로 묶인다.

## 결정
- **보안 헤더 미들웨어**(`app/core/security_headers.py`, 순수 ASGI라 스트리밍 내보내기를 버퍼링하지 않음). 모든 응답에:
  - `Content-Security-Policy`: `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'`. 스크립트는 같은 origin 번들만(인라인·eval 금지). `style-src 'unsafe-inline'` 은 Recharts 등의 style 속성 때문.
  - `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`(카메라·마이크·위치·결제 차단), `Cross-Origin-Opener-Policy: same-origin`.
  - `Strict-Transport-Security` 는 `APP_ENV=production` 에서만(개발 http 에서 브라우저가 기억하는 문제 방지).
  - 라우트가 같은 헤더를 지정하면 미들웨어 값으로 교체하되, **CSP 만은 라우트 값을 유지**한다. 보고서 HTML 내보내기(ADR 0009)가 더 엄격한 `default-src 'none'` 을 쓰기 때문(전체 테스트에서 덮어쓰기 회귀를 발견해 수정).
- **프록시 신뢰**: uvicorn `--proxy-headers` + `FORWARDED_ALLOW_IPS`. 이미지 기본값은 `127.0.0.1`(사실상 아무 프록시도 신뢰하지 않음) → 클라이언트가 `X-Forwarded-For` 를 위조해 레이트리밋 키를 바꿀 수 없다. ALB 뒤에서는 배포 설정에서 VPC CIDR 로 지정한다. 앱 코드는 `request.client.host` 만 쓰므로 바뀌지 않는다. 새 의존성 없음(uvicorn 내장).

## 결과
- 운영 이미지 로컬 확인(2026-12-17): 로그인 → Workspace 생성 → 샘플 불러오기 → 테이블 미리보기에서 CSP 위반 콘솔 오류 없음, 스타일 정상.

## 한계
- 차트 화면(Recharts)은 운영 이미지에서 실제 LLM 없이 열지 못해 브라우저로 확인하지 않았다(style 속성만 쓰므로 `style-src 'unsafe-inline'` 으로 충분하다고 판단).
- `style-src 'unsafe-inline'` 은 CSS 인젝션 여지를 남긴다. nonce/hash 기반으로 좁히려면 빌드 파이프라인 변경이 필요하다.
- `FORWARDED_ALLOW_IPS` 를 너무 넓게(예: `*`) 설정하면 위조된 IP 를 믿게 된다. ALB 서브넷 CIDR 로만 제한해야 한다.
- 500(처리되지 않은 예외) 응답은 바깥쪽 오류 미들웨어가 만들므로 이 헤더가 붙지 않는다(본문은 일반 메시지뿐).
