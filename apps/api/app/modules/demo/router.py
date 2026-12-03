"""Demo mode (test servers only). Lists the fictional seed accounts and signs testers in to them
without a password, so the owners can switch between member, moderator and administrator views.
Only accounts the seed script creates (all @example.test) can be used this way."""

from datetime import timedelta

from fastapi import APIRouter, Request, Response
from sqlalchemy import func, select

from app import audit
from app.config import get_settings
from app.db.models import User
from app.errors import ApiError
from app.modules.auth.router import finish_sign_in
from app.schemas.auth import SignedIn
from app.schemas.demo import DemoAccount, DemoInfo, DemoSignIn
from app.security import ratelimit
from app.security.sessions import Db
from app.seed import DEMO_ACCOUNTS

router = APIRouter(prefix="/demo", tags=["demo"])


def _accounts() -> list[DemoAccount]:
    return [
        DemoAccount(email=e, display_name=n, role=r, description=d) for e, n, r, d in DEMO_ACCOUNTS
    ]


@router.get("", response_model=DemoInfo, operation_id="getDemo")
def demo_info() -> DemoInfo:
    if not get_settings().demo_mode:
        return DemoInfo(enabled=False, accounts=[])
    return DemoInfo(enabled=True, accounts=_accounts())


@router.post("/sign-in", response_model=SignedIn, operation_id="demoSignIn")
def demo_sign_in(body: DemoSignIn, request: Request, response: Response, db: Db) -> SignedIn:
    allowed = {e for e, _, _, _ in DEMO_ACCOUNTS}
    email = body.email.strip().lower()
    if not get_settings().demo_mode or email not in allowed or not email.endswith("@example.test"):
        raise ApiError(404, "Demo sign-in isn't available.")
    peer = request.client.host if request.client else None
    ip = ratelimit.client_ip(request.headers.get("x-forwarded-for"), peer)
    ratelimit.enforce(db, f"demo:ip:{ip}", limit=60, window=timedelta(minutes=15))
    user = db.execute(select(User).where(func.lower(User.email) == email)).scalar_one_or_none()
    if user is None:
        raise ApiError(
            404, "That demo account doesn't exist yet. Ask for the demo data to be loaded."
        )
    audit.record(db, actor=user.id, action="demo.sign_in", target_type="user", target_id=user.id)
    return finish_sign_in(db, user, request, response)
