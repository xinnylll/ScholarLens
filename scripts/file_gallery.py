"""Build a new offline exhibit only from an audited, bounded set of public/test downloads."""

import argparse
import hashlib
import json
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".local/file-review"
# Fixture metadata only. Never imported by the analysis engine.
CASES = {
    "penguins": ("penguins.csv", "Penguin bills", "Palmer Station LTER", "Public data"),
    "species": ("penguins.csv", "Body mass by species", "Palmer Station LTER", "Follow-up"),
    "climate": ("atmosphere.xlsx", "Mauna Loa CO₂", "NOAA Global Monitoring Laboratory", "Public data"),
    "club": ("club.json", "Karate club", "Zachary's network via NetworkX", "Public data"),
    "rates": ("渠道统计.xlsx", "Conversion rates", "Chinese headers and unequal group sizes", "Synthetic"),
    "durations": ("durations.csv", "Transit times", "High-volume observations with IDs", "Synthetic"),
    "margins": ("margins.json", "Market margins", "Nested fields and missing values", "Synthetic"),
    "orders": ("orders.tsv", "Service by district", "Two categorical fields", "Synthetic"),
    "legacy": ("readings.xls", "Sensor readings", "Legacy Excel dates", "Synthetic"),
    "decline": ("decline.csv", "Annual output", "Unsorted years and a negative change", "Synthetic"),
}
WARNINGS = {
    "overdraw": "Some points overlap on small screens.",
    "node_edge_occlusion": "Some links cross nodes.",
}
SHOTS = ("upload", "source-rows", "edit", "compare", "time-mobile", "source-mobile", "edit-mobile")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text("utf8"))


def check(path, checksum):
    if not path.is_file() or path.is_symlink() or digest(path) != checksum:
        raise ValueError(f"Verify the original download again for {path.name}")


def vetted():
    audit, review = load(SOURCE / "audit.json"), load(SOURCE / "review.json")
    if any([r["key"] for r in group] != list(CASES) for group in (audit, review)):
        raise ValueError("Run the complete file check before exporting.")
    for verified, receipt in zip(audit, review):
        key = verified["key"]
        name, label, origin, kind = CASES[key]
        data, html = f"records/{key}.json", f"figures/{key}.html"
        if name != verified["input"] or name != receipt["input"]:
            raise ValueError("Unexpected source name")
        check(SOURCE / "inputs" / name, verified["digest"])
        check(SOURCE / data, verified["record"])
        check(SOURCE / html, verified["html"])
        record = load(SOURCE / data)
        if (record["calls"] != 0 or record["file"]["digest"] != verified["digest"]
                or record["file"]["facts"] != receipt["facts"] or record["caption"] != receipt["caption"]
                or record["title"] != receipt["title"] or record["checks"]["marks"] != verified["marks"]):
            raise ValueError(f"Inconsistent receipts for {name}")
        yield dict(receipt, html=html, data=data, source=origin, label=label, kind=kind, calls=record["calls"],
                   how=record["file"]["method"], marks=verified["marks"], sheet=record["file"].get("sheet"),
                   question=record["question"] if record["parent"] else "",
                   warning=" ".join(WARNINGS.get(w, w) for w in verified["warnings"]))


def packages(roots):
    locked = load(ROOT / "package-lock.json")["packages"]
    remaining, visited = list(roots), {}
    while remaining:
        name = remaining.pop()
        if name in visited:
            continue
        spec = locked["node_modules/" + name]
        info = load(ROOT / "node_modules" / name / "package.json")
        if (info["name"] != name or spec["version"] != info["version"]
                or spec.get("license") != info.get("license") or not spec.get("license")
                or not spec["integrity"].startswith("sha512-")):
            raise ValueError(f"Verify the package lock for {name}")
        remaining.extend(spec.get("dependencies", {}))
        visited[name] = spec
    return dict(sorted(visited.items()))


