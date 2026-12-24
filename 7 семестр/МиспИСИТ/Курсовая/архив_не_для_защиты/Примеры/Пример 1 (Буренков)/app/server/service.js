import { HttpError, authorize, contexts, ROLES } from './auth.js';
import { transaction } from './db.js';

const rights = {
  book: ['passenger','cashier'], cancel_booking: ['passenger','cashier'], board: ['controller'],
  station_upsert: ['catalog'], route_create: ['dispatcher'], schema_create: ['catalog'], asset_create: ['catalog'],
  trip_publish: ['dispatcher'], trip_cancel: ['dispatcher'], fare_update: ['catalog'],
  service_open: ['station'], service_close: ['station'], shift_open: ['cashier','controller'], shift_close: ['cashier','controller'],
  draft_save: ['cashier','controller'], draft_discard: ['cashier','controller'],
  repair_create: ['repair'], repair_close: ['repair'], inventory_create: ['inventory'], role_grant: ['superuser'], role_revoke: ['superuser'],
};
function bad(message) { throw new HttpError(400, message); }
function id(value, name='id') {
  if (typeof value !== 'string' || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)) bad(`Поле ${name}: требуется UUID`);
  return value;
}
function text(value, name, min=1, max=160) {
  if (typeof value !== 'string' || value.trim().length<min || value.trim().length>max) bad(`Поле ${name}: длина ${min}–${max}`);
  return value.trim();
}
function integer(value, name, min=0, max=1000000) {
  if (!Number.isSafeInteger(value) || value<min || value>max) bad(`Поле ${name}: целое число ${min}–${max}`);
  return value;
}
function money(value) {
  if (!['number','string'].includes(typeof value) || !/^\d{1,10}(\.\d{1,2})?$/.test(String(value)) || Number(value)<=0) bad('Тариф должен быть положительным числом с точностью до копеек');
  return String(value);
}
function instant(value, name) {
  if (typeof value !== 'string' || !/(Z|[+-]\d\d:\d\d)$/.test(value) || !Number.isFinite(Date.parse(value))) bad(`Поле ${name}: ISO дата со временем и часовым поясом`);
  return value;
}
const one = async (c, sql, args=[]) => (await c.query(sql,args)).rows[0];
const rows = async (c, sql, args=[]) => (await c.query(sql,args)).rows;
function found(row) { if (!row) throw new HttpError(404,'Запись не найдена','NOT_FOUND'); return row; }
function conflict(message) { throw new HttpError(409,message,'BUSINESS_RULE'); }

async function setContext(c,user,role) {
  authorize(await contexts(c,user.id),role);
  await c.query('SELECT coursework.assert_context($1,$2)',[user.id,role]);
}
async function ownShift(c,user,role,shiftId,{historical=false}={}) {
  const shift = found(await one(c,'SELECT * FROM coursework.shifts WHERE id=$1',[id(shiftId)]));
  if (shift.user_id!==user.id || shift.role!==role) throw new HttpError(403,'Это чужая смена','FORBIDDEN');
  if(historical) {
    // Closing/discarding old work locks its original service first, then the shift.
    await c.query('SELECT id FROM coursework.service_days WHERE id=$1 FOR UPDATE',[shift.service_day_id]);
    const locked=found(await one(c,'SELECT * FROM coursework.shifts WHERE id=$1 FOR UPDATE',[shift.id]));
    if(locked.user_id!==user.id || locked.role!==role) throw new HttpError(403,'Это чужая смена','FORBIDDEN');
    if(locked.closed_at) conflict('Смена уже закрыта');
    return locked;
  }
  const live=await one(c,'SELECT coursework.require_shift($1,$2,$3) AS id',[user.id,role,shift.station_id]);
  if (live.id!==shift.id) conflict('Смена уже закрыта');
  return shift;
}
async function finishDraft(c,user,role,draftId) {
  if (!draftId) return;
  const draft=found(await one(c,'SELECT * FROM coursework.drafts WHERE id=$1',[id(draftId)]));
  if(draft.user_id!==user.id) throw new HttpError(403,'Это чужой черновик','FORBIDDEN');
  await ownShift(c,user,role,draft.shift_id);
  const changed=await one(c,"UPDATE coursework.drafts SET status='completed' WHERE id=$1 AND status='pending' RETURNING *",[draft.id]);
  if(!changed) conflict('Черновик уже обработан');
}

