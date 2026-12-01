"""Identity lookup endpoint — auto-fill person data from Sercobaco/SRI (DATAGO)."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.services.identity_service import (
    IdentityDisabledError,
    IdentityLookupError,
    lookup_person,
)

router = APIRouter(prefix="/api/pos/identity", tags=["identity"])


@router.get("/lookup")
async def identity_lookup(
    id_type: str = Query(..., description="CED or RUC"),
    id_number: str = Query(..., description="Identification number"),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """
    Look up a person's data from the external DATAGO API.

    - CED → Sercobaco (name, address from civil registry)
    - RUC → SRI (company name, address from tax registry)

    Configuration comes from `system_config` (`datago_enabled`, `datago_api_key`,
    `datago_base_url`, `datago_endpoint_profile`, `datago_timeout_seconds`).
    With `datago_enabled` off, nothing is sent to the provider and the answer is
    503 — explicitly disabled, never a silent empty result.
    """
    try:
        person = await lookup_person(db, id_type.upper(), id_number)
    except IdentityDisabledError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except IdentityLookupError as e:
        raise HTTPException(status_code=502, detail=str(e))

    return {
        "found": True,
        "data": person.to_dict(),
    }
