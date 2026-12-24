import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {createPool} from '../server/db.js';

const root=new URL('../../',import.meta.url);
if(!process.env.TEST_DATABASE_URL) throw new Error('TEST_DATABASE_URL is required');
if(new URL(process.env.TEST_DATABASE_URL).pathname!=='/coursework_test') throw new Error('Requires coursework_test');
const pool=createPool(process.env.TEST_DATABASE_URL,{localTest:true});
const client=await pool.connect();
try {
  const environment=(await client.query('SELECT version(),current_database() AS database,inet_server_addr()::text AS host,inet_server_port() AS port')).rows[0];
  const sql=await readFile(new URL('sql/demoE.sql',root),'utf8');
  const results=await client.query(sql);
  const plans=results.filter(x=>x.command==='EXPLAIN').map(x=>x.rows[0]['QUERY PLAN'][0]);
  if(plans.length!==2) throw new Error('Expected two measured EXPLAIN plans');
  if(plans[0].Plan['Actual Rows']!==plans[1].Plan['Actual Rows']) throw new Error('Before/after result counts differ');
  const evidence={date:new Date().toISOString(),mode:'Local PostgreSQL; temporary 100000-row deterministic dataset; real EXPLAIN ANALYZE BUFFERS',environment,
    rows:100000,sqlFile:'sql/demoE.sql',before:plans[0],after:plans[1],
    interpretation:'Single warm local run on one fixed dataset, not a cloud/API benchmark. Planner settings unchanged. Index build time excluded. Smaller tables may prefer sequential scans.'};
  await mkdir(new URL('evidence/',root),{recursive:true});
  const path=new URL('evidence/index-performance-local.json',root);
  await writeFile(path,JSON.stringify(evidence,null,2)+'\n');
  console.log(JSON.stringify({file:fileURLToPath(path),rows:100000,matchedRows:plans[0].Plan['Actual Rows'],beforeMs:plans[0]['Execution Time'],afterMs:plans[1]['Execution Time'],beforePlan:plans[0].Plan['Node Type'],afterPlan:plans[1].Plan['Node Type']},null,2));
} finally {
  await client.query('ROLLBACK').catch(()=>{});
  client.release();
  await pool.end();
}
