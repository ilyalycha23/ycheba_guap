import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {Client} from 'pg';
import dotenv from 'dotenv';dotenv.config({path:'.env.local',quiet:true});
const envelope=JSON.parse(readFileSync('../evidence/legacy-snapshot-mcp.txt','utf8'));
const json=envelope.result.match(/<untrusted-data-[^>]+>\n([\s\S]*?)\n<\/untrusted-data-/)?.[1];
if(!json)throw Error('Missing snapshot');
const snapshot=JSON.parse(json)[0].snapshot;
const c=new Client({connectionString:process.env.DATABASE_URL,ssl:{rejectUnauthorized:true,ca:readFileSync('supabase-ca.crt','utf8')}});
try{
 await c.connect();await c.query('begin');
 await c.query(`create table if not exists coursework.legacy_records(source_table text not null,source_key text not null,payload jsonb not null,imported_at timestamptz not null default now(),primary key(source_table,source_key)); alter table coursework.legacy_records enable row level security; revoke all on coursework.legacy_records from public`);
 const counts=[];
 for(const [table,records] of Object.entries(snapshot)){
  const data=records||[];
  for(const [i,row] of data.entries())await c.query('insert into coursework.legacy_records(source_table,source_key,payload) values($1,$2,$3) on conflict(source_table,source_key) do update set payload=excluded.payload',[table,String(i),JSON.stringify(row)]);
  counts.push({source_table:table,source_count:data.length,archive_count:Number((await c.query('select count(*) from coursework.legacy_records where source_table=$1',[table])).rows[0].count)});
 }
 for(const station of snapshot['Станция']||[])await c.query('insert into coursework.stations(code,name) values($1,$2) on conflict(code) do nothing',[station['код'],station['название']]);
 await c.query('commit');mkdirSync('../evidence',{recursive:true});writeFileSync('../evidence/legacy-import.json',JSON.stringify({date:new Date().toISOString(),mode:'Lossless historical archive; stations also normalized; legacy tickets have no inferred account ownership',counts},null,2));
 console.log(counts);
}catch(e){await c.query('rollback');throw e;}finally{await c.end();}
