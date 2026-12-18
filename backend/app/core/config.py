"""환경변수 기반 설정. 비밀번호 등은 코드가 아니라 환경변수(.env)에서만 읽습니다."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

MIN_JWT_SECRET_LENGTH = 32
MIN_READER_PASSWORD_LENGTH = 16


class Settings(BaseSettings):
    # 환경변수만 사용합니다 (이름은 대소문자 구분 없음: POSTGRES_USER -> postgres_user)
    model_config = SettingsConfigDict(extra="ignore")

    app_env: Literal["development", "test", "production"] = "development"

    postgres_user: str
    postgres_password: SecretStr
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_app_db: str = "querypilot_app"
    postgres_analytics_db: str = "querypilot_analytics"
    # 운영(RDS)에서는 require: 암호화되지 않은 연결로 내려가지 않게 한다. None = 드라이버 기본값(prefer)
    postgres_sslmode: Literal["disable", "prefer", "require", "verify-ca", "verify-full"] | None = None

    # 인증
    jwt_secret_key: SecretStr
    access_token_expire_minutes: int = 480
    auth_cookie_name: str = "qp_access_token"
    allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    login_max_attempts: int = 5
    login_lockout_minutes: int = 15

    # 운영 이미지: 프론트 정적 빌드 디렉터리(설정 시 같은 origin 으로 서빙, ADR 0014)
    static_dir: str | None = None

    # 업로드
    max_upload_bytes: int = 10 * 1024 * 1024

    # AI가 생성한 SQL 실행용 읽기 전용 롤 (앱 기동 시 멱등으로 생성/갱신)
    query_reader_user: str = "query_reader"
    query_reader_password: SecretStr
    query_max_rows: int = 1000
    query_timeout_ms: int = 10_000
    query_pool_size: int = 10
    # 넓은 텍스트 컬럼·string_agg 로 결과가 커지는 경우 대비(행 상한과 별개). 응답·LLM 프롬프트 보호
    query_max_result_bytes: int = 5_000_000
    # query_runs(감사 기록, SQL 원문 포함) 보관 일수. 0 이면 무기한 보관(기본, R12). 기동 시 1회 정리
    query_run_retention_days: int = Field(default=0, ge=0)

    # Redis (레이트리밋). 장애 시 fail-open (ADR 0010)
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: SecretStr | None = None
    rate_limit_enabled: bool = True
    rl_login_per_min: int = 20  # IP 당
    rl_register_per_min: int = 5  # IP 당
    rl_query_per_min: int = 20  # 사용자 당 (LLM 비용 보호)
    rl_upload_per_min: int = 10  # 사용자 당

    # LLM (OpenAI 호환). 키가 없으면 AI 기능만 503. 단가는 USD / 100만 토큰 (0 = 비용 미집계).
    llm_api_key: SecretStr | None = None
    llm_base_url: str | None = None
    llm_model: str = "gpt-4o-mini"
    llm_timeout_s: float = 30.0
    llm_input_price_per_1m: float = 0.0
    llm_output_price_per_1m: float = 0.0
    question_max_chars: int = 500
    llm_daily_token_limit: int = 300_000  # 사용자당 UTC 하루 입력+출력 토큰 상한 (0 = 무제한). 소프트 캡

    @field_validator("llm_api_key", "llm_base_url", "redis_password", mode="before")
    @classmethod
    def _empty_is_none(cls, v):
        return v or None

    @field_validator("query_reader_password")
    @classmethod
    def _check_reader_password(cls, v: SecretStr) -> SecretStr:
        value = v.get_secret_value()
        if len(value) < MIN_READER_PASSWORD_LENGTH or value.startswith("change-me"):
            raise ValueError(f"QUERY_READER_PASSWORD must be at least {MIN_READER_PASSWORD_LENGTH} characters")
        return v

    @field_validator("jwt_secret_key")
    @classmethod
    def _check_jwt_secret(cls, v: SecretStr) -> SecretStr:
        # placeholder(change-me-jwt 등) 같은 짧은 키를 차단합니다.
        if len(v.get_secret_value()) < MIN_JWT_SECRET_LENGTH:
            raise ValueError(f"JWT_SECRET_KEY must be at least {MIN_JWT_SECRET_LENGTH} characters")
        return v

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cookie_secure(self) -> bool:
        return self.app_env == "production"

    def _database_url(self, database: str, username: str | None = None, password: str | None = None) -> URL:
        # URL.create 는 특수문자가 있는 비밀번호도 안전하게 처리합니다.
        return URL.create(
            drivername="postgresql+psycopg",
            username=username or self.postgres_user,
            password=password or self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=database,
            query={"sslmode": self.postgres_sslmode} if self.postgres_sslmode else {},
        )

    @property
    def app_database_url(self) -> URL:
        """서비스 메타데이터(사용자, Workspace, 기록)용 DB."""
        return self._database_url(self.postgres_app_db)

    @property
    def analytics_database_url(self) -> URL:
        """AI가 SQL로 조회하는 분석 대상 DB. 앱 DB와 분리되어 있습니다."""
        return self._database_url(self.postgres_analytics_db)

    @property
    def reader_database_url(self) -> URL:
        """AI SQL 실행 전용. 읽기 전용 롤로 분석 DB에만 접속합니다."""
        return self._database_url(
            self.postgres_analytics_db,
            username=self.query_reader_user,
            password=self.query_reader_password.get_secret_value(),
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
