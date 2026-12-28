import io
import zipfile

import pytest

from spendnice.core.errors import ErrorCode, StatementImportError
from spendnice.core.file_types import (
    ATTACHMENT_TYPES,
    PROFILE_PHOTO_TYPES,
    STATEMENT_TYPES,
    FileType,
    require_file_type,
    sniff_file_type,
)

PNG = b"\x89PNG\r\n\x1a\n" + bytes(32)


def archive(*names: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as file:
        for name in names:
            file.writestr(name, "x")
    return buffer.getvalue()


WORKBOOK = ("[Content_Types].xml", "xl/workbook.xml")


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        (b"%PDF-1.7\n...", FileType.PDF),
        (bytes.fromhex("D0CF11E0A1B11AE1") + bytes(100), FileType.XLS),
        (archive(*WORKBOOK), FileType.XLSX),
        (PNG, FileType.PNG),
        (b"\xff\xd8\xff\xe0" + bytes(32), FileType.JPEG),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 " + bytes(32), FileType.WEBP),
        (b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic", FileType.HEIC),
        (b"Date,Amount\n01/12/2026,450\n", FileType.CSV),
        ("Date;राशि\n".encode("utf-8-sig"), FileType.CSV),
        ("Date\tAmount\n".encode("utf-16"), FileType.CSV),
        (archive("[Content_Types].xml", "word/document.xml"), None),
        (archive(*WORKBOOK, "xl/vbaProject.bin"), None),
        (b"PK\x03\x04 not really a zip", None),
        (b"MZ\x90\x00" + bytes(64), None),
        (b"a,b\x00c", None),
        (b"caf\xe9,1", None),
        (b"just words", None),
        (b"", None),
    ],
)
def test_identifies_files_by_content(data: bytes, expected: FileType | None) -> None:
    file = io.BytesIO(data)
    assert sniff_file_type(file) == expected
    assert file.tell() == 0


def test_only_allowed_types_pass() -> None:
    assert require_file_type(io.BytesIO(PNG), ATTACHMENT_TYPES) is FileType.PNG
    with pytest.raises(StatementImportError) as caught:
        require_file_type(io.BytesIO(PNG), STATEMENT_TYPES)
    assert caught.value.code is ErrorCode.UNSUPPORTED_FILE
    assert FileType.PDF not in PROFILE_PHOTO_TYPES


def _patched(data: bytes, marker: bytes, offset: int, value: bytes) -> bytes:
    patched = bytearray(data)
    at = patched.find(marker) + offset
    patched[at : at + len(value)] = value
    return bytes(patched)


_CENTRAL = b"PK\x01\x02"


@pytest.mark.parametrize(
    "data",
    [
        # Python's zipfile raises NotImplementedError for an unknown ZIP version.
        _patched(archive(*WORKBOOK), _CENTRAL, 6, b"\xff\x00"),
        # And UnicodeDecodeError for a name flagged UTF-8 that is not.
        _patched(_patched(archive("ab"), _CENTRAL, 8, b"\x00\x08"), _CENTRAL, 46, b"\xff\xfe"),
    ],
    ids=["unknown version", "name not utf-8"],
)
def test_a_crafted_zip_is_unknown_not_an_error(data: bytes) -> None:
    assert sniff_file_type(io.BytesIO(data)) is None


def test_a_zip_is_not_opened_where_workbooks_are_not_allowed() -> None:
    workbook = io.BytesIO(archive(*WORKBOOK))
    assert require_file_type(workbook, STATEMENT_TYPES) is FileType.XLSX
    assert sniff_file_type(workbook, open_zip=False) is None
    with pytest.raises(StatementImportError):
        require_file_type(workbook, ATTACHMENT_TYPES)
