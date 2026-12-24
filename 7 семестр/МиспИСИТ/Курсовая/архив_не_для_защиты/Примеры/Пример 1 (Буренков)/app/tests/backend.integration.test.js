import {test,before,after} from 'node:test';
import assert from 'node:assert/strict';
import {randomUUID} from 'node:crypto';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {performance} from 'node:perf_hooks';
import {createPool} from '../server/db.js';
import {executeAction,readState,bootstrap} from '../server/service.js';
import {createApp} from '../server/app.js';

// Real PostgreSQL only. Local profile fixtures represent already verified identities;
// Supabase token verification is covered separately by the live API suite.
if(!process.env.TEST_DATABASE_URL) throw new Error('Set TEST_DATABASE_URL; no fallback to DATABASE_URL');
const target=new URL(process.env.TEST_DATABASE_URL);
if(target.pathname!=='/coursework_test') throw new Error('Tests require local coursework_test');
const pool=createPool(process.env.TEST_DATABASE_URL,{localTest:true});
const run=randomUUID().slice(0,8);
const admin={id:randomUUID(),email:`test-${run}-admin@example.invalid`};
const alice={id:randomUUID(),email:`test-${run}-alice@example.invalid`};
const bob={id:randomUUID(),email:`test-${run}-bob@example.invalid`};
const root=new URL('../../',import.meta.url),results=[],tripIds=[];
let origin,destination,route,scheme,server,base,environment,benchmark;
const command=(user,role,action,payload)=>executeAction(pool,user,role,action,payload);
const scalar=async(sql,args=[])=>Object.values((await pool.query(sql,args)).rows[0])[0];
const rejectCode=(code)=>error=>error.code===code;
async function publish(label='trip',departure=new Date(Date.now()+86400000).toISOString(),routeId=route.id) {
  const {data}=await command(admin,'dispatcher','trip_publish',{route_id:routeId,scheme_id:scheme.id,train_number:`T${run}-${label.slice(0,10)}`,departure_at:departure,arrival_at:new Date(Date.parse(departure)+3600000).toISOString(),price:'1200.50'});
  tripIds.push(data.id);
  data.seats=(await pool.query('SELECT * FROM coursework.seats WHERE trip_id=$1 ORDER BY number',[data.id])).rows;
  return data;
}
const book=(user,t,seat=t.seats[0],extra={})=>command(user,'passenger','book',{trip_id:t.id,seat_id:seat.id,passenger_name:'Тестовый пассажир',...extra});
function check(name,fn){test(name,async t=>{try{await fn(t);results.push({name,passed:true});}catch(error){results.push({name,passed:false,code:error.code??error.name});throw error;}});}

before(async()=>{
  environment=(await pool.query('SELECT current_database() AS database,inet_server_addr()::text AS host,inet_server_port() AS port,version()')).rows[0];
  assert.equal(environment.database,'coursework_test');
  assert.ok(await scalar("SELECT to_regclass('coursework.trips') IS NOT NULL"),'Apply sql/schema.sql locally first');
  for(const user of [admin,alice,bob]) await pool.query('INSERT INTO coursework.profiles(id,email,name) VALUES($1,$2,$3)',[user.id,user.email,'Локальная интеграционная проверка']);
  await pool.query("INSERT INTO coursework.user_roles(user_id,role) VALUES($1,'superuser')",[admin.id]);
  origin=(await command(admin,'catalog','station_upsert',{code:`T${run}A`,name:`Тест ${run}: отправление`})).data;
  destination=(await command(admin,'catalog','station_upsert',{code:`T${run}B`,name:`Тест ${run}: прибытие`})).data;
  route=(await command(admin,'dispatcher','route_create',{name:`Тестовый маршрут ${run}`,station_ids:[origin.id,destination.id]})).data;
  scheme=(await command(admin,'catalog','schema_create',{name:`Тестовая схема ${run}`,seats:Array.from({length:12},(_,i)=>({carriage:1,number:String(i+1),class:'standard'}))})).data;
  // Only the Auth boundary is injected, all HTTP commands use the actual DB/service.
  server=createApp({pool,verifyToken:async token=>{if(token==='local-alice') return alice; throw Object.assign(new Error('Unauthorized'),{status:401,code:'UNAUTHORIZED'});}}).listen(0,'127.0.0.1');
  await new Promise(resolve=>server.once('listening',resolve));
  base=`http://127.0.0.1:${server.address().port}/api`;
});

