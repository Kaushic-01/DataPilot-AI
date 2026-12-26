"""Shared admission checks for tabular uploads. Never echo file contents."""
import csv
from io import TextIOWrapper
from zipfile import BadZipFile, ZipFile

import pandas as pd

MAX_BYTES = 25 * 1024**2
MAX_EXPANDED = 100 * 1024**2
MAX_ROWS = 100_000
MAX_COLUMNS = 200
MAX_CELLS = 2_000_000
SIZE_HINT = "Use up to 100,000 rows, 200 columns and 2 million cells."


class UploadError(ValueError):
    """Only fixed, public messages may be displayed by the UI."""


def check_csv(file):
    text = TextIOWrapper(file, encoding="utf-8-sig", newline="")
    try:
        width = rows = 0
        for row in csv.reader(text, strict=True):
            if not row:
                continue
            if len(row) > MAX_COLUMNS or (width and len(row) > width):
                raise UploadError("Check the CSV header and column count. " + SIZE_HINT)
            if any("\x00" in field for field in row):
                raise UploadError("Save the table as a UTF-8 CSV without null characters.")
            if not width:
                width = len(row)
                continue
            rows += 1
            if rows > MAX_ROWS or rows * width > MAX_CELLS:
                raise UploadError(SIZE_HINT)
    finally:
        text.detach()
        file.seek(0)


def check_excel(file):
    with ZipFile(file) as archive:
        parts = archive.infolist()
        if len(parts) > 2000 or sum(p.file_size for p in parts) > MAX_EXPANDED:
            raise UploadError("Workbook exceeds 100 MiB expanded or 2,000 parts. Export one sheet as CSV.")
        names = {p.filename.lower() for p in parts}
        if not {"[content_types].xml", "xl/workbook.xml"} <= names:
            raise UploadError("Use a valid XLSX workbook.")
        if any(p.flag_bits & 1 or p.filename.lower().endswith("vbaproject.bin") for p in parts):
            raise UploadError("Export a macro-free, unencrypted XLSX or CSV.")
    file.seek(0)


def read_frame(file, **options):
    file.seek(0, 2)
    size = file.tell()
    file.seek(0)
    if not 0 < size <= MAX_BYTES:
        raise UploadError("Choose a non-empty file up to 25 MiB.")
    name = file.name.lower()
    try:
        if name.endswith(".csv"):
            check_csv(file)
            frame = pd.read_csv(file, compression=None, nrows=MAX_ROWS + 1, **options)
        elif name.endswith(".xlsx"):
            check_excel(file)
            with pd.ExcelFile(file, engine="openpyxl") as book:
                width = len(pd.read_excel(book, nrows=0).columns)
                if width > MAX_COLUMNS:
                    raise UploadError(SIZE_HINT)
                limit = min(MAX_ROWS, MAX_CELLS // max(1, width))
                frame = pd.read_excel(book, nrows=limit + 1, **options)
        else:
            raise UploadError("Choose a CSV or XLSX file.")
    except UploadError:
        raise
    except (BadZipFile, ValueError, csv.Error, KeyError, OSError, EOFError):
        raise UploadError("Cannot read this file. Export a fresh UTF-8 CSV or XLSX workbook.") from None
    if len(frame) > MAX_ROWS or len(frame.columns) > MAX_COLUMNS or frame.size > MAX_CELLS:
        raise UploadError(SIZE_HINT)
    return frame
