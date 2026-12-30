"""The rows of a list, whatever it comes in: Excel, CSV or pasted cells."""

import csv
import io
import zipfile

from flask_babel import gettext as _
from openpyxl import load_workbook

#: Rows of one list. More than this goes in several.
MAX_ROWS = 2000
MAX_COLUMNS = 50
#: What the file weighs, and what it weighs once unpacked.
MAX_BYTES = 5 * 1024 * 1024
MAX_UNPACKED = 50 * 1024 * 1024


class SheetError(ValueError):
    """The list cannot be read. Its text is for the person."""


def rows_of(data: bytes) -> list[list[str]]:
    """Every row, the empty ones included, so that their numbers are those
    the person sees in the file."""
    if len(data) > MAX_BYTES:
        raise SheetError(_("The file is too big."))
    rows = _excel(data) if data.startswith(b"PK") else _text(data)
    if len(rows) > MAX_ROWS + 1:
        raise SheetError(
            _("There are more than %(number)d rows. Split the list.", number=MAX_ROWS)
        )
    return rows


def _excel(data: bytes) -> list[list[str]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as packed:
            if sum(part.file_size for part in packed.infolist()) > MAX_UNPACKED:
                raise SheetError(_("The file is too big."))
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        try:
            sheet = book.worksheets[0]
            cells = sheet.iter_rows(
                max_row=MAX_ROWS + 2, max_col=MAX_COLUMNS, values_only=True
            )
            rows = [[_cell(value) for value in row] for row in cells]
        finally:
            book.close()
    except SheetError:
        raise
    except Exception as error:
        # openpyxl raises whatever it trips on in a broken file.
        raise SheetError(_("That file cannot be read as a spreadsheet.")) from error
    while rows and not any(rows[-1]):
        rows.pop()
    return rows


def _text(data: bytes) -> list[list[str]]:
    if b"\0" in data:
        raise SheetError(_("Use an Excel file (.xlsx) or a CSV."))
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # What Excel writes on Windows when it saves a CSV.
        text = data.decode("cp1252", errors="replace")
    first = next((line for line in text.splitlines() if line.strip()), "")
    mark = max("\t;,", key=first.count)
    try:
        rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=mark))
    except csv.Error as error:
        raise SheetError(_("That file cannot be read as a spreadsheet.")) from error
    return [[_cell(value) for value in row[:MAX_COLUMNS]] for row in rows]


def _cell(value) -> str:
    return "" if value is None else " ".join(str(value).split())