after(async()=>{
  // Do not disable immutable-history triggers or truncate a shared local schema.
  // Retain namespaced test history; cancel only this run's future trips.
  const cleanupErrors=[];
  for(const id of tripIds) {
    try {if(await scalar("SELECT status='published' AND departure_at>now() FROM coursework.trips WHERE id=$1",[id])) await command(admin,'dispatcher','trip_cancel',{id,reason:`Окончание теста ${run}`});}
    catch(error){cleanupErrors.push({id,code:error.code??error.name});}
  }
  if(server) await new Promise((resolve,reject)=>server.close(error=>error?reject(error):resolve()));
  await pool.end();
  await mkdir(new URL('evidence/',root),{recursive:true});
  const evidenceFile=process.env.BACKEND_EVIDENCE_FILE || 'backend-integration-local.json';
  if(!/^[a-z0-9-]+\.json$/.test(evidenceFile)) throw new Error('BACKEND_EVIDENCE_FILE must be a JSON filename');
  await writeFile(new URL('evidence/'+evidenceFile,root),JSON.stringify({date:new Date().toISOString(),run,environment,mode:'Real local PostgreSQL; service + local HTTP; local Auth identity fixtures only',results,benchmark,cleanupErrors,retainedHistory:'Only namespaced test fixtures; future test trips cancelled; no schema reset, no public/auth access'},null,2)+'\n');
  assert.deepEqual(cleanupErrors,[]);
});

check('seed повторяем: 30 дат одного номера, снимки остановок и 24 места без дублей',async()=>{
  const seed=await readFile(new URL('sql/seed.sql',root),'utf8');
  await pool.query(seed);
  const before=await scalar('SELECT count(*)::int FROM coursework.seats');
  await pool.query(seed);
  assert.equal(await scalar('SELECT count(*)::int FROM coursework.seats'),before);
  assert.ok(await scalar("SELECT count(DISTINCT (departure_at AT TIME ZONE 'Europe/Moscow')::date)::int FROM coursework.trips WHERE train_number='001А' AND status='published' AND departure_at>now()")>=30);
  assert.equal(await scalar("SELECT count(*)::int FROM coursework.trips t WHERE scheme_id=md5('cw-seed:scheme:24')::uuid AND ((SELECT count(*) FROM coursework.seats WHERE trip_id=t.id)<>24 OR NOT (t.stops->0 ? 'station_id'))"),0);
});

check('FK/CHECK и частичный UNIQUE реально отклоняют несогласованные записи',async()=>{
  const t=await publish('constraints'),other=await publish('other');
  await assert.rejects(pool.query("INSERT INTO coursework.stations(code,name) VALUES('lowercase','Ошибка')"),rejectCode('23514'));
  await assert.rejects(pool.query('INSERT INTO coursework.route_stops(route_id,position,station_id) VALUES($1,1,$2)',[randomUUID(),origin.id]),rejectCode('23503'));
  const b=(await book(alice,t)).data;
  const raw='INSERT INTO coursework.bookings(trip_id,seat_id,owner_id,passenger_name,price,channel,created_by) VALUES($1,$2,$3,$4,$5,$6,$3)';
  await assert.rejects(pool.query(raw,[other.id,b.seat_id,alice.id,'Несогласованное место','1200.50','online']),rejectCode('23503'));
  await assert.rejects(pool.query(raw,[t.id,b.seat_id,bob.id,'Дубликат места','1200.50','online']),rejectCode('23505'));
  await command(alice,'passenger','cancel_booking',{id:b.id});
  assert.equal((await book(bob,t)).data.status,'confirmed');
});

