"""Checks at the byte boundary and outside the UI."""

from datetime import date
from io import BytesIO
from pathlib import Path
from subprocess import TimeoutExpired
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

import openpyxl

from engine.files.profile import date_value, describe, epoch, infer, infer_field, number
from engine.files.reader import FileError, MAX_BYTES, parse, read

FILES = Path(__file__).parent / "fixtures/files"


def workbook():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Readme"
    ws.append(["Notes"])
    ws.append(["Select the next sheet"])
    s = wb.create_sheet("交易")
    s.append(["日期", "Amount", "Formula", "Excel error"])
    s.append([date(2024, 1, 1), 23.50, "=2+3", "#DIV/0!"])
    s.append([])
    s.append([date(2024, 2, 1), -5, None, 1.1])
    wb.create_sheet("hidden").sheet_state = "hidden"
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


class ReaderTests(unittest.TestCase):
    def test_csv_preserves_addresses_and_quoted_newlines(self):
        raw = 'name;age;"tag,sub"\r\n"李\n明";23;001\r\n\r\n"张,强";;003\r\n'
        for codec in ("utf-8-sig", "utf-16", "gb18030"):
            d = parse("input.CSV", raw.encode(codec))
            self.assertEqual(d["delimiter"], ";")
            self.assertEqual(d["positions"], [2, 4])
            self.assertEqual(d["rows"], [["李\n明", "23", "001"], ["张,强", "", "003"]])
            self.assertIn("Skipped 1", d["warnings"][0])
        t = parse("s.tsv", b"id\tvalue\n01\t=1+2\n")
        self.assertEqual(t["rows"][0][1], "=1+2")
        self.assertEqual(infer(t)[0].kind, "identifier")

    def test_json_rows_nested_and_multiple_arrays(self):
        buf = b'{"records":[{"metrics":{"price":1},"title":"a"},{"units":3}],"notes":[{"note":true}]}'
        choice = parse("sales.json", buf)
        self.assertEqual(choice["sheets"], ["records", "notes"])
        self.assertNotIn("rows", choice)
        a = parse("sales.json", buf, 0)
        self.assertEqual(a["names"], ["metrics.price", "title", "units"])
        self.assertEqual(a["rows"], [[1, "a", None], [None, None, 3]])
        b = parse("sales.json", buf, 1)
        self.assertEqual(b["rows"], [[True]])
        self.assertEqual(a["digest"], b["digest"])
        arr = parse("r.json", b'[["id","x"],[9999999999999999999,7]]')
        self.assertEqual(arr["rows"], [["9999999999999999999", 7]])
        self.assertEqual(arr["positions"], [2])
        cols = parse("c.json", b'{"col":[1,2],"b":["a","b"]}')
        self.assertEqual(cols["rows"], [[1, "a"], [2, "b"]])

    def test_both_excel_formats(self):
        data = workbook()
        self.assertEqual(parse("retail.xlsx", data)["sheets"], ["Readme", "交易"])
        d = parse("retail.xlsx", data, 1)
        self.assertEqual(d["positions"], [2, 4])
        self.assertEqual(d["rows"][0], ["2024-01-01T00:00:00", 23.5, None, None])
        self.assertIn("without cached results", " ".join(d["warnings"]))
        self.assertIn("1 Excel error", " ".join(d["warnings"]))
        with self.assertRaises(FileError):
            parse("retail.xlsx", data, 2)
        legacy = parse("m.xls", (FILES / "readings.xls").read_bytes())
        self.assertEqual(legacy["sheets"], ["Readings"])
        self.assertEqual([r[-1] for r in legacy["rows"]], [18, 21, 17, 24, 28])
        self.assertEqual(infer(legacy)[0].values[2], "2024-01-03")

    def test_refuse_unsafe_ambiguous_or_oversize_inputs(self):
        for name, raw in [
            ("../x.csv", b"a\n1\n"), ("test.xlsm", b"Excel"), ("large.csv", b"a" * (MAX_BYTES+1)),
            ("test.csv", b"A,B,a\n1,2,3\n"), ("test.csv", b"a,b\n1,2,3\n"),
            ("test.csv", b"name,age\n"), ("test.csv", b"x\n" + b"X"*4097),
            ("test.csv", b'x,y\n"oops,1\n'), ("test.csv", b"x\n\x00\x08"),
            ("t.json", b'{"a":1,"a":2}'), ("t.json", b'[{"a.b":1},{"a":{"b":2}}]'),
            ("t.json", b'[{"value":NaN}]'), ("t.json", b'[{"values":[1,2]}]'),
            ("t.json", b'[{"secret":"example-private-cell"},'), ("t.xlsx", b"invalid")]:
            with self.subTest(name=name, size=len(raw)), self.assertRaises(FileError) as raised:
                parse(name, raw)
            self.assertNotIn("example-private-cell", str(raised.exception))
        with self.assertRaisesRegex(FileError, "50,000"):
            read(".csv", b"x\n" + b"1\n"*50_001, None)

    def test_no_worker_credential_or_exception_content_in_errors(self):
        with patch("engine.files.reader.subprocess.run", side_effect=TimeoutExpired("private-cell", 18)) as run:
            with self.assertRaisesRegex(FileError, "18 seconds"):
                parse("a.csv", b"x\n1\n")
            kw = run.call_args.kwargs
            self.assertFalse(any("KEY" in k or "TOKEN" in k for k in kw["env"]))
            self.assertEqual(kw["input"], b"x\n1\n")
            self.assertFalse(kw.get("shell"))

    def test_excel_embedded_content_and_expansion_checked_before_loading(self):
        for entry, payload, error in [("xl/vbaProject.bin", b"x", "embedded"),
                                      ("xl/media/m", bytes(33*1024**2), "32 MiB")]:
            b = BytesIO()
            with ZipFile(b, "w", compression=ZIP_DEFLATED) as z:
                z.writestr("xl/workbook.xml", b"x")
                z.writestr("[Content_Types].xml", b"x")
                z.writestr(entry, payload)
            with self.assertRaisesRegex(FileError, error):
                parse("malformed.xlsx", b.getvalue())


