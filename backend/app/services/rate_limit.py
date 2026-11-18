from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.security import digest
from app.models.tables import RateWindow


def limit(db: Session, key: str, maximum: int = 30, seconds: int = 900):
    current = datetime.now(UTC)
    window = datetime.fromtimestamp(int(current.timestamp()) // seconds * seconds, UTC)
    identifier = digest(key + window.isoformat())
    statement = insert(RateWindow).values(key=identifier, starts_at=window, count=1)
    statement = statement.on_conflict_do_update(
        index_elements=[RateWindow.key], set_={"count": RateWindow.count + 1}
    ).returning(RateWindow.count)
    attempts = db.scalar(statement)
    # Persist throttles even when the subsequent auth request fails.
    db.commit()
    if attempts > maximum:
        raise HTTPException(429, "Too many attempts. Try again later.")