export async function executeAction(pool,user,role,action,payload) {
  return transaction(pool,async c=>{
    await setContext(c,user,role);
    if(!Object.hasOwn(rights,action)) bad('Неизвестная команда');
    if(!rights[action].includes(role)) throw new HttpError(403,'Команда недоступна в выбранной роли','FORBIDDEN');
    if(!payload || typeof payload!=='object' || Array.isArray(payload)) bad('payload должен быть объектом');
    const p=payload;
    let data;
    switch(action) {
      case 'book':
        if(role==='passenger' && ['owner_id','price','status','created_by'].some(k=>k in p)) bad('Владелец, тариф и статус задаются сервером');
        data=await one(c,'SELECT * FROM coursework.book($1,$2,$3,$4,$5,$6)',[user.id,role,id(p.trip_id,'trip_id'),id(p.seat_id,'seat_id'),text(p.passenger_name,'passenger_name',2),p.owner_id ? id(p.owner_id,'owner_id') : null]);
        await finishDraft(c,user,role,p.draft_id); break;
      case 'cancel_booking':
        data=await one(c,'SELECT * FROM coursework.cancel_booking($1,$2,$3)',[user.id,role,id(p.id)]); break;
      case 'board': {
        const initial=found(await one(c,'SELECT * FROM coursework.bookings WHERE id=$1',[id(p.id)]));
        if(initial.trip_id!==id(p.trip_id,'trip_id')) conflict('Билет относится к другому рейсу');
        const trip=found(await one(c,'SELECT * FROM coursework.trips WHERE id=$1 FOR UPDATE',[initial.trip_id]));
        await c.query('SELECT id FROM coursework.seats WHERE id=$1 FOR UPDATE',[initial.seat_id]);
        const booking=await one(c,'SELECT * FROM coursework.bookings WHERE id=$1 FOR UPDATE',[initial.id]);
        if(trip.status!=='published' || booking.status!=='confirmed') conflict('Посадка разрешена только один раз по действующему билету');
        const window=await one(c,"SELECT ($1::timestamptz AT TIME ZONE 'Europe/Moscow')::date=(now() AT TIME ZONE 'Europe/Moscow')::date AND $2::timestamptz>now() AS valid",[trip.departure_at,trip.arrival_at]);
        if(!window.valid) conflict('Посадка доступна в день отправления до окончания рейса');
        await c.query('SELECT coursework.require_shift($1,$2,$3)',[user.id,role,trip.departure_station_id]);
        data=await one(c,"UPDATE coursework.bookings SET status='boarded',boarded_at=now(),boarded_by=$2 WHERE id=$1 RETURNING id,trip_id,seat_id,passenger_name,status,boarded_at",[booking.id,user.id]);
        await finishDraft(c,user,role,p.draft_id); break;
      }
      case 'station_upsert': {
        const code=text(p.code,'code',2,16).toUpperCase();
        if(!/^[A-Z0-9_-]+$/.test(code)) bad('Код станции: латинские буквы, цифры, дефис или подчёркивание');
        data=p.id ? found(await one(c,'UPDATE coursework.stations SET code=$2,name=$3 WHERE id=$1 RETURNING *',[id(p.id),code,text(p.name,'name')])) : await one(c,'INSERT INTO coursework.stations(code,name) VALUES($1,$2) RETURNING *',[code,text(p.name,'name')]); break;
      }
      case 'route_create': {
        if(!Array.isArray(p.station_ids) || p.station_ids.length<2 || p.station_ids.length>100) bad('Маршрут должен содержать 2–100 станций');
        const ids=p.station_ids.map(v=>id(v,'station_ids'));
        if(new Set(ids).size!==ids.length) bad('Станции маршрута не должны повторяться');
        // Locks prevent a concurrent catalog rename from producing a mixed snapshot.
        await c.query('SELECT id FROM coursework.stations WHERE id=ANY($1::uuid[]) ORDER BY id FOR SHARE',[ids]);
        data=await one(c,'INSERT INTO coursework.routes(name) VALUES($1) RETURNING *',[text(p.name,'name')]);
        await c.query('INSERT INTO coursework.route_stops(route_id,position,station_id) SELECT $1,ordinality::int,s FROM unnest($2::uuid[]) WITH ORDINALITY AS x(s,ordinality)',[data.id,ids]);
        data.station_ids=ids; break;
      }
      case 'schema_create': {
        if(!Array.isArray(p.seats) || p.seats.length<1 || p.seats.length>5000) bad('Схема должна содержать 1–5000 мест');
        const seats=p.seats.map(s=>{
          if(!s || typeof s!=='object' || Array.isArray(s)) bad('Каждое место должно быть объектом');
          return {carriage:integer(s.carriage,'carriage',1,100),number:text(s.number,'number',1,12),class:text(s.class??'standard','class',1,40)};
        });
        if(new Set(seats.map(s=>`${s.carriage}:${s.number}`)).size!==seats.length) bad('Повторяющиеся места в схеме');
        data=await one(c,'INSERT INTO coursework.schemes(name) VALUES($1) RETURNING *',[text(p.name,'name')]);
        await c.query('INSERT INTO coursework.scheme_seats(scheme_id,carriage,number,class) SELECT $1,carriage,number,class FROM jsonb_to_recordset($2::jsonb) AS x(carriage int,number text,class text)',[data.id,JSON.stringify(seats)]);
        data.seats=seats; break;
      }
      case 'trip_publish': {
        const route=found(await one(c,'SELECT * FROM coursework.routes WHERE id=$1 FOR SHARE',[id(p.route_id,'route_id')]));
        found(await one(c,'SELECT * FROM coursework.schemes WHERE id=$1 FOR SHARE',[id(p.scheme_id,'scheme_id')]));
        const stops=await rows(c,'SELECT s.id AS station_id,s.code,s.name,rs.position FROM coursework.route_stops rs JOIN coursework.stations s ON s.id=rs.station_id WHERE rs.route_id=$1 ORDER BY rs.position FOR SHARE OF rs,s',[route.id]);
        if(stops.length<2) conflict('Маршрут не готов');
        const dates=await one(c,'SELECT $1::timestamptz>now() AND $2::timestamptz>$1::timestamptz AS valid',[instant(p.departure_at,'departure_at'),instant(p.arrival_at,'arrival_at')]);
        if(!dates.valid) bad('Отправление должно быть в будущем, прибытие позже отправления');
        data=await one(c,'INSERT INTO coursework.trips(route_id,scheme_id,train_number,departure_at,arrival_at,departure_station_id,arrival_station_id,stops,price,created_by) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10) RETURNING *',[route.id,p.scheme_id,text(p.train_number,'train_number',1,20),p.departure_at,p.arrival_at,stops[0].station_id,stops.at(-1).station_id,JSON.stringify(stops),money(p.price),user.id]);
        const result=await c.query('INSERT INTO coursework.seats(trip_id,carriage,number,class) SELECT $1,carriage,number,class FROM coursework.scheme_seats WHERE scheme_id=$2',[data.id,p.scheme_id]);
        if(!result.rowCount) conflict('Схема не содержит мест'); break;
      }
      case 'trip_cancel':
        await c.query('CALL coursework.cancel_trip($1,$2,$3,$4)',[user.id,role,id(p.id),text(p.reason,'reason',3,1000)]);
        data=await one(c,'SELECT * FROM coursework.trips WHERE id=$1',[p.id]); break;
      case 'fare_update':
        data=await one(c,"UPDATE coursework.trips SET price=$2 WHERE id=$1 AND status='published' AND departure_at>now() RETURNING *",[id(p.trip_id,'trip_id'),money(p.price)]);
        if(!data) conflict('Тариф можно менять только у будущего опубликованного рейса'); break;
      case 'asset_create':
        data=await one(c,'INSERT INTO coursework.assets(station_id,code,name,quantity) VALUES($1,$2,$3,$4) RETURNING *',[id(p.station_id,'station_id'),text(p.code,'code',1,40),text(p.name,'name'),integer(p.quantity,'quantity')]); break;
      case 'service_open': {
        const checklist=p.checklist;
        if(!checklist || !['cash_desks','platforms','hall','passages'].every(k=>checklist[k]===true)) bad('Подтвердите готовность касс, платформ, зала и проходов');
        data=await one(c,'INSERT INTO coursework.service_days(station_id,checklist,notes,opened_by) VALUES($1,$2,$3,$4) RETURNING *',[id(p.station_id,'station_id'),JSON.stringify(checklist),p.notes ? text(p.notes,'notes',1,4000):'',user.id]); break;
      }
      case 'service_close': {
        const day=found(await one(c,'SELECT * FROM coursework.service_days WHERE id=$1 FOR UPDATE',[id(p.id)]));
        if(day.opened_by!==user.id) throw new HttpError(403,'Закрыть обслуживание может открывший его сотрудник','FORBIDDEN');
        if(day.closed_at) conflict('Обслуживание уже закрыто');
        if(await one(c,'SELECT id FROM coursework.shifts WHERE service_day_id=$1 AND closed_at IS NULL LIMIT 1',[day.id])) conflict('Сначала закройте все смены станции');
        data=await one(c,'UPDATE coursework.service_days SET closed_at=now(),notes=notes||$2 WHERE id=$1 RETURNING *',[day.id,p.notes ? '\n'+text(p.notes,'notes',1,4000):'']); break;
      }
      case 'shift_open': {
        const day=await one(c,"SELECT * FROM coursework.service_days WHERE station_id=$1 AND service_date=(now() AT TIME ZONE 'Europe/Moscow')::date FOR UPDATE",[id(p.station_id,'station_id')]);
        if(!day || day.closed_at) conflict('На станции не открыты текущие сутки обслуживания');
        data=await one(c,'INSERT INTO coursework.shifts(user_id,role,station_id,service_day_id) VALUES($1,$2,$3,$4) RETURNING *',[user.id,role,p.station_id,day.id]); break;
      }
      case 'shift_close': {
        const shift=await ownShift(c,user,role,p.id,{historical:true});
        if(await one(c,"SELECT id FROM coursework.drafts WHERE shift_id=$1 AND status='pending' LIMIT 1",[shift.id])) conflict('Завершите или удалите черновики смены');
        data=await one(c,'UPDATE coursework.shifts SET closed_at=now() WHERE id=$1 RETURNING *',[shift.id]); break;
      }
      case 'draft_save': {
        await ownShift(c,user,role,p.shift_id);
        if(!p.content || typeof p.content!=='object' || Array.isArray(p.content)) bad('content должен быть объектом');
        data=p.id ? found(await one(c,"UPDATE coursework.drafts SET content=$2 WHERE id=$1 AND user_id=$3 AND shift_id=$4 AND status='pending' RETURNING *",[id(p.id),JSON.stringify(p.content),user.id,p.shift_id])) : await one(c,'INSERT INTO coursework.drafts(shift_id,user_id,content) VALUES($1,$2,$3) RETURNING *',[p.shift_id,user.id,JSON.stringify(p.content)]); break;
      }
      case 'draft_discard': {
        const draft=found(await one(c,'SELECT * FROM coursework.drafts WHERE id=$1',[id(p.id)]));
        if(draft.user_id!==user.id) throw new HttpError(403,'Это чужой черновик','FORBIDDEN');
        await ownShift(c,user,role,draft.shift_id,{historical:true});
        data=await one(c,"UPDATE coursework.drafts SET status='discarded' WHERE id=$1 AND status='pending' RETURNING *",[draft.id]);
        if(!data) conflict('Черновик уже обработан'); break;
      }
      case 'repair_create': {
        const asset=found(await one(c,'SELECT * FROM coursework.assets WHERE id=$1 FOR SHARE',[id(p.asset_id,'asset_id')]));
        data=await one(c,'INSERT INTO coursework.repairs(asset_id,station_id,description,created_by) VALUES($1,$2,$3,$4) RETURNING *',[asset.id,asset.station_id,text(p.description,'description',3,4000),user.id]); break;
      }
      case 'repair_close':
        data=await one(c,"UPDATE coursework.repairs SET status='closed',resolution=$2,closed_by=$3,closed_at=now() WHERE id=$1 AND status='open' RETURNING *",[id(p.id),text(p.resolution,'resolution',3,4000),user.id]);
        if(!data) conflict('Заявка не найдена или уже закрыта'); break;
      case 'inventory_create': {
        const asset=found(await one(c,'SELECT * FROM coursework.assets WHERE id=$1 FOR SHARE',[id(p.asset_id,'asset_id')]));
        if(typeof p.inventory_date!=='string' || !/^\d{4}-\d{2}-\d{2}$/.test(p.inventory_date)) bad('Дата инвентаризации: YYYY-MM-DD');
        data=await one(c,'INSERT INTO coursework.inventories(asset_id,station_id,inventory_date,expected_quantity,actual_quantity,notes,created_by) VALUES($1,$2,$3,$4,$5,$6,$7) RETURNING *',[asset.id,asset.station_id,p.inventory_date,asset.quantity,integer(p.actual_quantity,'actual_quantity'),p.notes ? text(p.notes,'notes',1,4000):'',user.id]); break;
      }
      case 'role_grant': case 'role_revoke': {
        const target=id(p.user_id,'user_id');
        if(target===user.id || p.role==='superuser' || !ROLES.includes(p.role)) throw new HttpError(403,'Самоназначение и изменение суперпользователя запрещены','FORBIDDEN');
        found(await one(c,'SELECT id FROM coursework.profiles WHERE id=$1',[target]));
        if(action==='role_grant') data=await one(c,'INSERT INTO coursework.user_roles(user_id,role,assigned_by) VALUES($1,$2,$3) ON CONFLICT(user_id,role) DO NOTHING RETURNING *',[target,p.role,user.id]);
        else data=await one(c,'DELETE FROM coursework.user_roles WHERE user_id=$1 AND role=$2 RETURNING *',[target,p.role]);
        data??={user_id:target,role:p.role}; break;
      }
    }
    return {ok:true,message:'Операция выполнена',data};
  });
}

