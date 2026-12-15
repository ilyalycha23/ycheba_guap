import fitz
from pathlib import Path

patterns = ["mrp", "erp", "планирование потребност", "manufacturing resource", "корпоративн"]
roots = [
    Path(r"D:\ycheba_guap\7 семестр"),
    Path(r"D:\ycheba_guap\6 семестр"),
    Path(r"C:\Users\ilyal\Downloads"),
    Path(r"C:\Users\ilyal\Desktop"),
]


def search_pdf(p: Path) -> list[str]:
    try:
        doc = fitz.open(p)
    except Exception:
        return []
    text = "".join(page.get_text() for page in doc)
    low = text.lower()
    return [pat for pat in patterns if pat in low]


for root in roots:
    if not root.exists():
        continue
    for p in root.rglob("*.pdf"):
        s = str(p).lower()
        if any(x in s for x in ("knime", "node_modules", "cefcache", "zxcvbn")):
            continue
        hits = search_pdf(p)
        if hits:
            print(p, hits)