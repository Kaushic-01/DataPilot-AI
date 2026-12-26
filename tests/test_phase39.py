from io import BytesIO
from zipfile import ZipFile

import pandas as pd
import pytest

from tools import upload_limits as limits
from tools.data_loader import load_data


def upload(raw, name="test.csv"):
    file = BytesIO(raw)
    file.name = name
    return file


@pytest.mark.parametrize("raw,name", [(b"", "a.csv"), (b"x\n1", "a.xlsx"),
                                      (b"x\n1", "a.txt"), (b"x\nprivate\x00", "a.csv"),
                                      (b"x,y\nprivate,2,3", "a.csv")])
def test_invalid_data(raw, name):
    with pytest.raises(limits.UploadError) as error:
        load_data(upload(raw, name))
    assert "private" not in str(error.value)


def test_csv_boundaries(monkeypatch):
    file = upload(b'id,name\n1,"one, two"\n2,"three\nfour"\n')
    monkeypatch.setattr(limits, "MAX_BYTES", len(file.getvalue()))
    monkeypatch.setattr(limits, "MAX_CELLS", 4)
    assert load_data(file).shape == (2, 2)
    monkeypatch.setattr(limits, "MAX_CELLS", 3)
    with pytest.raises(limits.UploadError):
        load_data(file)
    monkeypatch.setattr(limits, "MAX_BYTES", 1)
    with pytest.raises(limits.UploadError, match="25 MiB"):
        load_data(file)


def test_xlsx_limit(monkeypatch):
    file = upload(b"", "data.XLSX")
    pd.DataFrame({"sales": [1, 2]}).to_excel(file, index=False)
    assert load_data(file).sales.sum() == 3
    monkeypatch.setattr(limits, "MAX_ROWS", 1)
    with pytest.raises(limits.UploadError):
        load_data(file)
    monkeypatch.setattr(limits, "MAX_EXPANDED", 1)
    with pytest.raises(limits.UploadError, match="expanded"):
        load_data(file)


def test_reject_macro_part():
    file = upload(b"", "test.xlsx")
    with ZipFile(file, "w") as archive:
        for path in ("[Content_Types].xml", "xl/workbook.xml", "xl/vbaProject.bin"):
            archive.writestr(path, b"placeholder")
    with pytest.raises(limits.UploadError, match="macro-free"):
        load_data(file)
