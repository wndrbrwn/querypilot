"""업로드 파일의 이름/확장자/실제 내용(시그니처)을 검증합니다. 확장자만 믿지 않습니다."""

import io
import zipfile
from pathlib import PurePosixPath

from app.core.errors import AppError

ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # zip bomb 방지
MAX_ZIP_ENTRIES = 1000

_ZIP_MAGIC = b"PK\x03\x04"
_BINARY_MAGICS = (
    _ZIP_MAGIC,
    b"MZ",  # Windows 실행 파일
    b"%PDF",
    b"\x7fELF",
    b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",  # 구형 .xls / .doc (OLE)
    b"\x89PNG",
    b"GIF8",
    b"\xff\xd8\xff",  # JPEG
)


def safe_display_filename(name: str) -> str:
    """경로 성분과 제어문자를 제거한 표시용 파일명. 저장 경로로는 절대 쓰지 않습니다."""
    name = name.replace("\\", "/").split("/")[-1]
    name = "".join(ch for ch in name if ch.isprintable()).strip()
    if len(name) > 255:
        suffix = PurePosixPath(name).suffix[:20]
        name = name[: 255 - len(suffix)] + suffix
    return name or "upload"


def file_extension(filename: str) -> str:
    return PurePosixPath(filename).suffix.lower()


def _mismatch() -> AppError:
    return AppError(
        415, "FILE_CONTENT_MISMATCH", "파일 내용이 확장자와 일치하지 않습니다."
    )


def _macro() -> AppError:
    return AppError(415, "MACRO_FILE_NOT_ALLOWED", "매크로가 포함된 파일은 업로드할 수 없습니다.")


def _check_xlsx(data: bytes) -> None:
    if not data.startswith(_ZIP_MAGIC):
        raise _mismatch()
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            infos = zf.infolist()
            names = [i.filename for i in infos]
            if len(infos) > MAX_ZIP_ENTRIES:
                raise AppError(422, "FILE_TOO_COMPLEX", "파일 구조가 너무 복잡합니다.")
            if sum(i.file_size for i in infos) > MAX_UNCOMPRESSED_BYTES:
                raise AppError(422, "FILE_TOO_LARGE", "압축을 풀면 허용 크기를 초과합니다.")
    except zipfile.BadZipFile:
        raise _mismatch() from None
    lowered = [n.lower() for n in names]
    if any(n.endswith("vbaproject.bin") for n in lowered):
        raise _macro()
    if "[content_types].xml" not in lowered or not any(n.startswith("xl/") for n in lowered):
        raise _mismatch()


def _check_csv(data: bytes) -> None:
    if any(data.startswith(m) for m in _BINARY_MAGICS):
        raise _mismatch()
    if b"\x00" in data[:8192]:
        raise _mismatch()


def detect_kind(filename: str, data: bytes) -> str:
    """검증을 통과하면 'csv' 또는 'xlsx' 를 돌려주고, 아니면 AppError."""
    ext = file_extension(filename)
    if ext == ".xlsm":
        raise _macro()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(415, "UNSUPPORTED_FILE_TYPE", "CSV(.csv) 또는 Excel(.xlsx) 파일만 업로드할 수 있습니다.")
    if not data:
        raise AppError(422, "EMPTY_FILE", "빈 파일입니다.")
    if ext == ".xlsx":
        _check_xlsx(data)
        return "xlsx"
    _check_csv(data)
    return "csv"
