"""Build da distribuição de instalação com políticas externas e manifesto."""

import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "dist"


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    subprocess.run(
        [
            sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation",
            "--no-index", "--wheel-dir", str(OUTPUT), str(ROOT),
        ],
        check=True,
    )
    files = [
        path
        for folder in ["app", "configs", "docs", "scripts"]
        for path in (ROOT / folder).rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.suffix not in [".pyc", ".sqlite3", ".db"]
    ]
    files += [
        ROOT / name
        for name in [
            "pyproject.toml", "README.md", "LICENSE", ".env.example", "config.example.yaml",
        ]
    ]
    files.extend(OUTPUT.glob("*.whl"))
    manifest = {
        path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(files)
    }
    with zipfile.ZipFile(
        OUTPUT / "GovFlow_1.0.0_Instalacao.zip", "w", zipfile.ZIP_DEFLATED,
    ) as archive:
        for path in sorted(files):
            archive.write(path, path.relative_to(ROOT).as_posix())
        archive.writestr("MANIFESTO_SHA256.json", json.dumps(manifest, indent=2))
    print("Distribuição com wheel, políticas e manifesto criada.")


if __name__ == "__main__":
    main()
