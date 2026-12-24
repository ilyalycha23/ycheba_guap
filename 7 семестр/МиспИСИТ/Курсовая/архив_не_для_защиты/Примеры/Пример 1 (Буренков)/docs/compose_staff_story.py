"""Join actual Playwright screenshots into one print-sized use-case figure."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'evidence' / 'staff-story'
OUT = ROOT / 'docs' / 'figures' / 'cashier_story.png'
FONT = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 23)
W = 800
PANELS = [
    ('01-station-ready.png', (225, 568, 1000, 644), '1. Дежурный: станция открыта'),
    ('02-cashier-shift.png', (225, 314, 1000, 526), '2. Кассир: личная смена открыта'),
    ('03-cashier-form.png', (225, 393, 1000, 874), '3. Кассир: рейс, место и пассажир'),
    ('04-cashier-ticket.png', (225, 542, 1000, 711), '4. Билет сохранён, статус «Подтверждена»'),
    ('06-returned-ticket.png', (225, 542, 1000, 711), '5. Возврат: статус «Отменена»'),
]
height = 12 + sum((box[3]-box[1])+34 for _,box,_ in PANELS)
im = Image.new('RGB',(W,height),'white')
d = ImageDraw.Draw(im)
y = 7
for filename,box,label in PANELS:
    d.text((13,y),label,font=FONT,fill='#1d2830')
    y += 34
    source = Image.open(SRC / filename).convert('RGB')
    crop = source.crop(box)
    im.paste(crop,(12,y))
    d.rectangle((12,y,12+crop.width-1,y+crop.height-1),outline='#aab4bc',width=2)
    y += crop.height
OUT.parent.mkdir(parents=True,exist_ok=True)
im.save(OUT,dpi=(240,240))
print(OUT, im.size)
