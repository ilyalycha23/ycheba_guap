# -*- coding: utf-8 -*-
from docx import Document
p = r"D:\ycheba_guap\7 семестр\МиспИСИТ\Курсовая\ПЗ_Лаврешин_АИС_учета_платежей.docx"
d = Document(p)
print("PARAS", len(d.paragraphs), "TABLES", len(d.tables))
for para in d.paragraphs[:25]:
    if para.text.strip():
        print(para.text)
print("---TABLES---")
for i, t in enumerate(d.tables[:4]):
    print("T", i)
    for row in t.rows:
        print(" | ".join(c.text.strip().replace("\n", " ") for c in row.cells))
