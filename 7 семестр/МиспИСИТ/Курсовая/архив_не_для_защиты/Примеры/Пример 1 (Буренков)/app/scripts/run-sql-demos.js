import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {createPool} from '../server/db.js';

// Reuse ONLY the local identities created by backend.integration.test.js.
// A/C/D roll back their bookings, trip changes and audit records.
const root=new URL('../../',import.meta.url);
if(!process.env.TEST_DATABASE_URL || new URL(process.env.TEST_DATABASE_URL).pathname!=='/coursework_test') throw new Error('Requires TEST_DATABASE_URL for coursework_test');
const suite=JSON.parse(await readFile(new URL('evidence/backend-integration-local.json',root),'utf8'));
if(!suite.results.length || suite.results.some(x=>!x.passed) || suite.cleanupErrors.length) throw new Error('Run passing local backend tests first');
const pool=createPool(process.env.TEST_DATABASE_URL,{localTest:true});
const client=await pool.connect();
const demos=[];
try{
 const profiles=(await client.query('SELECT id,email FROM coursework.profiles WHERE email=ANY($1::text[])',[[`test-${suite.run}-alice@example.invalid`,`test-${suite.run}-admin@example.invalid`]])).rows;
 const passenger=profiles.find(x=>x.email.endsWith('-alice@example.invalid'))?.id;
 const dispatcher=profiles.find(x=>x.email.endsWith('-admin@example.invalid'))?.id;
 if(!passenger||!dispatcher) throw new Error('Local test identities missing');
 await client.query("SET TIME ZONE 'Europe/Moscow'");
 await client.query("SET statement_timeout='60s'");
 await client.query("SET lock_timeout='8s'");
 await client.query("SELECT set_config('demo.passenger',$1,false),set_config('demo.dispatcher',$2,false)",[passenger,dispatcher]);
 let notices=[];
 client.on('notice',n=>notices.push({severity:n.severity,message:n.message}));
 for(const letter of ['A','B','C','D','F','G']) {
  notices=[];
  const sql=await readFile(new URL(`sql/demo${letter}.sql`,root),'utf8');
  const result=await client.query(sql);
  const blocks=(Array.isArray(result)?result:[result]).filter(x=>x.rows.length).map(x=>({command:x.command,rows:x.rows}));
  demos.push({demo:letter,passed:true,notices:[...notices],blocks,
   ...(letter==='F'?{scope:'Diagnostics only; real concurrent execution in backend-integration-local.json'}:{}),
   ...(letter==='G'?{scope:'Local catalog diagnostics only; replication execution evidence maintained separately in replication-local.json'}:{})});
  console.log(`SQL-${letter}: completed (${blocks.length} result blocks, ${notices.length} notices)`);
 }
 await mkdir(new URL('evidence/',root),{recursive:true});
 await writeFile(new URL('evidence/sql-demos-local.json',root),JSON.stringify({date:new Date().toISOString(),mode:'Local coursework_test only; transactional A/C/D rollback; E measured separately',demos},null,2)+'\n');
}finally{
 await client.query('ROLLBACK').catch(()=>{});
 client.release();await pool.end();
}
