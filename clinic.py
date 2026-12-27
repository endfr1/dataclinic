"""CSV inspection and reversible cleanup. Rows are numbered from one, excluding headers."""
import csv
import io

import numpy as np
import pandas as pd


def read_csv(data, sep=None, encoding="utf-8-sig"):
    text = data.decode(encoding)
    if "\x00" in text:
        raise ValueError("Binary input or unsupported encoding.")
    if not sep:
        try:
            sep = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
        except csv.Error:
            sep = ","
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=sep, strict=True)
    header = next(reader, [])
    if not header or any(not k.strip() for k in header) or len(set(header)) != len(header):
        raise ValueError("Use a nonempty, unique name for each column.")
    if len(header) > 150:
        raise ValueError("Select a file with at most 150 columns.")
    rows = []
    for row in reader:
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"Check the delimiter or field count near line {reader.line_num}.")
        rows.append(row)
        if len(rows) * len(header) > 500_000:
            raise ValueError("Choose a smaller file (500,000 cells maximum).")
    if not rows:
        raise ValueError("Include at least one data row after the header.")
    return pd.DataFrame(rows, columns=header, dtype="string").replace(r"^\s*$", pd.NA, regex=True)


class Audit:
    def __init__(self, df):
        self.df = df
        self.blank = df.isna()
        self.duplicates = df.duplicated()
        self.invalid = pd.DataFrame(False, index=df.index, columns=df.columns)
        self.outliers = self.invalid.copy()
        self.numbers = pd.DataFrame(index=df.index)
        types = {}
        for col, s in df.items():
            values = s.dropna().str.strip()
            if values.empty:
                types[col] = "Empty"
                continue
            if values.str.match(r"^0\d+$").any():
                types[col] = "Text / code"
                continue
            x = pd.to_numeric(s, errors="coerce").astype(float)
            x = x.where(np.isfinite(x))
            if x.count() / len(values) < .8:
                types[col] = "Text"
                continue
            self.invalid[col] = s.notna() & x.isna()
            types[col] = "Mixed numeric" if self.invalid[col].any() else "Numeric"
            self.numbers[col] = x
            if x.count() >= 4:
                low, high = x.quantile([.25, .75])
                margin = 1.5 * (high - low)
                self.outliers[col] = (x < low - margin) | (x > high + margin)
        self.profile = pd.DataFrame({"Type": types, "Missing": self.blank.sum(),
                                     "Type conflicts": self.invalid.sum(), "Outliers": self.outliers.sum(),
                                     "Distinct": df.nunique()})
        self.profile.index.name = "Field"
        self.flags = self.blank | self.invalid | self.outliers
        self.review = self.flags.any(axis=1) | self.duplicates
        self.corr = self.numbers.corr(min_periods=3)

    def counts(self):
        return {"Missing cells": int(self.blank.sum().sum()), "Duplicate rows": int(self.duplicates.sum()),
                "Type conflicts": int(self.invalid.sum().sum()), "Outliers": int(self.outliers.sum().sum())}

    def clean(self, dedup=False, trim=False, fill=()):
        result = self.df.copy()
        if trim:
            result = result.apply(lambda s: s.str.strip())
        if dedup:
            result = result.drop_duplicates()
        for col in fill:
            median = self.numbers.loc[result.index, col].median()
            if np.isfinite(median):
                result[col] = result[col].fillna(str(median))
        return result