class FieldTests(unittest.TestCase):
    def test_dates_numbers_and_identifiers(self):
        for name, seq, kind in [
            ("orderId", ["33", "34"], "identifier"), ("SKU", ["3", "4"], "identifier"),
            ("person", ["0012", "0100"], "identifier"), ("温度", ["-3.1", "0"], "number"),
            ("date", [2001, 2002], "date"), ("Year", ["2000", "2001"], "date"), ("value", ["2000", "2001"], "number"),
            ("日期", ["2019年4月", "2020年5月"], "date"), ("note", [None, "  "], "empty")]:
            self.assertEqual(infer_field(0, name, seq).kind, kind, name)
        self.assertEqual(number("(¥1,205.00)"), (-1205, "¥"))
        self.assertEqual(number("４％"), (4, "%"))
        self.assertIsNone(number("1,23"))
        self.assertIsNone(number("1e999"))
        self.assertIsNone(date_value("2023-02-29"))
        self.assertEqual(date_value("2024/2/29"), "2024-02-29")
        self.assertEqual(epoch(date_value("2024-03-01T03:00:00+08:00")), epoch("2024-02-29T19:00:00"))
        self.assertEqual(infer_field(0, "amount", ["10%", "0.1"]).kind, "text")
        with self.assertRaises(FileError):
            infer_field(0, "amount", ["$5", "€4"], "number")

    def test_absent_and_invalid_are_distinct_and_types_can_be_corrected(self):
        d = parse("counts.csv", b"code,value\n" + b"001,30\n"*9 + b"002,NA\n003,bad\n004,\n")
        fields = infer(d)
        m = describe(d, fields)
        self.assertNotIn("rows", m)
        self.assertEqual((fields[1].missing, fields[1].invalid, fields[1].distinct), (2, 1, 1))
        self.assertEqual(m["fields"][1]["min"], 30)
        self.assertEqual(infer(d, {"0": "number"})[0].values[-1], 4)
        self.assertEqual(d["rows"][-1][0], "004")
        for change in ({"99": "text"}, {"1": "function"}, {"1": "date"}, {"1": []}, []):
            with self.assertRaises(FileError):
                infer(d, change)
