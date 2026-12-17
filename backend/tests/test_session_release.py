from sqlalchemy import select, text

from app.db.session import release_connection
from app.models.user import User


def test_release_connection_ends_read_only_transaction(db_session):
    db_session.execute(text("SELECT 1"))
    assert db_session.in_transaction()
    release_connection(db_session)
    assert not db_session.in_transaction()


def test_release_connection_keeps_pending_changes(db_session):
    # 플러시되지 않은 변경이 있으면 커밋하지 않는다(호출자의 의도와 다른 커밋 방지)
    db_session.execute(text("SELECT 1"))
    db_session.add(User(email="pending@example.com", password_hash="x"))
    release_connection(db_session)
    assert db_session.in_transaction()
    db_session.rollback()
    assert db_session.scalar(select(User).where(User.email == "pending@example.com")) is None
