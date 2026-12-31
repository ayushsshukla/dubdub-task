"""Builds the website into dist/: the page, the Python engine and the finished puzzles."""

import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).parent.parent
DIST = ROOT / "dist"
SKIP = shutil.ignore_patterns("build.py", "__pycache__")


def shelf() -> dict:
    def read(path: Path, title: str, note: str = "") -> dict:
        return {"title": title, "note": note, "puzzle": json.loads(path.read_text())}

    final = [
        read(p, f"News puzzle {p.stem[-1]}") for p in sorted((ROOT / "puzzles").glob("*.json"))
    ]
    rounds = [
        read(p, f"Practice round {p.stem[-1]}")
        for p in sorted((ROOT / "runs/train").glob("round-*.json"))
    ]
    sample = read(
        ROOT / "starter/sample_puzzle.json", "Sample puzzle", "A sample. Its news is made up."
    )
    mind = ROOT / "runs/creator.json"
    return {
        "puzzles": [*final, sample, *rounds],
        "recordings": [
            json.loads(p.read_text()) for p in sorted((ROOT / "recordings").glob("*.json"))
        ],
        "mind": json.loads(mind.read_text()) if mind.exists() else None,
    }


def main() -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    shutil.copytree(ROOT / "site", DIST, ignore=SKIP)
    (DIST / ".nojekyll").touch()
    (DIST / "data.json").write_text(json.dumps(shelf(), ensure_ascii=False))
    with zipfile.ZipFile(DIST / "crossloop.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted((ROOT / "src").rglob("*.py")):
            z.write(path, path.relative_to(ROOT / "src"))
    stamp()


def stamp() -> None:
    """Add a version to every file name the page asks for, so nobody is left on an old copy."""
    files = [p for p in sorted(DIST.glob("*")) if p.suffix in {".js", ".css", ".json", ".zip"}]
    version = hashlib.sha256(b"".join(p.read_bytes() for p in files)).hexdigest()[:8]
    names = "|".join(re.escape(p.name) for p in files)
    for path in [*DIST.glob("*.js"), DIST / "index.html"]:
        text = re.sub(rf'"((?:\./)?(?:{names}))"', rf'"\1?v={version}"', path.read_text())
        path.write_text(text)


if __name__ == "__main__":
    main()