const tripSelect=`SELECT t.*, (SELECT count(*)::int FROM coursework.seats s WHERE s.trip_id=t.id) AS total_seats,
 (SELECT count(*)::int FROM coursework.seats s WHERE s.trip_id=t.id AND t.status='published' AND t.departure_at>now() AND NOT EXISTS(SELECT 1 FROM coursework.bookings b WHERE b.seat_id=s.id AND b.status IN ('confirmed','boarded'))) AS available_seats
 FROM coursework.trips t`;

export async function search(pool,filters={}) {
  const where=["t.status='published'",'t.departure_at>now()'],args=[];
  const parameter=value=>{args.push(value);return `$${args.length}`;};
  for(const [key,column] of [['from','departure_station_id'],['to','arrival_station_id']]) {
    if(filters[key]!==undefined && filters[key]!=='') where.push(`t.${column}=${parameter(id(filters[key],key))}::uuid`);
  }
  if(filters.date!==undefined && filters.date!=='') {
    const day=filters.date;
    if(typeof day!=='string' || !/^\d{4}-\d{2}-\d{2}$/.test(day) || day.startsWith('0000') || !Number.isFinite(Date.parse(day+'T00:00:00Z')) || new Date(day+'T00:00:00Z').toISOString().slice(0,10)!==day) bad('Поле date: существующая дата YYYY-MM-DD');
    const p=parameter(day);
    // Keep the indexed timestamp bare; convert only the Moscow day boundaries.
    where.push(`t.departure_at>=(${p}::date::timestamp AT TIME ZONE 'Europe/Moscow')`);
    where.push(`t.departure_at<((${p}::date+1)::timestamp AT TIME ZONE 'Europe/Moscow')`);
  }
  if(filters.number!==undefined && filters.number!=='') where.push(`strpos(lower(t.train_number),lower(${parameter(text(filters.number,'number',1,20))}::text))>0`);
  return transaction(pool,async c=>({trips:await rows(c,`${tripSelect} WHERE ${where.join(' AND ')} ORDER BY t.departure_at,t.id`,args)}),{readOnly:true});
}

