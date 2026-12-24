import {test} from 'node:test';import assert from 'node:assert/strict';import {readFileSync,writeFileSync} from 'node:fs';import {createClient} from '@supabase/supabase-js';import dotenv from 'dotenv';dotenv.config({path:'.env.local',quiet:true});
const base=process.env.TEST_API_URL||'http://127.0.0.1:4311/api';
test('Полный контур персонала: смена, черновик, касса, посадка, ремонт, инвентаризация, отмена',async()=>{
const u=JSON.parse(readFileSync('.demo-accounts.json','utf8'))[0];const s=createClient(process.env.SUPABASE_URL,process.env.SUPABASE_PUBLISHABLE_KEY,{auth:{persistSession:false}});const {data,error}=await s.auth.signInWithPassword(u);assert.ifError(error);const token=data.session.access_token;const steps=[];let trip,shift,day;
async function cmd(role,action,payload,expected=200){const r=await fetch(base+'/action',{method:'POST',headers:{Authorization:'Bearer '+token,'content-type':'application/json'},body:JSON.stringify({role,action,payload})});const body=await r.json();steps.push({role,action,expected,status:r.status,ok:body.ok,message:body.message});assert.equal(r.status,expected,action+': '+JSON.stringify(body));return body.data;}
try{
 const suffix=Date.now().toString().slice(-7);const a=await cmd('catalog','station_upsert',{code:'QA'+suffix,name:'Учебная станция А'}),b=await cmd('catalog','station_upsert',{code:'QB'+suffix,name:'Учебная станция Б'});
 const route=await cmd('dispatcher','route_create',{name:'Контрольный маршрут',station_ids:[a.id,b.id]});
 await cmd('dispatcher','route_create',{name:'Неверный маршрут',station_ids:[a.id,a.id]},400);
 const scheme=await cmd('catalog','schema_create',{name:'Контрольная схема '+suffix,seats:[{carriage:1,number:'1',class:'standard'},{carriage:1,number:'2',class:'standard'}]});
 trip=await cmd('dispatcher','trip_publish',{route_id:route.id,scheme_id:scheme.id,train_number:'QA'+suffix,departure_at:new Date(Date.now()+3600000).toISOString(),arrival_at:new Date(Date.now()+7200000).toISOString(),price:'1200.00'});
 day=await cmd('station','service_open',{station_id:a.id,checklist:{cash_desks:true,platforms:true,hall:true,passages:true}});
 shift=await cmd('cashier','shift_open',{station_id:a.id});
 await cmd('cashier','shift_open',{station_id:a.id},409);
 const draft=await cmd('cashier','draft_save',{shift_id:shift.id,content:{passenger_name:u.name}});
 await cmd('cashier','shift_close',{id:shift.id},409);await cmd('cashier','draft_discard',{id:draft.id});
 const state=await(await fetch(base+'/state?role=cashier',{headers:{Authorization:'Bearer '+token}})).json();const seat=state.seats.find(x=>x.trip_id===trip.id);
 const booking=await cmd('cashier','book',{trip_id:trip.id,seat_id:seat.id,passenger_name:u.name});assert.equal(Number(booking.price),1200);
 await cmd('catalog','fare_update',{trip_id:trip.id,price:1500});
 await cmd('station','service_close',{id:day.id},409);
 await cmd('cashier','shift_close',{id:shift.id});shift=null;
 shift=await cmd('controller','shift_open',{station_id:a.id});await cmd('controller','board',{id:booking.id,trip_id:trip.id});await cmd('controller','board',{id:booking.id,trip_id:trip.id},409);
 await cmd('passenger','cancel_booking',{id:booking.id},409);await cmd('controller','shift_close',{id:shift.id});shift=null;
 const asset=await cmd('catalog','asset_create',{station_id:a.id,code:'TABLO',name:'Информационное табло',quantity:2});
 const repair=await cmd('repair','repair_create',{asset_id:asset.id,description:'Проверка изображения табло'});await cmd('repair','repair_close',{id:repair.id,resolution:'Изображение восстановлено'});await cmd('repair','repair_close',{id:repair.id,resolution:'Повторное закрытие'},409);
 const inventory=await cmd('inventory','inventory_create',{asset_id:asset.id,inventory_date:new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Moscow'}),actual_quantity:1});assert.equal(inventory.discrepancy,-1);
 await cmd('inventory','inventory_create',{asset_id:asset.id,inventory_date:new Date().toLocaleDateString('sv-SE',{timeZone:'Europe/Moscow'}),actual_quantity:1},409);
 await cmd('station','service_close',{id:day.id});day=null;
 await cmd('dispatcher','trip_cancel',{id:trip.id,reason:'Окончание контрольного примера'});await cmd('passenger','book',{trip_id:trip.id,seat_id:seat.id,passenger_name:u.name},409);
 const own=await(await fetch(base+'/state?role=passenger',{headers:{Authorization:'Bearer '+token}})).json();const historical=own.bookings.find(x=>x.id===booking.id);assert.equal(Number(historical.price),1200,'Смена тарифа изменила старый билет');
}finally{writeFileSync('../evidence/staff-tests.json',JSON.stringify({date:new Date().toISOString(),steps,completed:steps.length>=26&&steps.every(x=>x.status===x.expected)},null,2));}
});
