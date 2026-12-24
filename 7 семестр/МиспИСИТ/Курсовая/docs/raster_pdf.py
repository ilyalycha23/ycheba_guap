# -*- coding: utf-8 -*-
import fitz
from pathlib import Path

pdf = Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\ПЗ_Лаврешин_АИС_учета_платежей.pdf")
out = Path(r"D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\docs\preview")
out.mkdir(exist_ok=True)
doc = fitz.open(pdf)
print("pages", doc.page_count)
for i in [0, 1, 2, 3, 8, 15, 22, doc.page_count - 1]:
    if 0 <= i < doc.page_count:
        page = doc[i]
        pix = page.get_pixmap(matrix=fitz.Matrix(1.4, 1.4))
        dest = out / f"page_{i+1:02d}.png"
        pix.save(dest)
        print(dest.name, pix.width, pix.height)
print("--- page 2 text ---")
print(doc[1].get_text()[:1500])
