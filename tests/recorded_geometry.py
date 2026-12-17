"""Reopen both immutable study versions and compare their corresponding figures."""

import argparse
from pathlib import Path

from tests.live_audit import read, rendered_geometry, save, sha
from tests.revision_audit import public_audit


def compare(home):
    manifest = public_audit(home)
    previous = home.parent / manifest["inherited"]["release"]
    report = dict(description="CSS screen measurements before interaction. "
                 "The largest component rectangle includes whitespace. All names are distinct visible SVG labels.",
                 same_cohort_by_id=True, before=previous.name, after=home.name, versions={})
    for folder in (previous, home):
        views = rendered_geometry(folder)
        report["versions"][folder.name] = dict(manifest_sha256=sha(folder / "manifest.json"), views=views)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    evidence = compare(args.archive)
    if args.output:
        if args.output.exists():
            parser.error("Choose a new file for the readback")
        save(args.output,evidence)
    for version, item in evidence["versions"].items():
        for view in item["views"]:
            if view["q"] in (2,3):
                print(version, "Q"+str(view["q"]), view["width"], f"{view['component_share']:.2%}",
                      len(view["direct_names"]), "names,", view["horizontal_scroll_px"], "px overflow")
