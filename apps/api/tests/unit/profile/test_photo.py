"""Making profile photos safe to keep and show."""

import io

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
