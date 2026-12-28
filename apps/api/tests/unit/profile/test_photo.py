"""Making profile photos safe to keep and show."""

import io
import random
import struct
import time
import zlib

import pytest
from PIL import Image
from tests.images import image_bytes, open_image

from spendnice.core.errors import ErrorCode, StatementImportError
from spendnice.modules.profile.photo import prepare_photo

ORIENTATION = 0x0112
GPS_INFO = 0x8825
ROTATED_90_CLOCKWISE = 6


def prepare(data: bytes) -> Image.Image:
    return open_image(prepare_photo(io.BytesIO(data)))


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "WEBP"])
def test_crops_to_a_small_square_webp(kind: str) -> None:
    photo = prepare(image_bytes((1600, 900), kind=kind))
    assert (photo.format, photo.size) == ("WEBP", (512, 512))


@pytest.mark.parametrize("size", [(1000, 3000), (3000, 1000), (1080, 2400)])
def test_tall_and_wide_photos_still_fill_the_square(size: tuple[int, int]) -> None:
    assert prepare(image_bytes(size)).size == (512, 512)


def test_keeps_palette_colours_when_shrinking() -> None:
    palette = io.BytesIO()
    open_image(image_bytes((1200, 1200), kind="PNG")).convert("P").save(palette, "PNG")
    photo = prepare(palette.getvalue()).convert("RGB")
    left, right = photo.getpixel((100, 256)), photo.getpixel((400, 256))
    assert isinstance(left, tuple)
    assert isinstance(right, tuple)
    # WebP is lossy, so near the colour, not exactly it.
    assert left[0] > 240 > max(left[1:])
    assert right[2] > 240 > max(right[:2])


def test_refuses_a_photo_just_over_the_pixel_limit() -> None:
    # 5,001 x 5,000 is 25,005,000 pixels, one row over the 25 million allowed.
    with pytest.raises(StatementImportError):
        prepare_photo(io.BytesIO(image_bytes((5_001, 5_000), kind="PNG")))
    assert prepare(image_bytes((5_000, 5_000), kind="PNG")).size == (512, 512)


def test_keeps_small_photos_small() -> None:
    assert prepare(image_bytes((300, 200))).size == (200, 200)


def test_removes_location_and_other_metadata() -> None:
    exif = Image.Exif()
    exif[GPS_INFO] = {1: "N", 2: (12.0, 58.0, 0.0)}
    exif[0x010F] = "Phone maker"
    photo = prepare(image_bytes(exif=exif))
    assert not photo.getexif()
    assert "exif" not in photo.info


def test_turns_photos_upright_before_dropping_the_orientation() -> None:
    exif = Image.Exif()
    exif[ORIENTATION] = ROTATED_90_CLOCKWISE
    # Red on the left, stored sideways: upright, the red half is on top.
    photo = prepare(image_bytes((600, 400), exif=exif)).convert("RGB")
    top, bottom = photo.getpixel((200, 20)), photo.getpixel((200, 380))
    assert isinstance(top, tuple)
    assert isinstance(bottom, tuple)
    assert top[0] > 200 > top[2]
    assert bottom[2] > 200 > bottom[0]


def test_keeps_transparency() -> None:
    assert prepare(image_bytes(kind="PNG", mode="RGBA")).mode == "RGBA"


@pytest.mark.parametrize(
    "data",
    [
        b"%PDF-1.7 not a photo",
        b"just some text, with commas",
        image_bytes(kind="GIF"),
        image_bytes()[:400],
    ],
    ids=["pdf", "text", "gif", "cut off"],
)
def test_refuses_anything_but_a_whole_photo(data: bytes) -> None:
    with pytest.raises(StatementImportError) as raised:
        prepare_photo(io.BytesIO(data))
    assert raised.value.code is ErrorCode.UNSUPPORTED_FILE


def test_refuses_huge_images_before_decoding_them() -> None:
    # 10,000 x 10,000 pixels of one colour compress to almost nothing.
    with pytest.raises(StatementImportError):
        prepare_photo(io.BytesIO(image_bytes((10_000, 10_000), kind="PNG")))


def _png_chunk(kind: bytes, data: bytes) -> bytes:
    body = kind + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))


def test_refuses_a_png_whose_text_inflates_to_gigabytes() -> None:
    png = image_bytes((8, 8), kind="PNG")
    bomb = _png_chunk(b"zTXt", b"note\x00\x00" + zlib.compress(b"a" * 200_000_000, 9))
    # After the header chunk, which is 8 + 25 bytes into the file.
    data = png[:33] + bomb + png[33:]
    assert len(data) < 1_000_000
    with pytest.raises(StatementImportError):
        prepare_photo(io.BytesIO(data))


def test_refuses_a_tiny_file_that_claims_billions_of_pixels_at_once() -> None:
    # A PNG header for 65,535 x 65,535 pixels, and nothing behind it.
    header = _png_chunk(b"IHDR", struct.pack(">IIBBBBB", 65_535, 65_535, 8, 2, 0, 0, 0))
    started = time.perf_counter()
    with pytest.raises(StatementImportError):
        prepare_photo(io.BytesIO(b"\x89PNG\r\n\x1a\n" + header))
    assert time.perf_counter() - started < 1


def test_a_photo_with_html_behind_it_comes_out_as_a_clean_image() -> None:
    payload = b"<script>alert(document.cookie)</script>"
    photo = prepare_photo(io.BytesIO(image_bytes() + payload))
    assert payload not in photo
    assert open_image(photo).format == "WEBP"


_EXIF = Image.Exif()
_EXIF[ORIENTATION] = ROTATED_90_CLOCKWISE
_EXIF[0x010F] = "Phone maker"
_SEEDS = (
    image_bytes((64, 48), exif=_EXIF),
    image_bytes((64, 48), kind="PNG", mode="RGBA"),
    image_bytes((64, 48), kind="WEBP", exif=_EXIF),
)


def _damaged(rng: random.Random) -> bytes:
    data = bytearray(rng.choice(_SEEDS))
    for _ in range(rng.randint(1, 8)):
        at, roll = rng.randrange(len(data)), rng.random()
        if roll < 0.6:
            data[at] = rng.randrange(256)
        elif roll < 0.8:
            del data[at : at + rng.randint(1, 16)]
        else:
            data[at:at] = rng.randbytes(rng.randint(1, 16))
    return bytes(data)


def test_a_damaged_photo_is_refused_never_an_error() -> None:
    # Seeded, so a failure repeats. Before the fix, about 1 in 100 of these raised something
    # Pillow-specific, such as SyntaxError for a broken PNG chunk, which became a 500.
    rng = random.Random(2026)
    outcomes: set[str] = set()
    for _ in range(3000):
        try:
            open_image(prepare_photo(io.BytesIO(_damaged(rng))))
            outcomes.add("photo")
        except StatementImportError as refused:
            outcomes.add(refused.code)
    assert outcomes == {"photo", ErrorCode.UNSUPPORTED_FILE}