check('права и владение: подмена роли, владельца/тарифа, чужая отмена запрещены',async()=>{
  const t=await publish('ownership');
  await assert.rejects(command(alice,'superuser','role_grant',{user_id:bob.id,role:'catalog'}),e=>e.status===403);
  await assert.rejects(book(alice,t,t.seats[0],{owner_id:bob.id}),e=>e.status===400);
  await assert.rejects(book(alice,t,t.seats[0],{price:1}),e=>e.status===400);
  await assert.rejects(pool.query('SELECT coursework.book($1,$2,$3,$4,$5,$6)',[alice.id,'passenger',t.id,t.seats[0].id,'Подмена владельца',bob.id]),rejectCode('42501'));
  const b=(await book(alice,t)).data;
  await assert.rejects(command(bob,'passenger','cancel_booking',{id:b.id}),rejectCode('42501'));
  const [aState,bState]=await Promise.all([readState(pool,alice,'passenger'),readState(pool,bob,'passenger')]);
  assert.ok(aState.bookings.some(x=>x.id===b.id));
  assert.ok(!bState.bookings.some(x=>x.id===b.id));
  for(const key of ['audit','assets','shifts','service_days','repairs','inventories','schemes']) assert.deepEqual(aState[key],[]);
});

check('отмена рейса сохраняет собственный контекст, скрывает чужие места истории',async()=>{
  const t=await publish('history'),b=(await book(alice,t)).data;
  await book(bob,t,t.seats[1]);
  await command(admin,'dispatcher','trip_cancel',{id:t.id,reason:'Проверка истории'});
  const state=await readState(pool,alice,'passenger');
  assert.equal(state.bookings.find(x=>x.id===b.id).status,'trip_cancelled');
  assert.equal(state.trips.find(x=>x.id===t.id).available_seats,0);
  assert.deepEqual(state.seats.filter(s=>s.trip_id===t.id).map(s=>[s.id,s.available]),[[b.seat_id,false]]);
  assert.ok(!(await bootstrap(pool,null)).trips.some(x=>x.id===t.id));
  await assert.rejects(book(alice,t,t.seats[2]),rejectCode('P0001'));
});

check('прошедший опубликованный рейс виден только владельцу брони, место недоступно',async()=>{
  const id=randomUUID();
  await pool.query("INSERT INTO coursework.trips(id,route_id,scheme_id,train_number,departure_at,arrival_at,departure_station_id,arrival_station_id,stops,price) VALUES($1,$2,$3,$4,now()-interval '2 days',now()-interval '1 day',$5,$6,$7,1200)",[id,route.id,scheme.id,`T${run}-past`,origin.id,destination.id,JSON.stringify([{station_id:origin.id},{station_id:destination.id}])]);
  const seat=(await pool.query("INSERT INTO coursework.seats(trip_id,carriage,number,class) VALUES($1,1,'1','standard') RETURNING *",[id])).rows[0];
  await pool.query("INSERT INTO coursework.bookings(trip_id,seat_id,owner_id,passenger_name,price,channel,created_by,status) VALUES($1,$2,$3,'Историческая бронь',1200,'online',$3,'cancelled')",[id,seat.id,alice.id]);
  const [mine,other]=await Promise.all([readState(pool,alice,'passenger'),readState(pool,bob,'passenger')]);
  assert.ok(mine.trips.some(x=>x.id===id));
  assert.equal(mine.seats.find(x=>x.id===seat.id).available,false);
  assert.ok(!other.trips.some(x=>x.id===id));
});

check('тариф фиксируется в билете, изменение справочника не меняет снимок рейса',async()=>{
  const t=await publish('snapshot'),b=(await book(alice,t)).data;
  await command(admin,'catalog','fare_update',{trip_id:t.id,price:'1500.75'});
  assert.equal((await book(bob,t,t.seats[1])).data.price,'1500.75');
  assert.equal(await scalar('SELECT price FROM coursework.bookings WHERE id=$1',[b.id]),'1200.50');
  await command(admin,'catalog','station_upsert',{id:origin.id,code:origin.code,name:'Название после публикации'});
  assert.deepEqual(await scalar('SELECT stops FROM coursework.trips WHERE id=$1',[t.id]),t.stops);
  await pool.query("UPDATE coursework.scheme_seats SET number='X'||number WHERE scheme_id=$1",[scheme.id]);
  assert.deepEqual((await pool.query('SELECT number FROM coursework.seats WHERE trip_id=$1 ORDER BY number',[t.id])).rows,t.seats.map(s=>({number:s.number})).sort((a,b)=>a.number.localeCompare(b.number,'en')));
  await pool.query("UPDATE coursework.scheme_seats SET number=substring(number from 2) WHERE scheme_id=$1",[scheme.id]);
  await assert.rejects(pool.query("UPDATE coursework.trips SET departure_at=departure_at+interval '1 day' WHERE id=$1",[t.id]),rejectCode('P0001'));
  await assert.rejects(pool.query("UPDATE coursework.seats SET number='99' WHERE id=$1",[t.seats[0].id]),rejectCode('P0001'));
});

