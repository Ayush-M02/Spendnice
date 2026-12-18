"""Images made in memory for upload tests."""

import io

from PIL import Image


def image_bytes(
    size: tuple[int, int] = (800, 600),
    *,
    kind: str = "JPEG",
    mode: str = "RGB",
    exif: Image.Exif | None = None,
) -> bytes:
    """An image with a red left half and a blue right half, so rotation can be seen."""
    image = Image.new(mode, size, "blue")
    image.paste("red", (0, 0, size[0] // 2, size[1]))
    if mode == "RGBA":
        image.putalpha(128)
    output = io.BytesIO()
    image.save(output, kind, **({"exif": exif} if exif is not None else {}))
    return output.getvalue()


def open_image(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image
