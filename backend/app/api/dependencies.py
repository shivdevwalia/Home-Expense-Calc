from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db, get_stream_db
from app.core.security import authenticated, authenticated_stream
from app.services.household import HouseholdService


def service(
    context=Depends(authenticated, scope="function"),
    db: Session = Depends(get_db, scope="function"),
):
    return HouseholdService(db, *context)


def stream_service(
    context=Depends(authenticated_stream, scope="request"),
    db: Session = Depends(get_stream_db, scope="request"),
):
    return HouseholdService(db, *context)