check('ошибка публикации и FK после INSERT откатывают объект и аудит',async()=>{
  const empty=(await pool.query('INSERT INTO coursework.schemes(name) VALUES($1) RETURNING id',[`Пустая ${run}`])).rows[0].id;
  const train=`T${run}-rollback`;
  await assert.rejects(command(admin,'dispatcher','trip_publish',{route_id:route.id,scheme_id:empty,train_number:train,departure_at:new Date(Date.now()+86400000).toISOString(),arrival_at:new Date(Date.now()+90000000).toISOString(),price:'1500'}),e=>e.status===409);
  assert.equal(await scalar('SELECT count(*)::int FROM coursework.trips WHERE train_number=$1',[train]),0);
  assert.equal(await scalar("SELECT count(*)::int FROM coursework.audit WHERE entity='trips' AND after_data->>'train_number'=$1",[train]),0);
  const name=`Ошибка маршрута ${run}`;
  await assert.rejects(command(admin,'dispatcher','route_create',{name,station_ids:[origin.id,randomUUID()]}),rejectCode('23503'));
  assert.equal(await scalar('SELECT count(*)::int FROM coursework.routes WHERE name=$1',[name]),0);
});

check('аудит сохраняет реального пользователя/контекст и старое/новое состояние',async()=>{
  const t=await publish('audit'),b=(await book(alice,t)).data;
  await command(alice,'passenger','cancel_booking',{id:b.id});
  const events=(await pool.query("SELECT * FROM coursework.audit WHERE entity='bookings' AND entity_id=$1 ORDER BY id",[b.id])).rows;
  assert.deepEqual(events.map(x=>x.action),['INSERT','UPDATE']);
  assert.ok(events.every(x=>x.actor_id===alice.id&&x.role==='passenger'));
  assert.equal(events[1].before_data.status,'confirmed');
  assert.equal(events[1].after_data.status,'cancelled');
});

check('10 пар конкурентных оформлений: одна успешная бронь и один отказ в каждой',async()=>{
  const t=await publish('race');
  for(const seat of t.seats.slice(0,10)) {
    const outcomes=await Promise.allSettled([book(alice,t,seat),book(bob,t,seat)]);
    assert.equal(outcomes.filter(x=>x.status==='fulfilled').length,1);
    assert.equal(outcomes.find(x=>x.status==='rejected').reason.code,'P0001');
    assert.equal(await scalar("SELECT count(*)::int FROM coursework.bookings WHERE seat_id=$1 AND status IN ('confirmed','boarded')",[seat.id]),1);
  }
});

async function waitBlocked(pid){
  for(let i=0;i<100;i++) {
    if(await scalar('SELECT cardinality(pg_blocking_pids($1))>0',[pid])) return;
    await new Promise(resolve=>setTimeout(resolve,10));
  }
  assert.fail('Second session did not wait on a PostgreSQL lock');
}
check('два сеанса: продажа перед отменой коммитится, затем билет становится trip_cancelled',async()=>{
  const t=await publish('sell-first'),a=await pool.connect(),b=await pool.connect();
  try{
    await a.query('BEGIN');await b.query('BEGIN');
    const pid=(await b.query('SELECT pg_backend_pid() AS pid')).rows[0].pid;
    const booking=(await a.query('SELECT * FROM coursework.book($1,$2,$3,$4,$5)',[alice.id,'passenger',t.id,t.seats[0].id,'Конкурентная бронь'])).rows[0];
    const pending=b.query('CALL coursework.cancel_trip($1,$2,$3,$4)',[admin.id,'dispatcher',t.id,'Конкурентная отмена']);
    await waitBlocked(pid);await a.query('COMMIT');await pending;await b.query('COMMIT');
    assert.equal(await scalar('SELECT status FROM coursework.bookings WHERE id=$1',[booking.id]),'trip_cancelled');
  }finally{await a.query('ROLLBACK');await b.query('ROLLBACK');a.release();b.release();}
});

