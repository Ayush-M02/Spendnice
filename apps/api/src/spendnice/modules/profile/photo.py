"""Turn an uploaded image into a small, square profile photo with no metadata."""

import io
import math
import struct
import warnings
from typing import IO

from PIL import Image, ImageOps

from spendnice.core.errors import ErrorCode, StatementImportError
from spendnice.core.file_types import PROFILE_PHOTO_TYPES, require_file_type
from spendnice.core.limits import (
    MAX_JPEG_SCANS,
    MAX_PROFILE_PHOTO_PIXELS,
    PROFILE_PHOTO_SIDE_PX,
)

PHOTO_CONTENT_TYPE = "image/webp"
_QUALITY = 85
_FORMATS = ("JPEG", "PNG", "WEBP")


def prepare_photo(file: IO[bytes]) -> bytes:
    """Return the photo as WebP, upright and cropped square, or raise `UNSUPPORTED_FILE`.

    Encoding a new image drops EXIF, GPS and anything else hidden in the original. Slow
    enough to run in a thread.
    """
    require_file_type(file, PROFILE_PHOTO_TYPES)
    # Counted in the bytes, before the decoder sees them.
    if file.read().count(b"\xff\xda") > MAX_JPEG_SCANS:
        raise _unreadable("too many scans")
    file.seek(0)
    try:
        with warnings.catch_warnings():
            # Corrupt EXIF only warns, and is dropped anyway. Not for the logs.
            warnings.simplefilter("ignore", UserWarning)
            # Pillow only warns about some oversized images. Refuse them all.
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            # Only the decoders for the types allowed, whatever else the bytes look like.
            with Image.open(file, formats=_FORMATS) as image:
                # The header gives the size before any pixels are decoded.
                if image.width * image.height > MAX_PROFILE_PHOTO_PIXELS:
                    raise _unreadable("too many pixels")
                return _encode(image)
    # What Pillow raised for broken files when fuzzed (tests/unit/profile/test_photo.py): a
    # PNG chunk or EXIF block it cannot parse gives SyntaxError, struct.error or TypeError.
    except (
        OSError,
        ValueError,
        SyntaxError,
        struct.error,
        TypeError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise _unreadable("image could not be decoded") from exc


def _encode(image: Image.Image) -> bytes:
    # Small copies only: a 50 MP photo once took 590 to 970 MB here. A JPEG decodes straight
    # at a fraction of its size, as long as its short side stays at least twice the photo's.
    short = min(image.size)
    scale = min(1.0, 2 * PROFILE_PHOTO_SIDE_PX / short)
    image.draft(None, (math.ceil(image.width * scale), math.ceil(image.height * scale)))
    # The middle square, the same whichever way is up, so before turning it upright.
    side = min(image.size)
    left, top = (image.width - side) // 2, (image.height - side) // 2
    square = image.crop((left, top, left + side, top + side))
    mode = "RGBA" if square.has_transparency_data else "RGB"
    final = min(PROFILE_PHOTO_SIDE_PX, side)
    # Palette images resize by nearest neighbour, so they get their colours first.
    if square.mode == "P":
        square = square.convert(mode)
    square = square.resize((final, final), Image.Resampling.LANCZOS).convert(mode)
    # Phones store photos sideways and say which way is up in EXIF, which is about to go.
    upright = ImageOps.exif_transpose(square)
    output = io.BytesIO()
    upright.save(output, "WEBP", quality=_QUALITY)
    return output.getvalue()


def _unreadable(reason: str) -> StatementImportError:
    return StatementImportError(reason, code=ErrorCode.UNSUPPORTED_FILE)
