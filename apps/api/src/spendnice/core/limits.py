"""Every size, cap and boundary in one place. The web reads the ones it needs from /config."""

from datetime import date, timedelta
from typing import Final

MIB: Final = 1024 * 1024

EARLIEST_TRANSACTION_DATE: Final = date(2026, 9, 1)
MAX_TRANSACTION_PAISE: Final = 1_00_00_000 * 100  # ₹1,00,00,000
MAX_DESCRIPTION_CHARS: Final = 140
# Emergency fund inputs: essentials, savings and the monthly contribution.
MAX_SAVINGS_PAISE: Final = 10_00_00_000 * 100  # ₹10,00,00,000
# Deleted transactions can be restored (Undo) until the daily purge, this long after.
DELETED_TRANSACTION_RETENTION: Final = timedelta(days=30)
TRANSACTIONS_PAGE_SIZE: Final = 10
# How many of a category's transactions show beside the donut.
CATEGORY_DETAIL_TRANSACTIONS: Final = 5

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

MAX_EMAIL_CHARS: Final = 254
MAX_FULL_NAME_CHARS: Final = 80
MAX_CITY_CHARS: Final = 60
# The name typed for an Others or Other income transaction.
MAX_OTHER_NAME_CHARS: Final = 40
MAX_USER_AGENT_CHARS: Final = 200
MIN_PASSWORD_CHARS: Final = 12
MAX_PASSWORD_CHARS: Final = 128

# A body that has not arrived by now is dropped, and only its first part is held in memory.
UPLOAD_SECONDS: Final = 60
UPLOAD_MEMORY_BYTES: Final = MIB
# All of one person's receipts together.
MAX_RECEIPT_STORAGE_BYTES: Final = 200 * MIB
# A photo waits this long for the one decoding before it.
PHOTO_WAIT_SECONDS: Final = 30
# A progressive JPEG has about ten scans; thousands only make decoding slow.
MAX_JPEG_SCANS: Final = 100
# Rows in one CSV or data export.
MAX_EXPORT_ROWS: Final = 50_000
# No single statement may hold a database connection longer.
STATEMENT_TIMEOUT_MS: Final = 10_000

SIGNED_URL_TTL_SECONDS: Final = 60
SLOW_QUERY_MS: Final = 500
MAX_PROFILE_PHOTO_BODY_BYTES: Final = MAX_PROFILE_PHOTO_BYTES + MIB
# Larger images are refused before they are decoded (SECURITY.md §5.13). A WebP decodes at
# about 15 bytes a pixel, so this one took 390 MB; phone photos under 2 MB are smaller.
MAX_PROFILE_PHOTO_PIXELS: Final = 25_000_000
PROFILE_PHOTO_SIDE_PX: Final = 512

# Sessions and lockout (SECURITY.md §2)
SESSION_IDLE: Final = timedelta(days=7)
SESSION_LIFETIME: Final = timedelta(days=30)
SESSION_LIFETIME_UNREMEMBERED: Final = timedelta(hours=24)
MAX_FAILED_SIGN_INS: Final = 10
SIGN_IN_LOCK: Final = timedelta(minutes=15)

# Live sync (SECURITY.md §8)
MAX_LIVE_SOCKETS_PER_USER: Final = 10  # in one API process
MAX_LIVE_MESSAGE_CHARS: Final = 1024  # clients have nothing to say
# How often a quiet socket checks its session and says that it is still there.
# The web app gives up on a socket after a little over two of these (lib/useLiveSync.ts).
LIVE_HEARTBEAT_SECONDS: Final = 30

# Emailed links (SECURITY.md §2)
VERIFY_LINK_LIFETIME: Final = timedelta(hours=24)
RESET_LINK_LIFETIME: Final = timedelta(hours=1)
CHANGE_EMAIL_LINK_LIFETIME: Final = timedelta(hours=24)
