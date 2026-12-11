"""Package separate review-oriented code, data, and LaTeX archives.

Public Git history and repository-owner metadata are intentionally excluded.
This mechanical pass does not replace the human authors' final anonymity review.
"""
from __future__ import annotations

import argparse
import gzip
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def anonymous_project_metadata(text: str) -> str:
    text = re.sub(r"^authors = .*\n", "", text, flags=re.MULTILINE)
    return re.sub(r"\[project.urls\]\n.*?(?=\n\[|\Z)", "", text, flags=re.DOTALL)


def add_file(archive: ZipFile, name: str, raw: bytes) -> None:
    inspect = gzip.decompress(raw) if name.endswith(".gz") else raw
    if re.search(rb"sk-or-v1-[a-fA-F0-9]{64}", inspect):
        raise ValueError("credential-shaped literal in bundle")
    for marker in (b"/Users/bytedance", b"Anormalm", b"lifan.hu", b"bytedance.com"):
        if marker in inspect:
            raise ValueError(f"direct identity marker in {name}")
    info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
    info.compress_type = ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    archive.writestr(info, raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    required = [Path("results/acl2027/summary.json"), Path("paper/acl2027.pdf")]
    if not all(path.is_file() for path in required):
        raise ValueError("completed results and compiled manuscript are required")
    code_files = sorted(
        [*Path("src").rglob("*.py"), *Path("tests").glob("*.py"), *Path("tests").glob("*.cjs"),
         *Path("scripts").glob("*.py"), *Path("scripts").glob("*.html"), *Path("studies").glob("*.json"),
         Path("studies/HELDOUT.md"), Path("studies/ANNOTATION_TRAINING.md"),
         Path("studies/EXTERNAL.md"), Path("studies/THIRD_PARTY_NOTICES.md"),
         Path("paper/HUMAN_ANNOTATION.md"),
         *Path("examples").glob("*.json"), Path("MANIFEST.in")]
    )
    with ZipFile(args.output / "acl2027-anonymous-code.zip", "x") as archive:
        for path in code_files:
            # The bundler itself contains the identity-marker denylist. It is not
            # needed to reproduce the study and would defeat a naive identity scan.
            if path.name == "build_submission_bundle.py":
                continue
            add_file(archive, path.as_posix(), path.read_bytes())
        metadata = anonymous_project_metadata(Path("pyproject.toml").read_text())
        add_file(archive, "pyproject.toml", metadata.encode())
        add_file(archive, "README.md", Path("paper/anonymous-README.md").read_bytes())
    with ZipFile(args.output / "acl2027-anonymous-data.zip", "x") as archive:
        add_file(archive, "results/README.md", Path("results/README.md").read_bytes())
        add_file(archive, "studies/THIRD_PARTY_NOTICES.md", Path("studies/THIRD_PARTY_NOTICES.md").read_bytes())
        for path in sorted(Path("results").glob("acl2027*/*")):
            if path.is_file():
                add_file(archive, path.as_posix(), path.read_bytes())
    with ZipFile(args.output / "acl2027-paper-source.zip", "x") as archive:
        files = [*Path("paper").glob("acl2027*.tex"), Path("paper/references.bib"),
                 Path("paper/acl.sty"), Path("paper/acl_natbib.bst"),
                 *Path("results/acl2027").glob("*.tex"),
                 Path("results/acl2027-format-ablation/table.tex"),
                 *Path("results/acl2027-review-audit").glob("*.tex"),
                 *Path("results/acl2027-heldout").glob("*.tex"),
                 *Path("results/acl2027-external").glob("*.tex")]
        for path in sorted(files):
            add_file(archive, path.as_posix(), path.read_bytes())
    print(f"Created three separate archives in {args.output}")


if __name__ == "__main__":
    main()
