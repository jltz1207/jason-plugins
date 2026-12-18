"""Merge one or more CSV files into a single formatted .xlsx (one sheet per CSV).

Usage:
    python format_csv.py <folder | file.csv> [more.csv ...] [--out <path.xlsx>]

- Output file name always starts with "[FORMATTED] ".
  Default: "<folder>/[FORMATTED] <common csv prefix>.xlsx".
- Original CSV files are never modified.
- Prints a JSON summary: output path, sheet name -> source csv, row/column counts.
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

PREFIX = "[FORMATTED] "
FONT = "Arial"
HDR_FILL = PatternFill("solid", fgColor="1F4E78")
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
NULLS = {"", "NULL", "null", "NaN"}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?)?$")
INT_RE = re.compile(r"^-?(0|[1-9]\d*)$")          # no leading zero: keeps "017263" as text
DEC_RE = re.compile(r"^-?(0|[1-9]\d*)\.\d+$")
MAX_WIDTH = 60
WRAP_OVER = 60


def read_csv(path):
    for enc in ("utf-8-sig", "cp950", "cp1252"):
        try:
            return pd.read_csv(path, encoding=enc, dtype=str, keep_default_na=False), enc
        except UnicodeDecodeError:
            continue
    raise SystemExit(f"cannot decode {path}")


def convert(v):
    v = v.strip() if isinstance(v, str) else v
    if v in NULLS:
        return None
    if DATE_RE.match(v):
        try:
            return datetime.fromisoformat(v.replace("T", " ")[:26])
        except ValueError:
            return v
    if INT_RE.match(v) and len(v) <= 15:
        return int(v)
    if DEC_RE.match(v):
        return float(v)
    return v


def decimals(col_vals):
    d = 0
    for s in col_vals:
        if isinstance(s, str) and DEC_RE.match(s.strip()):
            d = max(d, len(s.strip().split(".")[1]))
    return min(d, 6)


def sheet_names(paths):
    stems = [os.path.splitext(os.path.basename(p))[0] for p in paths]
    common = os.path.commonprefix(stems) if len(stems) > 1 else ""
    # cut only at the last separator, so "x_result1"/"x_result2" -> "result1"/"result2"
    cut = max(common.rfind(ch) for ch in "_- ")
    common = common[:cut + 1] if cut >= 0 else ""
    names, used = [], set()
    for s in stems:
        n = (s[len(common):] or s).strip("_- ") or s
        n = re.sub(r"[\[\]:*?/\\]", "_", n)[:31]
        base, i = n, 2
        while n.lower() in used:
            n = f"{base[:28]}_{i}"; i += 1
        used.add(n.lower()); names.append(n)
    return names, common.rstrip("_- ")


def write_sheet(wb, name, df):
    ws = wb.create_sheet(name)
    cols = list(df.columns)
    ws.append(cols)
    for c in ws[1]:
        c.font = Font(name=FONT, bold=True, color="FFFFFF")
        c.fill = HDR_FILL
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = BORDER
    dec = {c: decimals(df[c]) for c in cols}
    for _, row in df.iterrows():
        ws.append([convert(row[c]) for c in cols])
    widths = [len(str(c)) for c in cols]
    for r in ws.iter_rows(min_row=2):
        for j, c in enumerate(r):
            c.font = Font(name=FONT)
            c.border = BORDER
            c.alignment = Alignment(vertical="top")
            v = c.value
            if isinstance(v, datetime):
                c.number_format = "yyyy-mm-dd" if (v.hour, v.minute, v.second, v.microsecond) == (0, 0, 0, 0) else "yyyy-mm-dd hh:mm:ss"
                w = 19 if c.number_format.endswith("ss") else 10
            elif isinstance(v, float):
                d = dec[cols[j]]
                c.number_format = "0." + "0" * d if d else "0"
                w = len(f"{v:.{d}f}")
            else:
                s = "" if v is None else str(v)
                w = max((len(x) for x in s.splitlines()), default=0)
                if w > WRAP_OVER:
                    c.alignment = Alignment(vertical="top", wrap_text=True)
            widths[j] = max(widths[j], w)
    for j, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(j)].width = min(max(w + 2, 8), MAX_WIDTH)
    ws.freeze_panes = "A2"
    if ws.max_row > 1:
        ws.auto_filter.ref = ws.dimensions
    return ws


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inputs", nargs="+")
    ap.add_argument("--out")
    a = ap.parse_args()

    paths = []
    for p in a.inputs:
        if os.path.isdir(p):
            paths += sorted(os.path.join(p, f) for f in os.listdir(p)
                            if f.lower().endswith(".csv") and not f.startswith(PREFIX))
        else:
            paths.append(p)
    if not paths:
        raise SystemExit("no csv files found")

    names, common = sheet_names(paths)
    if a.out:
        d, f = os.path.split(a.out)
        out = os.path.join(d, f if f.startswith(PREFIX) else PREFIX + f)
    else:
        stem = common or os.path.splitext(os.path.basename(paths[0]))[0]
        out = os.path.join(os.path.dirname(paths[0]), f"{PREFIX}{stem}.xlsx")

    wb = Workbook()
    wb.remove(wb.active)
    report = []
    for p, n in zip(paths, names):
        df, enc = read_csv(p)
        write_sheet(wb, n, df)
        report.append({"sheet": n, "csv": os.path.basename(p), "rows": len(df), "cols": len(df.columns), "encoding": enc})
    wb.save(out)
    print(json.dumps({"output": os.path.abspath(out), "sheets": report}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