check('два сеанса: отмена перед продажей блокирует второй сеанс и запрещает бронь',async()=>{
  const t=await publish('cancel-first'),a=await pool.connect(),b=await pool.connect();
  try{
    await a.query('BEGIN');await b.query('BEGIN');
    const pid=(await b.query('SELECT pg_backend_pid() AS pid')).rows[0].pid;
    await a.query('CALL coursework.cancel_trip($1,$2,$3,$4)',[admin.id,'dispatcher',t.id,'Отмена до продажи']);
    const pending=b.query('SELECT * FROM coursework.book($1,$2,$3,$4,$5)',[alice.id,'passenger',t.id,t.seats[0].id,'Опоздавшая бронь']).then(()=>({ok:true}),error=>({error}));
    await waitBlocked(pid);await a.query('COMMIT');
    assert.equal((await pending).error.code,'P0001');await b.query('ROLLBACK');
    assert.equal(await scalar('SELECT count(*)::int FROM coursework.bookings WHERE trip_id=$1',[t.id]),0);
  }finally{await a.query('ROLLBACK');await b.query('ROLLBACK');a.release();b.release();}
});

check('служба/смена/черновик: запреты закрытия и атомарный rollback продажи',async()=>{
  const t=await publish('staff');
  await assert.rejects(command(admin,'cashier','shift_open',{station_id:origin.id}),e=>e.status===409);
  const day=(await command(admin,'station','service_open',{station_id:origin.id,checklist:{cash_desks:true,platforms:true,hall:true,passages:true}})).data;
  const shift=(await command(admin,'cashier','shift_open',{station_id:origin.id})).data;
  await assert.rejects(command(admin,'station','service_close',{id:day.id}),e=>e.status===409);
  const draft=(await command(admin,'cashier','draft_save',{shift_id:shift.id,content:{passenger_name:'Черновик'}})).data;
  await assert.rejects(command(admin,'cashier','shift_close',{id:shift.id}),e=>e.status===409);
  const sale=(await command(admin,'cashier','book',{trip_id:t.id,seat_id:t.seats[0].id,passenger_name:'Кассовая продажа',owner_id:alice.id,draft_id:draft.id})).data;
  assert.equal(sale.shift_id,shift.id);
  assert.equal(await scalar('SELECT status FROM coursework.drafts WHERE id=$1',[draft.id]),'completed');
  await assert.rejects(command(admin,'cashier','book',{trip_id:t.id,seat_id:t.seats[1].id,passenger_name:'Откат продажи',draft_id:draft.id}),e=>e.status===409);
  assert.equal(await scalar('SELECT count(*)::int FROM coursework.bookings WHERE seat_id=$1',[t.seats[1].id]),0);
  assert.equal(await scalar("SELECT count(*)::int FROM coursework.audit WHERE entity='bookings' AND after_data->>'seat_id'=$1",[t.seats[1].id]),0);
  await command(admin,'cashier','shift_close',{id:shift.id});
  await command(admin,'station','service_close',{id:day.id});
});

