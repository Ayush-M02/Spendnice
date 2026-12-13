"""Every size, cap and boundary in one place. The web reads the ones it needs from /config."""

from datetime import date
from typing import Final

MIB: Final = 1024 * 1024

EARLIEST_TRANSACTION_DATE: Final = date(2026, 9, 1)
MAX_TRANSACTION_PAISE: Final = 1_00_00_000 * 100  # ₹1,00,00,000

# Upload sizes (SECURITY.md §5)
MAX_STATEMENT_BYTES: Final = 10 * MIB
MAX_ATTACHMENT_BYTES: Final = 5 * MIB
MAX_PROFILE_PHOTO_BYTES: Final = 2 * MIB

# Request bodies. Uploads get 1 MiB on top of the file for the multipart wrapping.
# Keep in step with the Caddyfile.
MAX_BODY_BYTES: Final = 1 * MIB
MAX_ATTACHMENT_BODY_BYTES: Final = MAX_ATTACHMENT_BYTES + MIB
MAX_STATEMENT_BODY_BYTES: Final = MAX_STATEMENT_BYTES + MIB

MAX_PAGE_SIZE: Final = 100

SIGNED_URL_TTL_SECONDS: Final = 60
SLOW_QUERY_MS: Final = 500
MAX_PROFILE_PHOTO_BODY_BYTES: Final = MAX_PROFILE_PHOTO_BYTES + MIB