def license_files(package):
    folder = ROOT / "node_modules" / package
    files = [p for p in folder.iterdir() if p.is_file() and p.name.lower().startswith(
        ("license", "licence", "notice", "thirdpartynotices", "ofl", "copyright"))]
    if not files:
        raise ValueError(f"Missing license for {package}")
    return sorted(files)


def zip_release(folder, target):
    with ZipFile(target, "x", compression=ZIP_DEFLATED, compresslevel=6) as bundle:
        for item in sorted(folder.rglob("*")):
            if item.is_file():
                bundle.write(item, Path("ScholarLens-Examples") / item.relative_to(folder))
    print(f"{target.name}  {digest(target)}")


def build(folder, with_pair=False):
    entries = list(vetted())
    folder.mkdir(parents=True, exist_ok=False)

    def put(path, source=None):
        target = folder / path
        target.parent.mkdir(exist_ok=True, parents=True)
        copyfile(source or SOURCE / path, target)

    for item in entries:
        for path in (item["data"], item["html"], "inputs/" + item["input"], f"screens/{item['key']}.png"):
            put(path)
    for name in SHOTS:
        put(f"screens/{name}.png", ROOT / f".local/file-browser/{name}.png")
    put("audit.json")
    put("sources.md", ROOT / "tests/fixtures/files/README.md")
    put("sources/co2-annmean-mlo-original.csv", ROOT / "tests/fixtures/files/co2-annmean-mlo.csv")
    # Retain license texts for the renderer libraries and all transitive dependencies.
    for name in packages(["d3", "@observablehq/plot"]):
        for license_path in license_files(name):
            put(f"licenses/{name}/{license_path.name}", license_path)
    summary = json.dumps(entries, ensure_ascii=False, indent=2)
    (folder / "review.json").write_text(summary + "\n", "utf8")
    page = (ROOT / "scripts/file_gallery.html").read_text("utf8")
    if with_pair:
        from .file_change import build_change
        build_change(folder / "change")
        link = '<a id="paired" href="change/index.html">One-cell test →</a>'
        page = page.replace("<!--PAIRED-->", link)
    (folder / "index.html").write_text(page.replace("/*RECEIPTS*/[]", summary.replace("<", "\\u003c")), "utf8")
    (folder / "Read me.txt").write_text(
        "ScholarLens | Offline examples\n\nExtract the entire folder. Open index.html in a browser. "
        "Use the list to switch studies. Each figure also works on its own. "
        "In the local app, choose Upload data to analyze an input file or a new dataset. "
        "Choose the Annual means or 渠道统计 sheet when prompted.\n\n"
        "The first three datasets are public. The other six are synthetic controls. "
        "The second study uses the same source as the first and a Chinese follow-up. "
        "The JSON records contain calculations, field mappings, diagnostics and row references. "
        "The independent checks cover the fixture cases only. For the network, the partition uses "
        "the same pinned library and betweenness is checked by enumerating shortest paths. "
        "See sources.md, review.json and audit.json for details. Input files end in .csv, .xlsx, .xls, "
        ".tsv and .json. The additional original CO2 CSV is included for source verification.\n\n"
        "完整解压后双击 index.html。点左边的例子就能看交互图。把 inputs 里的文件拖到本机版的 Upload data "
        "可以重新分析。两份多页 Excel 请选 Annual means 或 渠道统计。第一份 CSV 还能追问"
        "「按 species 比较 body_mass_g 的中位数」。\n", "utf-8-sig")
    print(f"Verified {len(entries)} interactive figures for {len(set(e['input'] for e in entries))} inputs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path, help="New folder for the verified examples")
    parser.add_argument("--zip", type=Path, help="New archive path")
    parser.add_argument("--with-pair", action="store_true", help="Include the same-name upload test")
    args = parser.parse_args()
    build(args.directory, args.with_pair)
    if args.zip:
        zip_release(args.directory, args.zip)
