"""Decide what an upload is from its bytes. Extensions and MIME types are ignored."""

import codecs
import zipfile
from enum import StrEnum
from typing import IO, Final

import filetype

from spendnice.core.errors import ErrorCode, StatementImportError

_HEADER_BYTES = 8192
_OLE2_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")


class FileType(StrEnum):
    PDF = "pdf"
    CSV = "csv"
    XLS = "xls"
    XLSX = "xlsx"
    JPEG = "jpeg"
    PNG = "png"
    WEBP = "webp"
    HEIC = "heic"


STATEMENT_TYPES: Final = frozenset({FileType.PDF, FileType.CSV, FileType.XLS, FileType.XLSX})
PROFILE_PHOTO_TYPES: Final = frozenset({FileType.JPEG, FileType.PNG, FileType.WEBP})
ATTACHMENT_TYPES: Final = PROFILE_PHOTO_TYPES | {FileType.HEIC, FileType.PDF}

# What to store and serve each type as, and the extension for a download's name.
MIME_TYPES: Final = {
    FileType.PDF: "application/pdf",
    FileType.CSV: "text/csv",
    FileType.XLS: "application/vnd.ms-excel",
    FileType.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    FileType.JPEG: "image/jpeg",
    FileType.PNG: "image/png",
    FileType.WEBP: "image/webp",
    FileType.HEIC: "image/heic",
}
EXTENSIONS: Final = {kind: "jpg" if kind is FileType.JPEG else kind.value for kind in FileType}

_IMAGE_MIME_TYPES: Final = {
    "image/jpeg": FileType.JPEG,
    "image/png": FileType.PNG,
    "image/webp": FileType.WEBP,
    "image/heic": FileType.HEIC,
}


def require_file_type(file: IO[bytes], allowed: frozenset[FileType]) -> FileType:
    """Return the file's real type, or raise if it is unknown or not allowed here."""
    # Opening a ZIP is the slowest check and the easiest to attack, so only when it may pass.
    found = sniff_file_type(file, open_zip=FileType.XLSX in allowed)
    if found is None or found not in allowed:
        raise StatementImportError(
            "file type not allowed",
            code=ErrorCode.UNSUPPORTED_FILE,
            meta={"detected": found},
        )
    return found


def sniff_file_type(file: IO[bytes], *, open_zip: bool = True) -> FileType | None:
    """Identify a seekable file by content, leaving it rewound to the start.

    With `open_zip=False` a ZIP is not opened to look for a workbook, and counts as unknown.
    """
    file.seek(0)
    header = file.read(_HEADER_BYTES)
    file.seek(0)
    try:
        return _sniff(header, file, open_zip=open_zip)
    finally:
        file.seek(0)


def _sniff(header: bytes, file: IO[bytes], *, open_zip: bool) -> FileType | None:
    if header.startswith(b"%PDF-"):
        return FileType.PDF
    if header.startswith(_OLE2_MAGIC):
        return FileType.XLS
    if header.startswith(b"PK\x03\x04"):
        return FileType.XLSX if open_zip and _is_xlsx(file) else None
    image = filetype.guess(header)
    if image is not None:
        return _IMAGE_MIME_TYPES.get(image.mime)
    return FileType.CSV if _is_delimited_text(file) else None


def _is_xlsx(file: IO[bytes]) -> bool:
    try:
        with zipfile.ZipFile(file) as archive:
            names = set(archive.namelist())
    # A crafted archive also raises these: an unknown ZIP version, a name that is not UTF-8.
    except (zipfile.BadZipFile, NotImplementedError, UnicodeDecodeError, ValueError, EOFError):
        return False
    # Word and PowerPoint files also have [Content_Types].xml; macro workbooks are refused.
    has_workbook = {"[Content_Types].xml", "xl/workbook.xml"} <= names
    return has_workbook and "xl/vbaProject.bin" not in names


def _is_delimited_text(file: IO[bytes]) -> bool:
    data = file.read()
    is_utf16 = data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE))
    try:
        text = data.decode("utf-16" if is_utf16 else "utf-8-sig")
    except UnicodeDecodeError:
        return False
    return bool(text.strip()) and "\x00" not in text and any(sep in text for sep in ",;\t|")