check('посадка однажды; возврат после посадки и чужой рейс отклоняются',async()=>{
  // Separate station: service_days cannot reopen after closing the current day.
  const station=(await command(admin,'catalog','station_upsert',{code:`T${run}C`,name:'Станция посадки'})).data;
  const boardRoute=(await command(admin,'dispatcher','route_create',{name:`Посадка ${run}`,station_ids:[station.id,destination.id]})).data;
  const departure=(await pool.query("SELECT ((now() AT TIME ZONE 'Europe/Moscow')::date+time '23:59:59') AT TIME ZONE 'Europe/Moscow' AS departure")).rows[0].departure;
  const t=(await command(admin,'dispatcher','trip_publish',{route_id:boardRoute.id,scheme_id:scheme.id,train_number:`T${run}-board`,departure_at:departure.toISOString(),arrival_at:new Date(departure.getTime()+3600000).toISOString(),price:'1200'})).data;
  tripIds.push(t.id);t.seats=(await pool.query('SELECT * FROM coursework.seats WHERE trip_id=$1',[t.id])).rows;
  const ticket=(await book(alice,t)).data;
  const day=(await command(admin,'station','service_open',{station_id:station.id,checklist:{cash_desks:true,platforms:true,hall:true,passages:true}})).data;
  const shift=(await command(admin,'controller','shift_open',{station_id:station.id})).data;
  await assert.rejects(command(admin,'controller','board',{id:ticket.id,trip_id:randomUUID()}),e=>e.status===409);
  assert.equal((await command(admin,'controller','board',{id:ticket.id,trip_id:t.id})).data.status,'boarded');
  await assert.rejects(command(admin,'controller','board',{id:ticket.id,trip_id:t.id}),e=>e.status===409);
  await assert.rejects(command(alice,'passenger','cancel_booking',{id:ticket.id}),rejectCode('P0001'));
  await command(admin,'controller','shift_close',{id:shift.id});await command(admin,'station','service_close',{id:day.id});
});

check('ремонт и инвентаризация: права, вычисленное расхождение, уникальность дня/объекта',async()=>{
  const asset=(await command(admin,'catalog','asset_create',{station_id:origin.id,code:`A${run}`,name:'Тестовое табло',quantity:5})).data;
  await assert.rejects(command(alice,'repair','repair_create',{asset_id:asset.id,description:'Ошибка доступа'}),e=>e.status===403);
  const repair=(await command(admin,'repair','repair_create',{asset_id:asset.id,description:'Табло не включается'})).data;
  await command(admin,'repair','repair_close',{id:repair.id,resolution:'Блок питания заменён'});
  await assert.rejects(command(admin,'repair','repair_close',{id:repair.id,resolution:'Повторное закрытие'}),e=>e.status===409);
  const payload={asset_id:asset.id,inventory_date:'2030-01-01',actual_quantity:3};
  const inventory=(await command(admin,'inventory','inventory_create',payload)).data;
  assert.equal(inventory.expected_quantity,5);assert.equal(inventory.discrepancy,-2);
  await assert.rejects(command(admin,'inventory','inventory_create',payload),rejectCode('23505'));
});

check('private schema: RLS таблиц включён, PUBLIC не имеет TABLE/EXECUTE прав',async()=>{
  assert.equal(await scalar("SELECT count(*)::int FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='coursework' AND c.relkind='r' AND NOT c.relrowsecurity"),0);
  assert.equal(await scalar("SELECT count(*)::int FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace CROSS JOIN LATERAL aclexplode(coalesce(c.relacl,acldefault('r',c.relowner))) a WHERE n.nspname='coursework' AND c.relkind='r' AND a.grantee=0"),0);
  assert.equal(await scalar("SELECT count(*)::int FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner))) a WHERE n.nspname='coursework' AND a.grantee=0 AND a.privilege_type='EXECUTE'"),0);
});

check('неизвестные команды и некорректное место дают 400, не внутреннюю ошибку',async()=>{
  await assert.rejects(command(alice,'passenger','toString',{}),e=>e.status===400);
  await assert.rejects(command(admin,'catalog','schema_create',{name:'Ошибка',seats:[null]}),e=>e.status===400);
});

check('HTTP с настоящим PG: занятое место → 409, BUSINESS_RULE и русское объяснение',async()=>{
  const t=await publish('ru-error');await book(bob,t);
  const response=await fetch(base+'/action',{method:'POST',headers:{authorization:'Bearer local-alice','content-type':'application/json'},body:JSON.stringify({role:'passenger',action:'book',payload:{trip_id:t.id,seat_id:t.seats[0].id,passenger_name:'Повторная бронь'}})});
  assert.equal(response.status,409);const body=await response.json();
  assert.equal(body.code,'BUSINESS_RULE');assert.match(body.message,/место уже занято/);
});

