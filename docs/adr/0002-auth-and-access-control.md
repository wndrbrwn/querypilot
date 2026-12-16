# ADR 0002: 인증 및 접근 제어

## 결정
- 비밀번호: argon2id (argon2-cffi), 길이 10~128, 이메일은 소문자 정규화(DB CHECK로도 강제)
- 세션: JWT(HS256) httpOnly 쿠키 `qp_access_token`, SameSite=Lax, Secure는 production만, 유효 8시간
- CSRF: 변경 요청의 `Origin`이 있고 허용 목록에 없으면 403 (Origin 없는 비브라우저 클라이언트는 허용)
- 로그인: 5회 연속 실패 시 15분 잠금(`SELECT ... FOR UPDATE`로 직렬화). 없는 계정/오답/잠금/비활성은 동일한 401, 더미 해시 검증으로 응답 시간 평준화
- 권한: `workspace_members.role`(owner/editor/viewer). owner_id 컬럼은 두지 않음
- 비멤버의 Workspace 접근은 404(존재 은닉), 멤버의 권한 부족은 403

## 결과 / 한계
- 로그아웃은 쿠키 삭제뿐이라 서버 측 토큰 무효화 불가 → Phase 5에서 세션 테이블 검토
- 로그인 시도 제한은 DB 기반 단순 방식 → 본격 레이트리밋은 Redis 도입 시(Phase 5~6)
