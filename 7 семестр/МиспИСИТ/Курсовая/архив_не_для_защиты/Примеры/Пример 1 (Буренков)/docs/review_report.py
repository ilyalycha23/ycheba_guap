"""Structural review and contact sheets; visual sign-off is recorded separately."""
from pathlib import Path
import json
import re
import hashlib
from docx import Document
from pypdf import PdfReader
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs'
RENDER = DOCS / 'rendered'
STEM = 'ПЗ_Буренков_АИС_железной_дороги_обновлено'


def review():
    d = Document(ROOT / (STEM + '.docx'))
    reader = PdfReader(ROOT / (STEM + '.pdf'))
    full = '\n'.join(p.text for p in d.paragraphs) + '\n' + '\n'.join(c.text for t in d.tables for r in t.rows for c in r.cells)
    headings = [p.text for p in d.paragraphs if p.style.name == 'Heading 1']
    captions = [p.text for p in d.paragraphs if p.text.startswith('Рисунок ')]
    manifests = json.loads((DOCS / 'build_manifest.json').read_text(encoding='utf-8'))
    result = {
        'pages': len(reader.pages), 'headings': headings,
        'main_sections': [h for h in headings if re.match(r'^[1-6] ', h)],
        'figures': captions, 'screenshots': manifests['screenshots'],
        'image_count': len(d.inline_shapes),
        'unresolved_blocks': re.findall(r'\{\{.*?\}\}', full),
        'debug_image_included': any('failure' in x for x in manifests['screenshots']),
        'geometry_cm': [{'width': s.page_width.cm, 'height': s.page_height.cm, 'left': s.left_margin.cm, 'right': s.right_margin.cm, 'top': s.top_margin.cm, 'bottom': s.bottom_margin.cm} for s in d.sections],
        'body_style': {'font': d.styles['Normal'].font.name, 'size_pt': d.styles['Normal'].font.size.pt, 'line_spacing': d.styles['Normal'].paragraph_format.line_spacing},
        'code_style': {'font': d.styles['ReportCode'].font.name, 'size_pt': d.styles['ReportCode'].font.size.pt},
        'heading_all_caps': d.styles['Heading 1'].font.all_caps,
        'complete_modules': [],
        'changed_inputs': [p for p, digest in manifests['input_sha256'].items() if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != digest],
        'page_summary': [],
        'visual_review': 'pending',
    }
    for i, p in enumerate(reader.pages, 1):
        text = p.extract_text()
        result['page_summary'].append({'page': i, 'characters': len(text), 'start': text[:150], 'end': text[-120:]})
        print(i, len(text), repr(text[:90]))
    assert len(result['main_sections']) == 6
    assert 'ПРИЛОЖЕНИЕ А' in headings and 'ПРИЛОЖЕНИЕ Б' in headings
    assert not result['unresolved_blocks'] and not result['debug_image_included']
    assert [int(re.match(r'Рисунок (\d+)', c)[1]) for c in captions] == list(range(1, len(captions) + 1))
    assert len(reader.pages) < 70
    assert result['body_style'] == {'font': 'Times New Roman', 'size_pt': 14.0, 'line_spacing': 1.5}
    assert result['code_style'] == {'font': 'Courier New', 'size_pt': 10.0}
    assert result['heading_all_caps'] is not True
    assert len(result['screenshots']) == 10 and len(captions) == 19
    assert not result['changed_inputs'], result['changed_inputs']
    assert '239,35' in full and '239.35' in full
    assert '278,12' not in full and '278.12' not in full
    for source_path in manifests['complete_modules']:
        source = (ROOT / source_path).read_text(encoding='utf-8-sig').strip().splitlines()
        found = any([x.text for x in d.paragraphs[i:i+len(source)]] == source for i,p in enumerate(d.paragraphs) if p.text == source[0])
        assert found, source_path
        result['complete_modules'].append({'path': source_path, 'lines': len(source), 'complete': True})
    for s in result['geometry_cm']:
        for key, wanted in [('width',21),('height',29.7),('left',3),('right',1.5),('top',2),('bottom',2)]:
            assert abs(s[key] - wanted) < .02, (key,s[key])
    (DOCS / 'review_report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 20)
    for start in range(1,len(reader.pages)+1,4):
        sheet = Image.new('RGB',(1260,1840),'#dddddd'); draw=ImageDraw.Draw(sheet)
        for offset in range(4):
            number=start+offset
            if number>len(reader.pages): break
            path=RENDER/f'page-{number:02}.png'
            im=Image.open(path).convert('RGB'); im.thumbnail((600,850))
            x=(offset%2)*630+15; y=(offset//2)*920+40
            sheet.paste(im,(x,y));draw.text((x,y-28),f'Страница {number}',font=font,fill='black')
        sheet.save(RENDER/f'contact-{start:02}-{min(start+3,len(reader.pages)):02}.jpg',quality=90)
    overview = Image.new('RGB',(1470,2163),'#dddddd'); draw = ImageDraw.Draw(overview)
    for number in range(1,len(reader.pages)+1):
        im=Image.open(RENDER/f'page-{number:02}.png').convert('RGB'); im.thumbnail((200,282))
        x=((number-1)%7)*210+5; y=((number-1)//7)*309+25
        overview.paste(im,(x,y)); draw.text((x,y-24),str(number),font=font,fill='black')
    overview.save(RENDER/'contact-overview.jpg',quality=92)
    print('Structural checks passed; visual review still required.')


if __name__ == '__main__': review()
