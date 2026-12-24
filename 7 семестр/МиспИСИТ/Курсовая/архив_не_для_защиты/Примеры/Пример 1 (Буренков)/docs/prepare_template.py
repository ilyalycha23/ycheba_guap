"""Extract the coursework page from the official GUAP template without redrawing it."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
SOURCE = ROOT.parents[2] / '6_semester/Web-программирование/ЛР1/guap_blanks/shablon_1.dotx'
NS = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}


def prepare():
    dest = DOCS / 'templates' / 'official_coursework.docx'
    dest.parent.mkdir(exist_ok=True)
    with ZipFile(SOURCE) as src, ZipFile(dest, 'w', ZIP_DEFLATED) as out:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == '[Content_Types].xml':
                data = data.replace(b'application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml', b'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml')
            if item.filename == 'word/document.xml':
                xml = etree.fromstring(data)
                body = xml.find('w:body', NS)
                children = list(body)
                # The official source contains lab page followed by coursework page.
                assert 'МИНИСТЕРСТВО' in ''.join(children[18].xpath('.//w:t/text()', namespaces=NS))
                for i, el in enumerate(children):
                    if i < 18 or (34 < i < 40):
                        body.remove(el)
                # Remove any inherited manual page break at start of retained page.
                for br in body.xpath('.//w:br[@w:type="page"]', namespaces=NS):
                    br.getparent().remove(br)
                data = etree.tostring(xml, encoding='UTF-8', xml_declaration=True, standalone=True)
            out.writestr(item, data)
    provenance = {
        'source': str(SOURCE), 'sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'retained_body_indices': '18..34 and 40 (sectPr)',
        'package_changes': ['[Content_Types].xml: dotx to docx main type', 'word/document.xml: retain official coursework page only'],
    }
    (dest.parent / 'provenance.json').write_text(json.dumps(provenance, ensure_ascii=False, indent=2), encoding='utf-8')
    return dest


if __name__ == '__main__':
    print(prepare())
