"""Demo mode for test servers: fictional accounts testers can switch between."""

from app.schemas.common import Email, RequestModel, ResponseModel


class DemoAccount(ResponseModel):
    email: str
    display_name: str
    role: str
    """What testing as this account shows, in a few words."""
    description: str


class DemoInfo(ResponseModel):
    enabled: bool
    accounts: list[DemoAccount]


class DemoSignIn(RequestModel):
    email: Email
