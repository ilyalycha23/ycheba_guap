import {Client} from 'pg';
import {writeFileSync,mkdirSync} from 'node:fs';
import dotenv from 'dotenv';dotenv.config({path:'.env.local',quiet:true});
const source=process.env.TEST_DATABASE_URL,target=process.env.REPLICA_DATABASE_URL;
if(source && new URL(source).pathname !== '/coursework_test')throw Error('Publisher must be coursework_test');
if(target && new URL(target).pathname !== '/coursework_replica')throw Error('Subscriber must be coursework_replica');
if(!source||!target)throw Error('Set TEST_DATABASE_URL and REPLICA_DATABASE_URL to isolated local databases');
if(![source,target].every(x=>['127.0.0.1','localhost'].includes(new URL(x).hostname)))throw Error('This runner is restricted to local replication test databases');
const p=new Client({connectionString:source}),s=new Client({connectionString:target});const events=[];
const literal=x=>"'"+x.replaceAll("'","''")+"'";
async function record(phase){const a=(await p.query("select code,name from coursework.stations where code='RPTEST'")).rows,b=(await s.query("select code,name from coursework.stations where code='RPTEST'")).rows;events.push({phase,publisher:a,subscriber:b});}
async function waitFor(predicate){for(let i=0;i<100;i++){if(await predicate())return;await new Promise(r=>setTimeout(r,100));}throw Error('Replication timed out');}
try{
 await p.connect();await s.connect();
 await s.query('create schema if not exists coursework');await s.query('create table if not exists coursework.stations(id uuid primary key,code text unique not null,name text not null)');
 await s.query('truncate table coursework.stations');
 await p.query('create publication cw_stations_pub for table coursework.stations');
 await s.query(`create subscription cw_stations_sub connection ${literal(source)} publication cw_stations_pub`);
 await waitFor(async()=>!(await s.query("select 1 from pg_subscription_rel where srsubstate<>'r'")).rowCount);
 await record('Initial synchronization');
 await p.query("insert into coursework.stations(code,name) values('RPTEST','Проверка репликации')");
 await waitFor(async()=>(await s.query("select 1 from coursework.stations where code='RPTEST'")).rowCount===1);await record('INSERT');
 await p.query("update coursework.stations set name='Изменено на издателе' where code='RPTEST'");
 await waitFor(async()=>(await s.query("select 1 from coursework.stations where code='RPTEST' and name='Изменено на издателе'")).rowCount===1);await record('UPDATE');
 await p.query("delete from coursework.stations where code='RPTEST'");
 await waitFor(async()=>(await s.query("select 1 from coursework.stations where code='RPTEST'")).rowCount===0);await record('DELETE');
 const status=(await p.query('select application_name,state,sent_lsn,write_lsn,flush_lsn,replay_lsn from pg_stat_replication')).rows;
 mkdirSync('../evidence',{recursive:true});writeFileSync('../evidence/replication-local.json',JSON.stringify({date:new Date().toISOString(),mode:'PostgreSQL logical replication; two isolated local clusters; not cloud replication',events,status},null,2));
 console.log(JSON.stringify({events,status},null,2));
}finally{
 await s.query('drop subscription if exists cw_stations_sub').catch(()=>{});await p.query('drop publication if exists cw_stations_pub').catch(()=>{});await p.query("delete from coursework.stations where code='RPTEST'").catch(()=>{});await s.end();await p.end();
}
