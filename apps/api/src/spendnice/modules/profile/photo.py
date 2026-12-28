"""Turn an uploaded image into a small, square profile photo with no metadata."""

import io
import struct
import warnings
from typing import IO

from PIL import Image, ImageOps

from spendnice.core.errors import ErrorCode, StatementImportError
from spendnice.core.file_types import PROFILE_PHOTO_TYPES, require_file_type
from spendnice.core.limits import MAX_PROFILE_PHOTO_PIXELS, PROFILE_PHOTO_SIDE_PX

PHOTO_CONTENT_TYPE = "image/webp"
_QUALITY = 85
_FORMATS = ("JPEG", "PNG", "WEBP")


def prepare_photo(file: IO[bytes]) -> bytes:
    """Return the photo as WebP, upright and cropped square, or raise `UNSUPPORTED_FILE`.

    Encoding a new image drops EXIF, GPS and anything else hidden in the original. Slow
    enough to run in a thread.
    """
    require_file_type(file, PROFILE_PHOTO_TYPES)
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
    # Shrink first, in place: a JPEG decodes straight at a fraction of its size, and every
    # step below copies only a small image. A 50 MP photo otherwise took 400 MB.
    working = 2 * PROFILE_PHOTO_SIDE_PX
    image.thumbnail((working, working), Image.Resampling.LANCZOS)
    # Phones store photos sideways and say which way is up in EXIF, which is about to go.
    upright = ImageOps.exif_transpose(image)
    mode = "RGBA" if upright.has_transparency_data else "RGB"
    side = min(PROFILE_PHOTO_SIDE_PX, upright.width, upright.height)
    square = ImageOps.fit(upright.convert(mode), (side, side), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    square.save(output, "WEBP", quality=_QUALITY)
    return output.getvalue()


def _unreadable(reason: str) -> StatementImportError:
    return StatementImportError(reason, code=ErrorCode.UNSUPPORTED_FILE)
