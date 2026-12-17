"""Who someone is: users, sessions, passwords, emailed links and `CurrentUser`."""

from spendnice.modules.auth.deps import CurrentUser, SignedIn, WriteLimit
from spendnice.modules.auth.router import router
from spendnice.modules.auth.schemas import CheckEmail, SignedInUser
from spendnice.modules.auth.service import (
    SignUpOutcome,
    create_user,
    mark_email_verified,
    purge_dead_rows,
    send_sign_up_email,
)

__all__ = [
    "CheckEmail",
    "CurrentUser",
    "SignUpOutcome",
    "SignedIn",
    "SignedInUser",
    "WriteLimit",
    "create_user",
    "mark_email_verified",
    "purge_dead_rows",
    "router",
    "send_sign_up_email",
]
