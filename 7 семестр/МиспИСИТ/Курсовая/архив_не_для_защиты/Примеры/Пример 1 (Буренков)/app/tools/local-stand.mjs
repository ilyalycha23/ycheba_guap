import {spawnSync} from 'node:child_process';
import {existsSync,mkdirSync,writeFileSync,readFileSync,appendFileSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {randomBytes} from 'node:crypto';
import {Client} from 'pg';
import dotenv from 'dotenv';dotenv.config({path:'.env.local',quiet:true});
const bin=process.env.PG_BIN || 'C:/Program Files/PostgreSQL/17/bin';
const root=join(process.env.TEMP || process.env.TMPDIR || '/tmp','railway-coursework-pg');mkdirSync(root,{recursive:true});
const existing=process.env.TEST_DATABASE_URL && new URL(process.env.TEST_DATABASE_URL);
const user=existing?.username || 'course_dev';const password=existing ? decodeURIComponent(existing.password) : randomBytes(20).toString('hex');
const pwfile=join(root,'pw.txt');writeFileSync(pwfile,password,{mode:0o600});
function run(exe,args,allowed=[0],detach=false){const r=spawnSync(join(bin,exe+(process.platform==='win32'?'.exe':'')),args,{encoding:'utf8',windowsHide:true,stdio:detach?'ignore':'pipe',timeout:30000});if(r.error)throw r.error;if(!allowed.includes(r.status))throw Error(r.stderr||r.stdout||exe+' failed');return r;}
let env=readFileSync('.env.local','utf8');
for(const [folder,port,db,key] of [['primary',55432,'coursework_test','TEST_DATABASE_URL'],['subscriber',55433,'coursework_replica','REPLICA_DATABASE_URL']]){
 const dir=join(root,folder);
 if(!existsSync(join(dir,'PG_VERSION'))){run('initdb',['-D',dir,'-U',user,'--pwfile='+pwfile,'-A','scram-sha-256','--encoding=UTF8','--locale=C']);appendFileSync(join(dir,'postgresql.conf'),`\nport=${port}\nlisten_addresses='127.0.0.1'\nwal_level=logical\nmax_replication_slots=4\nmax_wal_senders=4\n`);}
 const status=run('pg_ctl',['-D',dir,'status'],[0,3]);if(status.status!==0)run('pg_ctl',['-D',dir,'-l',join(root,folder+'.log'),'start'],[0],true);
 const url=`postgresql://${encodeURIComponent(user)}:${encodeURIComponent(password)}@127.0.0.1:${port}/postgres`;
 const c=new Client({connectionString:url,connectionTimeoutMillis:5000,query_timeout:10000});await c.connect();try{if(!(await c.query('select 1 from pg_database where datname=$1',[db])).rowCount)await c.query('CREATE DATABASE '+db);}finally{await c.end();}
 const value=url.replace(/\/postgres$/,'/'+db);const line=key+'='+value;env=new RegExp('^'+key+'=.*$','m').test(env)?env.replace(new RegExp('^'+key+'=.*$','m'),line):env+'\n'+line+'\n';
 console.log('Ready',folder,'127.0.0.1:'+port,db);
}
writeFileSync('.env.local',env);
for(const file of ['sql/schema.sql','sql/seed.sql']){const r=spawnSync(process.execPath,['scripts/query.js',file,'--local'],{encoding:'utf8',windowsHide:true,env:{...process.env,TEST_DATABASE_URL:env.match(/^TEST_DATABASE_URL=(.*)$/m)[1]}});if(r.status!==0)throw Error(r.stderr||'SQL setup failed');}
console.log('Local SQL stand ready. Run: node --test tests/backend.integration.test.js; node scripts/measure-index.js; node tests/replication.mjs');