check('20 локальных HTTP-запросов bootstrap: p95 измерен на настоящем PostgreSQL',async t=>{
  const durations=[];
  for(let i=0;i<20;i++) {
    const start=performance.now(),response=await fetch(base+'/bootstrap');
    assert.equal(response.status,200);const body=await response.json();
    assert.ok(body.trips.length>=30);assert.ok(!JSON.stringify(body).includes('passenger_name'));
    durations.push(performance.now()-start);
  }
  const sorted=[...durations].sort((a,b)=>a-b);
  benchmark={requests:20,p95Ms:sorted[Math.ceil(.95*sorted.length)-1],maxMs:sorted.at(-1),durationsMs:durations,mode:'Loopback HTTP + local PostgreSQL; guest bootstrap; excludes Supabase/network/auth latency'};
  t.diagnostic(`Local bootstrap p95 ${benchmark.p95Ms.toFixed(2)} ms`);
  assert.ok(benchmark.p95Ms<=2000,'Local p95 target exceeded');
});

check('historical shift: pending blocks close; discard/close work after midnight; sales still require current shift',async()=>{
  const station=(await command(admin,'catalog','station_upsert',{code:`T${run}H`,name:'Историческая смена'})).data;
  const r=(await command(admin,'dispatcher','route_create',{name:`Историческая смена ${run}`,station_ids:[station.id,destination.id]})).data;
  const trip=await publish('old-shift',undefined,r.id);
  const day=(await pool.query("INSERT INTO coursework.service_days(station_id,service_date,checklist,opened_by) VALUES($1,(now() AT TIME ZONE 'Europe/Moscow')::date-1,$2,$3) RETURNING *",[station.id,{cash_desks:true,platforms:true,hall:true,passages:true},admin.id])).rows[0];
  const shift=(await pool.query("INSERT INTO coursework.shifts(user_id,role,station_id,service_day_id,opened_at) VALUES($1,'cashier',$2,$3,now()-interval '1 day') RETURNING *",[admin.id,station.id,day.id])).rows[0];
  const draft=(await pool.query('INSERT INTO coursework.drafts(shift_id,user_id,content) VALUES($1,$2,$3) RETURNING *',[shift.id,admin.id,{note:'Вчерашняя работа'}])).rows[0];
  const current=(await command(admin,'station','service_open',{station_id:station.id,checklist:{cash_desks:true,platforms:true,hall:true,passages:true}})).data;
  await assert.rejects(command(admin,'cashier','shift_close',{id:shift.id}),e=>e.status===409 && /черновик/.test(e.message));
  await assert.rejects(command(admin,'cashier','draft_save',{shift_id:shift.id,content:{note:'Новая работа'}}),rejectCode('P0001'));
  await assert.rejects(command(admin,'cashier','book',{trip_id:trip.id,seat_id:trip.seats[0].id,passenger_name:'Продажа по вчерашней смене'}),rejectCode('P0001'));
  assert.equal((await command(admin,'cashier','draft_discard',{id:draft.id})).data.status,'discarded');
  assert.ok((await command(admin,'cashier','shift_close',{id:shift.id})).data.closed_at);
  await assert.rejects(command(admin,'cashier','shift_close',{id:shift.id}),e=>e.status===409);
  const next=(await command(admin,'cashier','shift_open',{station_id:station.id})).data;
  await command(admin,'cashier','shift_close',{id:next.id});
  await command(admin,'station','service_close',{id:current.id});
  await command(admin,'station','service_close',{id:day.id});
});

