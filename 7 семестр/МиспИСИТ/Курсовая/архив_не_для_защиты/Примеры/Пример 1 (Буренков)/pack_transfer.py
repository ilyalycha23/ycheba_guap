"""Create and verify a portable coursework ZIP; run from any working directory."""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json


ROOT = Path(__file__).resolve().parent
OUTPUT = Path.home() / "Downloads" / "Курсовая_ЖД_перенос_2026-12-09.zip"
PREFIX = "Курсовая_ЖД"
SKIP_DIRS = {
    ".git", ".venv", "node_modules", "dist", "rendered", "source_extracts",
    "__pycache__", ".pytest_cache", "test-results", "playwright-report",
}
REQUIRED = {
    "app/package.json", "app/package-lock.json", "app/.env.local",
    "app/.demo-accounts.json", "app/supabase-ca.crt",
    "app/server/index.js", "app/src/App.tsx", "sql/schema.sql",
    "ПЗ_Буренков_АИС_железной_дороги_обновлено.docx",
    "ПЗ_Буренков_АИС_железной_дороги_обновлено.pdf",
    "Краткая_защита_курсовой.md", "ПЕРЕНОС_И_ТЕСТЫ.md",
}


def included(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    if path.is_symlink() or any(part in SKIP_DIRS for part in relative.parts[:-1]):
        return False
    name = path.name
    return not (name.startswith("~$") or name.endswith((".pyc", ".tmp", ".log")))


def main() -> None:
    files = sorted((p for p in ROOT.rglob("*") if p.is_file() and included(p)), key=lambda p: str(p))
    present = {p.relative_to(ROOT).as_posix() for p in files}
    missing = REQUIRED - present
    if missing:
        raise SystemExit("Missing required files: " + ", ".join(sorted(missing)))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "root": PREFIX,
        "credentials_included": True,
        "files": {},
    }
    with ZipFile(OUTPUT, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            relative = path.relative_to(ROOT).as_posix()
            data = path.read_bytes()
            archive.writestr(f"{PREFIX}/{relative}", data)
            manifest["files"][relative] = {"size": len(data), "sha256": sha256(data).hexdigest()}
        archive.writestr(f"{PREFIX}/ARCHIVE_MANIFEST.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    with ZipFile(OUTPUT) as archive:
        broken = archive.testzip()
        if broken:
            raise SystemExit(f"ZIP integrity error: {broken}")
        recorded = json.loads(archive.read(f"{PREFIX}/ARCHIVE_MANIFEST.json"))
        for relative, expected in recorded["files"].items():
            data = archive.read(f"{PREFIX}/{relative}")
            if len(data) != expected["size"] or sha256(data).hexdigest() != expected["sha256"]:
                raise SystemExit(f"Hash mismatch: {relative}")

    print(f"Archive: {OUTPUT}")
    print(f"Files: {len(files)}; size: {OUTPUT.stat().st_size / (1024 * 1024):.2f} MiB")
    print(f"SHA256: {sha256(OUTPUT.read_bytes()).hexdigest()}")
    print("ZIP CRC and all per-file SHA256 hashes verified.")


if __name__ == "__main__":
    main()
