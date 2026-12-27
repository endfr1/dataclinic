import csv
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from clinic import Audit, read_csv


def test_sample():
    a = Audit(read_csv(Path("orders.csv").read_bytes()))
    assert list(a.counts().values()) == [49, 8, 4, 7]
    assert a.df.iloc[0, 0] == "00001"
    assert "order_id" not in a.numbers
    assert a.corr.loc["units","unit_price"] == pytest.approx(a.corr.loc["unit_price","units"])


@pytest.mark.parametrize("data", [b"", b"a,b", b"a,a\n1,2", b"a,b\n1,2,3", b"a,b\n1", b'a,b\n1,"bad'])
def test_malformed(data):
    with pytest.raises((ValueError,csv.Error)):
        read_csv(data, ",")


def test_roundtrip():
    df = read_csv('id;town;note\n001;Москва;"x;y"\n002;NA; '.encode("cp1251"), ";","cp1251")
    assert df.at[1,"town"] == "NA"
    assert pd.isna(df.at[1,"note"])
    pd.testing.assert_frame_equal(df,read_csv(df.to_csv(index=False).encode(),","))


def test_clean():
    df = read_csv(b"x,y\n1, A\n1,A\n3,B\n,C\n5,D\nwrong,F")
    original = df.copy()
    a = Audit(df)
    assert a.invalid.at[5,"x"]
    clean = a.clean(True,True,["x"])
    assert len(clean)==5 and float(clean.at[3,"x"])==3
    assert clean.at[5,"x"]=="wrong"
    pd.testing.assert_frame_equal(df,original)


def test_empty_text():
    a = Audit(read_csv(b"label,empty\nBoston,\nBoston,"))
    assert a.corr.empty and a.duplicates.sum()==1
    assert a.profile.at["empty","Type"]=="Empty"


def test_interface():
    page = AppTest.from_file("app.py",default_timeout=30).run()
    assert not page.exception
    page.checkbox[0].check()
    page.checkbox[1].check()
    page.multiselect[-1].select("delivery_days").run()
    assert not page.exception
    assert any("240" in item.value for item in page.markdown)
from io import BytesIO
from pypdf import PdfReader
from insights import score, summary, pdf_report, ask
from unittest.mock import patch


def test_quality():
    a = Audit(read_csv(b"x,y\n1,2\n1,2\n3,\n4,6"))
    assert score(a) == 50
    assert score(Audit(a.clean(True,False,["y"]))) == 100


def test_pdf_and_privacy():
    a = Audit(read_csv(b"private_name,age\nJane,2\nAlex,"))
    assert "private_name" not in str(summary(a)) and "Jane" not in str(summary(a))
    pdf = PdfReader(BytesIO(pdf_report(a,a,[])))
    assert len(pdf.pages)==1 and "DataClinic" in pdf.pages[0].extract_text()
    with patch("insights.urlopen") as send:
        send.return_value.__enter__.return_value.read.return_value=b'{"message":{"content":"Review blanks."}}'
        assert ask(a)=="Review blanks."
        assert b"Jane" not in send.call_args.args[0].data
