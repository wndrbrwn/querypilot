"""CSV / Excel 파싱. 행·열·셀 수 상한을 강제합니다. 수식은 계산하지 않고 저장된 값만 읽습니다."""

import io
import logging
from dataclasses import dataclass

import pandas as pd

from app.core.errors import AppError

logger = logging.getLogger(__name__)

MAX_ROWS = 50_000
MAX_COLUMNS = 60
MAX_CELLS = 1_000_000
MAX_SHEETS = 10

CSV_NA_VALUES = ["", "NULL", "null", "NaN", "nan", "N/A", "n/a", "NA"]


@dataclass
class ParsedTable:
    name: str  # CSV 는 빈 문자열, Excel 은 시트 이름
    df: pd.DataFrame
    from_csv: bool


def _parse_error() -> AppError:
    return AppError(422, "PARSE_ERROR", "파일을 읽을 수 없습니다. 형식을 확인해 주세요.")


def _check_limits(df: pd.DataFrame) -> None:
    if df.shape[0] > MAX_ROWS:
        raise AppError(422, "TOO_MANY_ROWS", f"행은 최대 {MAX_ROWS:,}개까지 업로드할 수 있습니다.")
    if df.shape[1] > MAX_COLUMNS:
        raise AppError(422, "TOO_MANY_COLUMNS", f"컬럼은 최대 {MAX_COLUMNS}개까지 업로드할 수 있습니다.")
    if df.shape[0] * df.shape[1] > MAX_CELLS:
        raise AppError(422, "TOO_MANY_CELLS", "데이터가 너무 큽니다. 행이나 컬럼을 줄여 주세요.")


def _decode_csv(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise AppError(422, "INVALID_ENCODING", "지원하지 않는 문자 인코딩입니다. UTF-8로 저장해 주세요.")


def _sniff_delimiter(text: str) -> str:
    """첫 줄에서 가장 많이 나오는 구분자를 고릅니다. 동률이면 쉼표."""
    first = next((line for line in text.splitlines() if line.strip()), "")
    counts = {d: first.count(d) for d in ",;\t|"}
    best = max(counts, key=lambda d: (counts[d], d == ","))
    return best if counts[best] else ","


def parse_csv(data: bytes) -> list[ParsedTable]:
    text = _decode_csv(data)
    try:
        df = pd.read_csv(
            io.StringIO(text),
            sep=_sniff_delimiter(text),
            dtype=str,  # 선행 0(전화번호, 우편번호) 보존을 위해 문자열로 읽고 직접 타입을 추론합니다
            keep_default_na=False,
            na_values=CSV_NA_VALUES,
            nrows=MAX_ROWS + 1,
            index_col=False,
        )
    except AppError:
        raise
    except Exception:
        logger.warning("csv parse failed", exc_info=True)
        raise _parse_error() from None
    _check_limits(df)
    df = df.dropna(how="all")
    if df.empty:
        raise AppError(422, "EMPTY_FILE", "읽을 수 있는 데이터가 없습니다.")
    return [ParsedTable(name="", df=df, from_csv=True)]


def parse_xlsx(data: bytes) -> list[ParsedTable]:
    try:
        xf = pd.ExcelFile(io.BytesIO(data), engine="openpyxl")
        sheet_names = list(xf.sheet_names)
        if len(sheet_names) > MAX_SHEETS:
            raise AppError(422, "TOO_MANY_SHEETS", f"시트는 최대 {MAX_SHEETS}개까지 업로드할 수 있습니다.")
        tables: list[ParsedTable] = []
        for sheet in sheet_names:
            df = pd.read_excel(xf, sheet_name=sheet, nrows=MAX_ROWS + 1, dtype_backend="numpy_nullable")
            _check_limits(df)
            df = df.dropna(how="all").dropna(axis=1, how="all")
            if df.empty or df.shape[1] == 0:
                continue
            tables.append(ParsedTable(name=str(sheet), df=df, from_csv=False))
    except AppError:
        raise
    except Exception:
        logger.warning("xlsx parse failed", exc_info=True)
        raise _parse_error() from None
    if not tables:
        raise AppError(422, "EMPTY_FILE", "읽을 수 있는 데이터가 없습니다.")
    return tables


def parse(kind: str, data: bytes) -> list[ParsedTable]:
    return parse_csv(data) if kind == "csv" else parse_xlsx(data)
