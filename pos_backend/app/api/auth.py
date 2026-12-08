"""Auth endpoints — login with PIN."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.company import CompanyInfo
from app.schemas import ErrorResponse, LoginRequest, LoginResponse, UserResponse
from app.services.auth_service import authenticate_user, create_access_token

router = APIRouter(prefix="/api/pos/auth", tags=["auth"])


def _location_name(company: CompanyInfo | None) -> str:
    """Station label for the POS: ``COMMERCIAL_NAME · CITY``.

    This used to be the hardcoded schema default (``"NEOGAS"``), so every
    station showed the same name on the shift-open screen. The value now comes
    from `company_info` — `commercial_name` plus `city`, which is what already
    differs between branches (NARANJAL / PAUTE).

    Empty string when there is no company row: the UI renders "—" instead of
    inventing a name.
    """
    if not company:
        return ""
    commercial = (company.commercial_name or company.name or "").strip()
    city = (company.city or "").strip()
    # dict.fromkeys keeps the order and drops a repeated label
    # (e.g. commercial_name == city).
    return " · ".join(dict.fromkeys(p for p in (commercial, city) if p))


@router.post(
    "/login",
    response_model=LoginResponse,
    responses={401: {"model": ErrorResponse}},
)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate a user with username and PIN. Returns a JWT token."""
    user = await authenticate_user(db, body.username, body.pin)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales inválidas",
        )

    token = create_access_token(user.user_id, user.username)
    company = (
        await db.execute(select(CompanyInfo).limit(1))
    ).scalar_one_or_none()
    return LoginResponse(
        access_token=token,
        expires_in=28800,
        user=UserResponse(
            user_id=user.user_id,
            name=user.name,
            role=user.role.code if user.role else "DISPATCHER",
            location_name=_location_name(company),
        ),
    )
