from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.security import authenticated
from app.services.household import HouseholdService


def service(
    context=Depends(authenticated, scope="function"),
    db: Session = Depends(get_db, scope="function"),
):
    return HouseholdService(db, *context)
