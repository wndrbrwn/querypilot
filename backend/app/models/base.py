from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """모든 앱 DB 모델의 공통 부모."""
