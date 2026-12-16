"""환경변수 기반 설정. 비밀번호 등은 코드가 아니라 환경변수(.env)에서만 읽습니다."""

from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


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

    def _database_url(self, database: str) -> URL:
        # URL.create 는 특수문자가 있는 비밀번호도 안전하게 처리합니다.
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=database,
        )

    @property
    def app_database_url(self) -> URL:
        """서비스 메타데이터(사용자, Workspace, 기록)용 DB."""
        return self._database_url(self.postgres_app_db)

    @property
    def analytics_database_url(self) -> URL:
        """AI가 SQL로 조회하는 분석 대상 DB. 앱 DB와 분리되어 있습니다."""
        return self._database_url(self.postgres_analytics_db)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
