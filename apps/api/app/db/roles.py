"""Database roles.

`OWNER_ROLE` owns the schema and runs migrations. `APP_ROLE` is what the API
and worker connect as: it is not the owner, so row-level security applies to
it, and it may only INSERT and SELECT on the audit log.
"""

from typing import Final

OWNER_ROLE: Final = "rise20_owner"
APP_ROLE: Final = "rise20_app"
