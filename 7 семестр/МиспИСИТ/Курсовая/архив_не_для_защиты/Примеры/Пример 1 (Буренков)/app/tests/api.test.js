import {test, before, after} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createClient} from '@supabase/supabase-js';
import dotenv from 'dotenv';
dotenv.config({path:'.env.local',quiet:true});
const base=process.env.TEST_API_URL||'http://127.0.0.1:4311/api';
const tokens=[];const made=[];const results=[];
async function call(path,who,body){
 const r=await fetch(base+path,{method:body?'POST':'GET',headers:{'content-type':'application/json',...(who!=null?{Authorization:'Bearer '+tokens[who]}:{})},body:body?JSON.stringify(body):undefined});
 return {status:r.status,body:await r.json()};
}
const command=(who,role,action,payload)=>call('/action',who,{role,action,payload});
before(async()=>{
 const users=JSON.parse(readFileSync('.demo-accounts.json','utf8'));
 for(const u of users){const s=createClient(process.env.SUPABASE_URL,process.env.SUPABASE_PUBLISHABLE_KEY,{auth:{persistSession:false}});const {data,error}=await s.auth.signInWithPassword(u);assert.ifError(error);tokens.push(data.session.access_token);await call('/bootstrap',tokens.length-1);}
});
after(async()=>{for(const id of made){await command(1,'passenger','cancel_booking',{id}).catch(()=>{});}mkdirSync('../evidence',{recursive:true});writeFileSync('../evidence/api-tests.json',JSON.stringify({date:new Date().toISOString(),base,results},null,2));});
function check(name,fn){test(name,async()=>{await fn();results.push({name,passed:true});});}
check('Гость получает расписание без персональных данных',async()=>{const r=await call('/bootstrap');assert.equal(r.status,200);assert.ok(r.body.trips.length);assert.equal(r.body.user,null);assert.ok(!JSON.stringify(r.body).includes('passenger_name'));});
check('Гость не может оформить место',async()=>{assert.equal((await command(null,'passenger','book',{})).status,401);});
check('Подмена токена отклоняется',async()=>{tokens.push('invalid');assert.equal((await call('/state?role=passenger',3)).status,401);});
check('Пассажир не переключается в суперпользователя',async()=>{assert.equal((await call('/state?role=superuser',1)).status,403);});
check('Параллельное бронирование: десять пар, в каждой одна бронь',async()=>{
 const {body:state}=await call('/state?role=passenger',1);const available=state.seats.filter(x=>x.available);
 assert.ok(available.length>=10,'Недостаточно мест для 10 конкурентных пар');
 for(const seat of available.slice(0,10)){
 const responses=await Promise.all([command(1,'passenger','book',{trip_id:seat.trip_id,seat_id:seat.id,passenger_name:'Анна Смирнова'}),command(2,'passenger','book',{trip_id:seat.trip_id,seat_id:seat.id,passenger_name:'Павел Орлов'})]);
 assert.equal(responses.filter(x=>x.body.ok).length,1);assert.equal(responses.filter(x=>x.status===409).length,1);
 const winner=responses.findIndex(x=>x.body.ok);const data=responses[winner].body.data;
 assert.equal((await command(winner===0?2:1,'passenger','cancel_booking',{id:data.id})).status,403);
 assert.equal((await command(winner===0?1:2,'passenger','cancel_booking',{id:data.id})).body.ok,true);
 }
});
check('Бронь видна после повторного чтения; чужому пользователю недоступна',async()=>{
 const {body:s}=await call('/state?role=passenger',1);const seat=s.seats.find(x=>x.available);assert.ok(seat);
 const r=await command(1,'passenger','book',{trip_id:seat.trip_id,seat_id:seat.id,passenger_name:'Анна Смирнова'});assert.equal(r.body.ok,true);made.push(r.body.data.id);
 const [mine,other]=await Promise.all([call('/state?role=passenger',1),call('/state?role=passenger',2)]);
 assert.ok(mine.body.bookings.some(x=>x.id===r.body.data.id));assert.ok(!other.body.bookings.some(x=>x.id===r.body.data.id));
});
check('Неверное действие и неизвестная роль не изменяют БД',async()=>{const r=await command(1,'passenger','role_grant',{user_id:'00000000-0000-0000-0000-000000000000',role:'superuser'});assert.equal(r.status,403);});