export async function bootstrap(pool,user) {
  return transaction(pool,async c=>({
    stations:await rows(c,"SELECT s.* FROM coursework.stations s WHERE EXISTS (SELECT 1 FROM coursework.trips t WHERE t.status='published' AND t.departure_at>now() AND s.id IN (t.departure_station_id,t.arrival_station_id)) ORDER BY s.name"),
    trips:await rows(c,`${tripSelect} WHERE t.status='published' AND t.departure_at>now() ORDER BY t.departure_at`),
    roles:user ? await contexts(c,user.id) : [], user:user ? {id:user.id,email:user.email??'',name:user.name??user.user_metadata?.full_name??user.email??''}:null,
  }),{readOnly:true});
}

export async function readState(pool,user,role) {
  return transaction(pool,async c=>{
    await setContext(c,user,role);
    const passenger=role==='passenger';
    const data={stations:[],routes:[],trips:[],seats:[],bookings:[],shifts:[],service_days:[],repairs:[],inventories:[],assets:[],schemes:[],summary:{},audit:[]};
    data.stations=await rows(c,'SELECT * FROM coursework.stations ORDER BY name');
    data.routes=await rows(c,"SELECT r.*,ARRAY(SELECT station_id FROM coursework.route_stops WHERE route_id=r.id ORDER BY position) AS station_ids FROM coursework.routes r ORDER BY name");
    data.trips=await rows(c,`${tripSelect} ${passenger ? "WHERE (t.status='published' AND t.departure_at>now()) OR EXISTS(SELECT 1 FROM coursework.bookings own WHERE own.trip_id=t.id AND own.owner_id=$1)" : ''} ORDER BY t.departure_at`,passenger ? [user.id]:[]);
    data.seats=await rows(c,`SELECT s.*,(t.status='published' AND t.departure_at>now() AND NOT EXISTS(SELECT 1 FROM coursework.bookings b WHERE b.seat_id=s.id AND b.status IN ('confirmed','boarded'))) AS available FROM coursework.seats s JOIN coursework.trips t ON t.id=s.trip_id ${passenger ? "WHERE (t.status='published' AND t.departure_at>now()) OR EXISTS(SELECT 1 FROM coursework.bookings own WHERE own.seat_id=s.id AND own.owner_id=$1)" : ''} ORDER BY t.departure_at,s.carriage,s.number`,passenger ? [user.id]:[]);
    if(passenger) data.bookings=await rows(c,'SELECT * FROM coursework.bookings WHERE owner_id=$1 ORDER BY created_at DESC',[user.id]);
    if(role==='cashier') data.bookings=await rows(c,`SELECT b.* FROM coursework.bookings b JOIN coursework.shifts s ON s.id=b.shift_id WHERE s.user_id=$1 AND s.role='cashier' ORDER BY b.created_at DESC`,[user.id]);
    if(role==='controller') data.bookings=await rows(c,`SELECT b.id,b.trip_id,b.seat_id,b.passenger_name,b.status,b.boarded_at
      FROM coursework.bookings b JOIN coursework.trips t ON t.id=b.trip_id
      WHERE EXISTS(SELECT 1 FROM coursework.shifts s JOIN coursework.service_days d ON d.id=s.service_day_id
        WHERE s.user_id=$1 AND s.role='controller' AND s.closed_at IS NULL AND s.station_id=t.departure_station_id
        AND d.station_id=s.station_id AND d.closed_at IS NULL AND d.service_date=(now() AT TIME ZONE 'Europe/Moscow')::date)
      ORDER BY b.created_at DESC`,[user.id]);
    if(['cashier','controller','station','superuser'].includes(role)) {
      data.shifts=await rows(c,`SELECT s.*,coalesce((SELECT jsonb_agg(d ORDER BY d.created_at) FROM coursework.drafts d WHERE d.shift_id=s.id ${['cashier','controller'].includes(role) ? "AND d.status='pending'" : ''}),'[]'::jsonb) AS drafts FROM coursework.shifts s ${['cashier','controller'].includes(role) ? 'WHERE user_id=$1' : ''} ORDER BY opened_at DESC`,['cashier','controller'].includes(role) ? [user.id]:[]);
      data.service_days=await rows(c,'SELECT * FROM coursework.service_days ORDER BY service_date DESC');
    }
    if(['catalog','dispatcher','superuser'].includes(role)) data.schemes=await rows(c,"SELECT sc.*,coalesce((SELECT jsonb_agg(s ORDER BY carriage,number) FROM coursework.scheme_seats s WHERE s.scheme_id=sc.id),'[]'::jsonb) AS seats FROM coursework.schemes sc ORDER BY name");
    if(['catalog','repair','inventory','station','superuser'].includes(role)) data.assets=await rows(c,'SELECT * FROM coursework.assets ORDER BY name');
    if(['repair','station','superuser'].includes(role)) data.repairs=await rows(c,'SELECT * FROM coursework.repairs ORDER BY created_at DESC');
    if(['inventory','superuser'].includes(role)) data.inventories=await rows(c,'SELECT * FROM coursework.inventories ORDER BY inventory_date DESC');
    data.summary.occupancy=await rows(c,`SELECT t.id AS trip_id,t.train_number,t.departure_at,count(s.id)::int AS total_seats,count(b.id)::int AS occupied_seats FROM coursework.trips t LEFT JOIN coursework.seats s ON s.trip_id=t.id LEFT JOIN coursework.bookings b ON b.seat_id=s.id AND b.status IN ('confirmed','boarded') ${passenger ? "WHERE t.status='published' AND t.departure_at>now()" : ''} GROUP BY t.id ORDER BY t.departure_at`);
    data.summary.daily=await rows(c,`SELECT (created_at AT TIME ZONE 'Europe/Moscow')::date AS date,channel,count(*)::int AS bookings,count(*) FILTER(WHERE status='cancelled')::int AS cancelled,count(*) FILTER(WHERE status='trip_cancelled')::int AS trip_cancelled,sum(price) FILTER(WHERE status IN ('confirmed','boarded')) AS active_amount FROM coursework.bookings ${passenger ? 'WHERE owner_id=$1' : ''} GROUP BY 1,2 ORDER BY 1 DESC`,passenger ? [user.id]:[]);
    if(role==='superuser') {
      data.audit=await rows(c,'SELECT * FROM coursework.audit ORDER BY id DESC LIMIT 100');
      data.summary.user_roles=await rows(c,'SELECT * FROM coursework.user_roles ORDER BY user_id,role');
      data.summary.profiles=await rows(c,'SELECT id,email,name FROM coursework.profiles ORDER BY email');
    }
    return data;
  },{readOnly:true});
}
