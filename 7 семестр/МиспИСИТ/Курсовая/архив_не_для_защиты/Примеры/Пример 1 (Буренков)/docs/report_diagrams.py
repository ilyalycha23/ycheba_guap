"""Deterministic print diagrams. No application or database mutations."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math

FONT = Path('C:/Windows/Fonts/times.ttf')
BOLD = Path('C:/Windows/Fonts/timesbd.ttf')
W, H = 1800, 1900

class Sheet:
    def __init__(self, path, title, note):
        self.path = path
        self.im = Image.new('RGB', (W, H), 'white')
        self.d = ImageDraw.Draw(self.im)
        self.boxes = {}
        self.text((70, 32), title, 36, True)
        self.text((70, H-140), note, 27)

    def text(self, xy, text, size=30, bold=False, anchor=None):
        font = ImageFont.truetype(str(BOLD if bold else FONT), size)
        self.d.multiline_text(xy, text, font=font, fill='black', spacing=8, anchor=anchor)

    def box(self, key, x, y, title, lines, width=650, size=29):
        y = round(y * 0.8)
        height = 68 + len(lines)*42
        self.boxes[key] = (x,y,x+width,y+height)
        self.d.rectangle((x,y,x+width,y+height), fill='white', outline='black', width=3)
        self.d.rectangle((x,y,x+width,y+60), fill='#eeeeee', outline='black', width=3)
        self.text((x+18,y+10), title, 31, True)
        for i,line in enumerate(lines): self.text((x+18,y+70+i*42),line,size)

    def annotation(self, xy, text, size=30, bold=False):
        self.text((xy[0], round(xy[1] * 0.8)), text, size, bold)

    def edge(self, a, b, label='1 : N', side='v', via=None):
        A, B = self.boxes[a], self.boxes[b]
        if side == 'h':
            start=(A[2],(A[1]+A[3])/2); end=(B[0],(B[1]+B[3])/2)
            mid = via or (start[0]+end[0])/2
            pts=[start,(mid,start[1]),(mid,end[1]),end]
            pos=(mid+8,(start[1]+end[1])/2+10)
        else:
            start=((A[0]+A[2])/2,A[3]); end=((B[0]+B[2])/2,B[1])
            mid = via or (start[1]+end[1])/2
            pts=[start,(start[0],mid),(end[0],mid),end]
            pos=((start[0]+end[0])/2+12,mid+4)
        self.d.line(pts, fill='black', width=3)
        # Relationship line; min/max cardinality is given explicitly in its label.
        self.text(pos,label,26)

    def save(self):
        self.im.save(self.path, dpi=(280,280))
        return self.path

def make_diagrams(out):
    out.mkdir(parents=True,exist_ok=True)
    paths={}
    def new(key,title,note):
        s=Sheet(out/(key+'.png'),title,note); paths[key]=s.path; return s
    s=new('concept_transport','Концептуальная ER-модель. Перевозка',
          'Связи: у каждой дочерней записи один родитель; у родителя 0..N дочерних.\nБилет исторический: активный билет на место — не более одного. Стрелки не задают поток данных.')
    s.box('route',80,160,'Маршрут',['Идентификатор, название'])
    s.box('scheme',1030,160,'Схема вагонов',['Идентификатор, название'])
    s.box('stop',80,570,'Остановка маршрута',['Маршрут + позиция','Станция'])
    s.box('ss',1030,570,'Место схемы',['Схема + вагон + номер','Класс места'])
    s.box('station',80,1000,'Станция',['Код, название','Конечные станции рейса'])
    s.box('trip',1030,1000,'Рейс',['Номер поезда + отправление','Маршрут, схема, тариф, снимок'])
    s.box('booking',80,1530,'Билет / бронь',['Рейс, место, владелец','Пассажир, цена, статус, канал'])
    s.box('seat',1030,1530,'Место рейса',['Рейс + вагон + номер','История занятости через билеты'])
    s.edge('route','stop'); s.edge('scheme','ss'); s.edge('stop','station','N : 1')
    s.edge('station','trip','1 : 0..N','h'); s.edge('trip','seat'); s.edge('booking','seat','0..N : 1','h')
    s.annotation((85,1930),'Маршрут 1 : 0..N рейсов; схема 1 : 0..N рейсов.\nРейс 1 : 0..N билетов; профиль 1 : 0..N билетов (владелец).\nОстановка маршрута реализует связь M:N маршрутов и станций.\nОбязательность ≥2 остановок проверяется при публикации сервером.',30)
    s.save()
    s=new('concept_operations','Концептуальная ER-модель. Станция и доступ',
          'Подписи 1 : 0..N обозначают кратность родителя и дочерних документов.\nАвторы операций — профили пользователей; выбранная роль не заменяет личность.')
    s.box('profile',80,150,'Профиль пользователя',['Проверенная учётная запись'])
    s.box('roles',1030,150,'Назначение роли',['Пользователь + роль','Автор и время назначения'])
    s.box('station',80,550,'Станция',['Место выполнения работ'])
    s.box('asset',1030,550,'Объект станции',['Станция + код; количество'])
    s.box('day',80,950,'Обслуживание станции',['Станция + рабочая дата','Готовность, открытие, закрытие'])
    s.box('repair',1030,950,'Заявка на ремонт',['Объект, описание, решение','Автор, статус, закрытие'])
    s.box('shift',80,1390,'Персональная смена',['Пользователь, роль, станция','Обслуживание, времена'])
    s.box('inv',1030,1390,'Инвентаризация',['Объект + станция + дата','Учёт, факт, расхождение'])
    s.box('draft',80,1810,'Черновик операции',['Смена, автор, содержимое, статус'])
    s.box('audit',1030,1810,'Событие аудита',['Автор, роль, действие, объект','До / после, время'])
    s.edge('profile','roles','1 : 0..N','h'); s.edge('station','asset','1 : 0..N','h')
    s.edge('station','day','1 : 0..N'); s.edge('day','shift','1 : 0..N'); s.edge('shift','draft','1 : 0..N')
    s.edge('asset','repair','1 : 0..N')
    s.annotation((1050,1285),'Объект 1 : 0..N актов',28)
    s.save()
    s=new('physical_transport','Физическая ER-модель. Перевозка (coursework)',
          'PK — первичный ключ; FK — внешний; UQ — уникальность; CK — CHECK.\nПолные атрибуты, NN, FK и выражения ограничений — словарь и приложение А.')
    s.box('routes',80,150,'routes',['PK id uuid','name text NN'])
    s.box('schemes',1030,150,'schemes',['PK id uuid','name text NN UQ'])
    s.box('rs',80,530,'route_stops',['PK (route_id, position)','FK route_id → routes.id','FK station_id → stations.id','position integer CK > 0','UQ (route_id, station_id)'])
    s.box('ss',1030,530,'scheme_seats',['PK id uuid; FK scheme_id uuid','carriage integer CK 1..100','number text; class text','UQ (scheme_id, carriage, number)'])
    s.box('stations',80,1080,'stations',['PK id uuid','code text NN UQ; name text NN','CK code: латиница, цифры, _ -'])
    s.box('trips',1030,1060,'trips',['PK id uuid; FK route_id, scheme_id','FK departure/arrival_station_id','train_number text; times timestamptz','stops jsonb; status text CK','price numeric(12,2) CK > 0','UQ (train_number, departure_at)'])
    s.box('seats',1030,1680,'seats',['PK id uuid; FK trip_id uuid','carriage integer; number, class text','UQ (trip_id, carriage, number)','UQ (id, trip_id) для составного FK'])
    s.edge('routes','rs');s.edge('schemes','ss');s.edge('rs','stations','N : 1');s.edge('stations','trips','1 : 0..N','h');s.edge('trips','seats')
    s.save()
    s=new('physical_operations','Физическая ER-модель. Билеты и работа станции',
          'Идентификаторы и FK — uuid; все времена — timestamptz, даты — date.\nМесто: FK bookings(seat_id, trip_id) → seats(id, trip_id). Профили см. следующий лист.')
    s.box('day',80,150,'service_days',['PK id; FK station_id, opened_by','service_date date; checklist jsonb','opened_at, closed_at timestamptz','UQ (station_id, service_date)','CK все четыре флага = true'])
    s.box('asset',1030,150,'assets',['PK id; FK station_id','code text; name text; quantity int','UQ (station_id, code); UQ(id,station_id)','CK quantity >= 0'])
    s.box('shift',80,660,'shifts',['PK id; FK user_id, station_id','FK service_day_id → service_days','role text CK cashier / controller','opened_at, closed_at timestamptz','UQ user_id WHERE closed_at IS NULL'])
    s.box('repair',1030,660,'repairs',['PK id; FK asset_id, station_id','FK created_by, closed_by → profiles','description, resolution text','status text CK open / closed','FK(asset_id, station_id) → assets'])
    s.box('draft',80,1190,'drafts',['PK id; FK shift_id, user_id','content jsonb; status text CK','pending / completed / discarded'])
    s.box('inv',1030,1190,'inventories',['PK id; FK asset_id, station_id','inventory_date date; quantities int','discrepancy int GENERATED STORED','UQ (station_id,asset_id,inventory_date)','CK quantities >= 0; FK → assets'])
    s.box('book',80,1660,'bookings (связи с обоими листами)',['PK id; FK trip_id, (seat_id,trip_id)','FK owner_id, created_by, boarded_by','FK shift_id NULL для online','price numeric(12,2) CK > 0','status, channel text CK; времена','UQ active (trip_id,seat_id), частичный'],width=1600)
    s.edge('day','shift');s.edge('asset','repair');s.edge('shift','draft')
    s.save()
    s=new('physical_identity','Физическая ER-модель. Пользователи и аудит',
          'RLS включена; прикладная схема закрыта от клиентского Data API.\nprofiles.id приходит из проверенного Supabase Auth; явного FK в auth.users в DDL нет.')
    s.box('profile',100,180,'profiles',['PK id uuid','email text NN; name text NN','created_at timestamptz NN'],width=1500)
    s.box('roles',100,650,'user_roles',['PK (user_id uuid, role text)','FK user_id, assigned_by → profiles.id','role CK: passenger, dispatcher, cashier, controller,','catalog, station, repair, inventory, superuser','assigned_at timestamptz NN'],width=1500)
    s.box('audit',100,1240,'audit',['PK id bigint GENERATED ALWAYS AS IDENTITY','actor_id uuid NULL; role text NULL (без FK)','action text NN; entity text NN; entity_id text','before_data jsonb; after_data jsonb','created_at timestamptz NN; индекс DESC'],width=1500)
    s.edge('profile','roles','1 : 0..N')
    s.annotation((100,1710),'Профиль используется как FK автора / владельца / сотрудника в:\ntrips, bookings, service_days, shifts, drafts, repairs, inventories.\nАудит хранит значения автора и контекста транзакции.\nТриггеры audit_row установлены на 15 прикладных таблицах.\nПрофиль и сам audit не входят в этот цикл триггеров.',32)
    s.save()
    s=new('architecture','Архитектура учебного прототипа',
          'Сплошные линии — запросы и ответы. Прямого прикладного SQL из браузера нет.\nЛокальная репликация — отдельный доказанный стенд, не копия облачной production-БД.')
    s.box('ui',100,170,'Браузер — React / TypeScript / Vite',['Пассажирские формы, служебные рабочие места','lib/api.ts: Bearer, JSON, таймаут, обработка ошибки'],width=1500)
    s.box('auth',1030,650,'Supabase Auth',['Регистрация, вход, сессия','Сервер: auth.getUser(token)'])
    s.box('api',80,650,'Express — server/app.js',['/bootstrap, /search, /state, /action','401 / 403 / 409 / 503'])
    s.box('service',80,1080,'server/service.js + auth.js',['Права, данные, команды','Параметризованный SQL'])
    s.box('tx',1030,1080,'server/db.js',['pg.Pool; TLS + проверка CA','BEGIN / COMMIT / ROLLBACK'])
    s.box('db',100,1510,'Supabase PostgreSQL — схема coursework',['Таблицы, функции book / cancel_booking, процедура cancel_trip','Ограничения, блокировки FOR UPDATE, частичный индекс, аудит'],width=1500)
    s.box('rep',100,1920,'Отдельный локальный стенд',['PostgreSQL издатель → PostgreSQL подписчик: stations, INSERT/UPDATE/DELETE'],width=1500,size=28)
    s.edge('ui','api','HTTP JSON');s.edge('api','auth','проверка','h');s.edge('api','service','контекст');s.edge('service','tx','транзакция','h');s.edge('tx','db','SQL / TLS')
    s.save()
    s=new('screen_graph','Граф экранных состояний и диалогов',
          'Узлы — экраны, разделы и модальные формы React, не отдельные URL.\nСлужебное меню зависит от серверных назначений роли; успех требует ответа API.')
    s.box('search',80,160,'Главная / поиск',['Станции, дата, номер → результаты'])
    s.box('auth',1030,160,'Вход / регистрация',['После входа — свой кабинет'])
    s.box('trip',80,560,'Карточка рейса (диалог)',['Вагон, место, имя пассажира'])
    s.box('mine',1030,560,'Мои брони',['Предстоящие / история / все'])
    s.box('confirm',80,990,'Подтверждение брони',['Результат / конфликт / ошибка'])
    s.box('cancel',1030,990,'Отмена брони (диалог)',['Подтвердить → перечитать список'])
    s.box('work',80,1420,'Рабочее место',['Разделы по разрешённой роли'])
    s.box('lists',1030,1420,'Списки и формы документов',['Рейсы / маршруты / справочники','Обслуживание / смены / черновики','Посадка / ремонт / инвентаризация'])
    s.box('summary',80,1880,'Сводки',['Занятость и оформления по датам'])
    s.box('roles',1030,1880,'Роли / аудит',['Только привилегированный контекст'])
    s.edge('search','trip','выбрать');s.edge('search','auth','войти','h');s.edge('trip','confirm','book');s.edge('auth','mine','кабинет');s.edge('mine','cancel','отменить');s.edge('work','lists','выбрать','h');s.edge('work','summary','сводка');s.edge('lists','roles','superuser')
    s.save()
    return paths