check('staff visibility: cashier sees only own shift tickets; controller sees station tickets with minimal fields',async()=>{
  const [cashierA,cashierB,controller]=Array.from({length:3},()=>({id:randomUUID()}));
  for(const [u,role] of [[cashierA,'cashier'],[cashierB,'cashier'],[controller,'controller']]) {
    await pool.query('INSERT INTO coursework.profiles(id,name) VALUES($1,$2)',[u.id,'Тест видимости']);
    await pool.query('INSERT INTO coursework.user_roles(user_id,role) VALUES($1,$2)',[u.id,role]);
  }
  const station=(await command(admin,'catalog','station_upsert',{code:`T${run}V`,name:'Видимость билетов'})).data;
  const r=(await command(admin,'dispatcher','route_create',{name:`Видимость ${run}`,station_ids:[station.id,destination.id]})).data;
  const t=await publish('visibility',undefined,r.id),elsewhere=await publish('vis-other');
  const online=(await book(alice,t)).data,foreignStation=(await book(bob,elsewhere)).data;
  assert.deepEqual((await readState(pool,controller,'controller')).bookings,[]);
  const day=(await command(admin,'station','service_open',{station_id:station.id,checklist:{cash_desks:true,platforms:true,hall:true,passages:true}})).data;
  const a=(await command(cashierA,'cashier','shift_open',{station_id:station.id})).data;
  const b=(await command(cashierB,'cashier','shift_open',{station_id:station.id})).data;
  const saleA=(await command(cashierA,'cashier','book',{trip_id:t.id,seat_id:t.seats[1].id,passenger_name:'Кассир А',owner_id:alice.id})).data;
  const saleB=(await command(cashierB,'cashier','book',{trip_id:t.id,seat_id:t.seats[2].id,passenger_name:'Кассир Б',owner_id:bob.id})).data;
  await command(cashierA,'cashier','shift_close',{id:a.id});
  assert.deepEqual((await readState(pool,cashierA,'cashier')).bookings.map(x=>x.id),[saleA.id]);
  assert.deepEqual((await readState(pool,cashierB,'cashier')).bookings.map(x=>x.id),[saleB.id]);
  const control=(await command(controller,'controller','shift_open',{station_id:station.id})).data;
  const visible=(await readState(pool,controller,'controller')).bookings;
  assert.deepEqual(visible.map(x=>x.id).sort(),[online.id,saleA.id,saleB.id].sort());
  assert.ok(!visible.some(x=>x.id===foreignStation.id));
  for(const row of visible) assert.deepEqual(Object.keys(row).sort(),['id','trip_id','seat_id','passenger_name','status','boarded_at'].sort());
  await command(controller,'controller','shift_close',{id:control.id});
  assert.deepEqual((await readState(pool,controller,'controller')).bookings,[]);
  await command(cashierB,'cashier','shift_close',{id:b.id});
  await command(admin,'station','service_close',{id:day.id});
});

check('public search: SQL filters, Moscow midnight range, unavailable trips and invalid parameters',async()=>{
  const day=(await pool.query("SELECT ((now() AT TIME ZONE 'Europe/Moscow')::date+3)::text AS day")).rows[0].day;
  const start=Date.parse(day+'T00:00:00+03:00');
  const first=await publish('search',new Date(start).toISOString());
  const last=await publish('search',new Date(start+86400000-1).toISOString());
  await publish('search',new Date(start-1).toISOString());
  await publish('search',new Date(start+86400000).toISOString());
  const cancelled=await publish('search',new Date(start+3600000).toISOString());
  await command(admin,'dispatcher','trip_cancel',{id:cancelled.id,reason:'Проверка поиска'});
  const query=new URLSearchParams({from:origin.id,to:destination.id,date:day,number:`t${run}-SEARCH`});
  const response=await fetch(base+'/search?'+query);
  assert.equal(response.status,200);
  const body=await response.json();
  assert.deepEqual(body.trips.map(x=>x.id),[first.id,last.id]);
  assert.deepEqual(Object.keys(body),['trips']);
  assert.ok(!JSON.stringify(body).includes('passenger_name'));
  for(const patch of [{from:randomUUID()},{to:origin.id},{number:'%'},{date:new Date(start+3*86400000).toISOString().slice(0,10)}]) {
    const filtered=new URLSearchParams({...Object.fromEntries(query),...patch});
    const r=await fetch(base+'/search?'+filtered);assert.equal(r.status,200);assert.deepEqual((await r.json()).trips,[]);
  }
  for(const invalid of ['from=bad','to=bad','date=2030-02-30','date=2026-13-01','date=2026-1-01','date=0000-01-01','date=2026-12-09&date=2026-12-10','from='+origin.id+'&from='+destination.id,'number='+encodeURIComponent('x'.repeat(21))]) {
    const r=await fetch(base+'/search?'+invalid);assert.equal(r.status,400,invalid);
  }
  const all=await fetch(base+'/search');assert.equal(all.status,200);
  for(const t of (await all.json()).trips) {assert.equal(t.status,'published');assert.ok(Date.parse(t.departure_at)>Date.now());}
});
