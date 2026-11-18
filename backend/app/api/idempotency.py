import hashlib
from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select

from app.api.dependencies import service
from app.models.tables import OperationReceipt
from app.services.household import HouseholdService, serial


@dataclass
class WriteContext:
    service: HouseholdService
    key: str | None
    request_hash: str

    def run(self, operation):
        if self.key is None:
            result = operation()
            return result if result is not None else {"ok": True}
        s = self.service
        s.lock()
        existing = s.db.scalar(
            select(OperationReceipt).where(
                OperationReceipt.household_id == s.scope, OperationReceipt.key == self.key
            )
        )
        if existing:
            if existing.request_hash != self.request_hash:
                raise HTTPException(
                    409, "An idempotency key cannot be reused for different changes"
                )
            return existing.result
        result = operation()
        result = serial(result if result is not None else {"ok": True})
        s.db.add(
            OperationReceipt(
                household_id=s.scope, key=self.key, request_hash=self.request_hash, result=result
            )
        )
        s.db.flush()
        return result


async def write_context(request: Request, s: HouseholdService = Depends(service, scope="function")):
    key = request.headers.get("idempotency-key")
    if key:
        try:
            key = str(UUID(key))
        except ValueError:
            raise HTTPException(422, "Use a UUID idempotency key") from None
    raw = (
        request.method.encode()
        + request.url.path.encode()
        + request.url.query.encode()
        + await request.body()
    )
    return WriteContext(s, key, hashlib.sha256(raw).hexdigest())
