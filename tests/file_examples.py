"""Reproducible inputs for file-picker checks. Only public and explicitly synthetic values."""

from datetime import datetime
import csv
import json
from io import BytesIO
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from pathlib import Path
from shutil import copyfile

import networkx as nx
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "tests/fixtures/files"
ARTIFACTS = ROOT / ".local/file-review"
INPUTS = ARTIFACTS / "inputs"


def workbook(title, columns, data):
    book = Workbook()
    book.properties.creator = "ScholarLens file checks"
    book.properties.created = datetime(2026, 12, 17)
    book.active.title = "Notes"
    book.active.append(["Choose the data sheet for analysis"])
    sheet = book.create_sheet(title)
    sheet.append(columns)
    for row in data:
        sheet.append(row)
    sheet.freeze_panes = "A2"
    for col in sheet.columns:
        sheet.column_dimensions[col[0].column_letter].width = 21
    buf = BytesIO()
    book.save(buf)
    # Normalize workbook creation metadata for stable source digests on replay.
    output = BytesIO()
    with ZipFile(buf) as src, ZipFile(output, "w") as dst:
        for item in sorted(src.namelist()):
            blob = src.read(item)
            if item == "docProps/core.xml":
                blob = re.sub(rb"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", b"2026-12-17T00:00:00Z", blob)
            info = ZipInfo(item, (2026, 12, 17, 0, 0, 0))
            info.create_system = 0
            dst.writestr(info, blob, compress_type=ZIP_DEFLATED)
    return output.getvalue()


def excel(name, title, columns, data):
    (INPUTS / name).write_bytes(workbook(title, columns, data))


def public_examples():
    """Use exactly the same public bytes in the test harness and the web build."""
    with (SOURCES / "co2-annmean-mlo.csv").open(encoding="utf8") as f:
        rows = [(int(r["Year"]), float(r["Mean"]), float(r["Uncertainty"])) for r in csv.DictReader(f)]
    annual = workbook("Annual means", ["Year", "CO₂ (ppm)", "Uncertainty (ppm)"], rows)
    edges = [{"source": f"P{i:02}", "target": f"P{j:02}", "weight": d["weight"]}
             for i, j, d in nx.karate_club_graph().edges(data=True)]
    club = (json.dumps({"edges": edges}, indent=2) + "\n").replace("\n", "\r\n").encode()
    return {"penguins.csv": (SOURCES / "penguins.csv").read_bytes(), "atmosphere.xlsx": annual, "club.json": club}


def make():
    INPUTS.mkdir(parents=True, exist_ok=True)
    for kind in ("figures", "records", "screens"):
        (ARTIFACTS / kind).mkdir(exist_ok=True)
    for name, data in public_examples().items():
        (INPUTS / name).write_bytes(data)
    copyfile(SOURCES / "readings.xls", INPUTS / "readings.xls")
    # Independent controlled cases. These are not empirical observations.
    excel("渠道统计.xlsx", "渠道统计", ["渠道", "成功数", "总数"],
          [["网页", 8, 100], ["手机", 9, 60], ["门店", 20, 75], ["网页", 6, 100],
           ["门店", 10, 45], ["手机", 6, 40], ["合作伙伴", 0, 36]])
    with (INPUTS / "durations.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["parcel_id", "Transit hours"])
        for i in range(12_000):
            writer.writerow([f"PKG-{i:06}", round(2 + (i*53 % 500)**2 / 5000, 3)])
    with (INPUTS / "orders.tsv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f, delimiter="\t")
        writer.writerow(["District", "Service"])
        for a, counts in zip(["North", "Central", "West"], [[7, 2, 5], [3, 8, 3], [1, 4, 13]]):
            for b, n in zip(["Standard", "Next day", "Pickup"], counts):
                writer.writerows([(a, b)] * n)
    prices = [{"market": label, "finance": {"margin": val}} for label, val in [
        ("North", 28), ("South", -6), ("Central", 19), ("South", -11),
        ("Central", 14), ("North", 17), ("North", None)]]
    (INPUTS / "margins.json").write_text(json.dumps(prices, indent=2) + "\n", "utf8")
    (INPUTS / "decline.csv").write_text("Year,Output\n2025,21\n2024,19\n2022,28\n2023,26\n", "utf8")
    print("Prepared nine local input files. Public datasets and synthetic controls are labeled separately.")


if __name__ == "__main__":
    make()
