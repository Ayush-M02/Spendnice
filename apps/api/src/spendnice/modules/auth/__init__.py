"""Who someone is: users, sessions, passwords, emailed links and `CurrentUser`."""

from spendnice.modules.auth.cookie import (
    GOOGLE_FLOW_COOKIE,
    clear_google_flow_cookie,
    clear_session_cookie,
    read_session_cookie,
    set_session_cookie,
)
from spendnice.modules.auth.deps import CurrentUser, SignedIn, WriteLimit
from spendnice.modules.auth.google_service import link_google_identity, read_google_flow
from spendnice.modules.auth.password_service import require_current_password
from spendnice.modules.auth.router import router
from spendnice.modules.auth.schemas import AccountRecord, CheckEmail, SignedInUser
from spendnice.modules.auth.service import (
    SignUpOutcome,
    account_record,
    create_user,
    delete_user,
    find_session_owner,
    find_user_id,
    mark_email_verified,
    purge_dead_rows,
    send_sign_up_email,
    start_session,
)

__all__ = [
    "GOOGLE_FLOW_COOKIE",
    "AccountRecord",
    "CheckEmail",
    "CurrentUser",
    "SignUpOutcome",
    "SignedIn",
    "SignedInUser",
    "WriteLimit",
    "account_record",
    "clear_google_flow_cookie",
    "clear_session_cookie",
    "create_user",
    "delete_user",
    "find_session_owner",
    "find_user_id",
    "link_google_identity",
    "mark_email_verified",
    "purge_dead_rows",
    "read_google_flow",
    "read_session_cookie",
    "require_current_password",
    "router",
    "send_sign_up_email",
    "set_session_cookie",
    "start_session",
]
