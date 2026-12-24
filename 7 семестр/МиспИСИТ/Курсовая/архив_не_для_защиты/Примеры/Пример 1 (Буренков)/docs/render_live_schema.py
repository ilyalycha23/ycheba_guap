"""Readable map of actual FK constraints, extracted from live Supabase pg_catalog."""
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json

ROOT=Path(__file__).resolve().parents[1]
data=json.loads((ROOT/'evidence/live-schema.json').read_text(encoding='utf-8'))
OUT=ROOT/'docs/figures/live_schema.png'
groups=defaultdict(list)
for fk in data['foreign_keys']:
    groups[(fk['source'],fk['target'])].append(fk)
assert len(data['tables'])==18 and len(data['foreign_keys'])==34
entries=sorted(groups.items())
W,H=1800,1410
im=Image.new('RGB',(W,H),'white'); d=ImageDraw.Draw(im)
bold=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',35)
label=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',30)
detail=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',22)
note=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',26)
d.text((38,25),'Действующая схема coursework: карта внешних ключей',font=bold,fill='#1d2830')
d.text((38,72),'Извлечено из pg_catalog проекта Supabase; направление стрелки: дочерняя таблица → родительская.',font=note,fill='#475862')
rows=(len(entries)+1)//2
for i,((source,target),constraints) in enumerate(entries):
    col,row=divmod(i,rows); x=40+col*870;y=145+row*82
    d.rounded_rectangle((x,y,x+835,y+75),radius=10,fill='#fafbfc',outline='#d7dfe3',width=2)
    d.text((x+15,y+9),source,font=label,fill='#22313b')
    d.text((x+385,y+8),'→',font=bold,fill='#be2334')
    if len(constraints)>1:d.text((x+775,y+14),str(len(constraints)),font=detail,fill='#be2334')
    d.text((x+445,y+9),target,font=label,fill='#22313b')
    fields=[]
    for c in constraints:
        part='+'.join(c['source_columns'])
        if part not in fields:fields.append(part)
    text='FK: '+', '.join(fields)
    d.text((x+15,y+48),text,font=detail,fill='#566770')
    if d.textbbox((0,0),text,font=detail)[2]>810:
        raise ValueError(f'FK label too long for print: {source} → {target}')
footer=1320
d.line((40,footer,1760,footer),fill='#cbd3d9',width=2)
d.text((45,footer+17),f"18 таблиц (включая архив и аудит без FK); 34 FK; снимок {data['captured_at'][:10]}",font=note,fill='#475862')
OUT.parent.mkdir(parents=True,exist_ok=True);im.save(OUT,dpi=(260,260))
print(OUT, im.size, len(entries),'уникальных пар')
