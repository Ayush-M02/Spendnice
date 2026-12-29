"""Who someone is: users, sessions, passwords, emailed links and `CurrentUser`."""

from spendnice.modules.auth.cookie import (
    GOOGLE_FLOW_COOKIE,
    clear_google_flow_cookie,
    clear_session_cookie,
    read_session_cookie,
    set_session_cookie,
)
from spendnice.modules.auth.deps import (
    CurrentUser,
    ReadLimit,
    SignedIn,
    WriteLimit,
    get_current_user,
)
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
    purge_dead_rows,
    start_session,
)

__all__ = [
    "GOOGLE_FLOW_COOKIE",
    "AccountRecord",
    "CheckEmail",
    "CurrentUser",
    "ReadLimit",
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
    "get_current_user",
    "link_google_identity",
    "purge_dead_rows",
    "read_google_flow",
    "read_session_cookie",
    "require_current_password",
    "router",
    "set_session_cookie",
    "start_session",
]
