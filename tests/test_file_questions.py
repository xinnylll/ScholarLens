"""Question meaning, field roles and outcomes must survive names, row order and file format."""

import csv
from io import BytesIO, StringIO
import json
from statistics import mean
import unittest
from openpyxl import Workbook

from engine.files.measures import calculate
from engine.files.planner import plan
from engine.files.reader import FileError, read


SALES = [
    ["日期", "地区", "销售额", "退款"],
    ["2026-01-10", "北区", 110, 10],
    ["2026-01-16", "南区", 60, 4],
    ["2026-02-03", "北区", 35, 2],
    ["2026-01-18", "东区", 10, 1],
    ["2026-02-18", "北区", 95, 6],
    ["2026-02-19", "南区", 120, 2],
]


def formats(rows):
    text = StringIO()
    csv.writer(text).writerows(rows)
    yield ".csv", text.getvalue().encode("utf-8-sig")
    data = [dict(zip(rows[0], row)) for row in rows[1:]]
    yield ".json", json.dumps(data, ensure_ascii=False).encode()
    book = Workbook()
    for row in rows:
        book.active.append(row)
    office = BytesIO()
    book.save(office)
    yield ".xlsx", office.getvalue()


def study(text, question, config=None):
    intent = plan(read(".csv", text.encode(), None), question, config)
    return intent, calculate(intent)


class FieldQuestionTests(unittest.TestCase):
    def test_same_answers_from_three_file_types_and_permuted_rows(self):
        for rows in (SALES, [SALES[0], *reversed(SALES[1:])]):
            for ext, raw in formats(rows):
                data = read(ext, raw, None)
                for question, method, labels, answers in [
                    ("按月统计销售额总和", "series", ["2026-01", "2026-02"], [180, 250]),
                    ("每个月有多少条数据", "series", ["2026-01", "2026-02"], [3, 3]),
                    ("每月退款总额", "series", ["2026-01", "2026-02"], [15, 10]),
                    ("各地区有多少条记录", "counts", ["北区", "南区", "东区"], [3, 2, 1]),
                    ("哪个地区平均销售额最低", "compare", ["东区", "北区", "南区"], [10, 80, 90]),
                    ("哪个地区平均销售额最高", "compare", ["南区", "北区", "东区"], [90, 80, 10]),
                ]:
                    with self.subTest(question=question, ext=ext):
                        intent = plan(data, question)
                        self.assertEqual(intent.config["method"], method)
                        result = calculate(intent)
                        table = result.tables["observations"]
                        self.assertEqual([r["value"] for r in table], answers)
                        self.assertEqual([r.get("date") or r.get("label") for r in table], labels)
                        self.assertEqual(sorted(i for ids in result.members["observations"] for i in ids),
                                         list(range(6)))
                        if method == "compare":
                            focus = "lowest" if "最低" in question else "highest"
                            self.assertIn(focus, result.caption)
                            self.assertIn(labels[0], result.caption)
                            self.assertEqual(result.facts["highlighted"], answers[0])

    def test_changing_only_one_value_reverses_the_computed_direction(self):
        answers = []
        for value in [120, 50, 0]:
            rows = [*SALES[:-1], [*SALES[-1][:2], value, 2]]
            _, raw = next(formats(rows))
            intent = plan(read(".csv", raw, None), "按月统计销售额总和")
            result = calculate(intent)
            answers.append(result.facts["change"])
            self.assertIn({120:"increased", 50:"no net change", 0:"decreased"}[value], result.caption)
        self.assertEqual(answers, [70, 0, -50])

    def test_field_name_collisions_and_explicit_identifier_role(self):
        src = "store,client_id,total_cost,units\nA,010,60,1\nB,010,20,8\nB,012,80,2\n"
        intent, lowest = study(src, "Which client_id has the lowest average total cost?")
        self.assertEqual((intent.config["x"], intent.config["y"], intent.config["stat"]), (1, 2, "mean"))
        self.assertIn("010 has the lowest", lowest.caption)
        self.assertEqual(lowest.facts["highlighted"], 40)
        _, one = study(src, "mean of total_cost")
        self.assertAlmostEqual(one.facts["summary"], mean([60, 20, 80]))
        self.assertIn("Mean total_cost", one.caption)
        _, overall = study(src, "sum of units")
        self.assertEqual(overall.facts["summary"], 11)
        _, groups = study(src, "count by client_id")
        self.assertEqual([d["label"] for d in groups.tables["observations"]], ["010", "012"])
        _, ranks = study(src, "group by store and count")
        self.assertEqual(ranks.facts["highlighted"], 2)

    def test_opposing_criteria_are_validated_for_counts_and_proportions(self):
        _, low = study("arm,success,total\nA,8,9\nB,2,7\nC,1,2\n", "Which arm has the lowest rate?")
        self.assertIn("lowest observed proportion", low.caption)
        self.assertIn("2 of 7", low.caption)
        self.assertAlmostEqual(low.facts["highlighted"], 2/7)
        self.assertAlmostEqual(low.facts["peak"], 8/9)
        src = "category,cost\n" + "".join(f"T{i:02},{100-i}\n" for i in range(25))
        _, minimum = study(src, "lowest mean cost by category")
        self.assertIn("T24", minimum.caption)
        self.assertEqual(minimum.facts["used"], 25)
        with self.assertRaises(FileError):
            study(src, "lowest and highest cost by category")
        with self.assertRaises(FileError):
            study(src, "", {"method":"compare", "focus":"unknown"})
        with self.assertRaises(FileError):
            study(src, "", {"method":"distribution", "focus":"highest"})
        with self.assertRaises(FileError):
            study("x\n5%\n8%\n", "sum of x")

    def test_descriptive_fallback_is_visible_when_terms_are_unsupported(self):
        for q in ("Predict the future?", "预测未来销售额趋势"):
            intent, result = study("销售额,units\n20,5\n30,8\n", q)
            self.assertIn("No supported", intent.basis)
            self.assertIn("summary", result.caption)
        _, blob = next(formats(SALES))
        source = read(".csv", blob, None)
        for q in ("2026年1月的销售额", "统计北区销售额", "销售额 > 100"):
            intent = plan(source, q)
            self.assertIs(intent.summary_only, True)
            self.assertEqual(calculate(intent).facts["scope"], 6)
        self.assertIs(plan(source, "按月统计销售额总和").summary_only, False)
        intent, _ = study("area,units\nA,8\nB,5\n", "compare revenue by state")
        self.assertIn("No exact field name", intent.basis)


if __name__ == "__main__":
    unittest.main()
