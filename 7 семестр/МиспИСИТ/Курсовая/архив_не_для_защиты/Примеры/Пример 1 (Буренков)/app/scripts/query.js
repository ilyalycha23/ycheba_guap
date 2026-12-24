import { readFile } from 'node:fs/promises';
import { resolve, isAbsolute } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createPool } from '../server/db.js';

const root = fileURLToPath(new URL('../../', import.meta.url));
const args = process.argv.slice(2);
let filename, local = false;
const params = [];
for (let i=0; i<args.length; i++) {
  if (args[i] === '--local') local = true;
  else if (args[i] === '--param') {
    const match = /^([a-z_]+)=(.*)$/s.exec(args[++i] ?? '');
    if (!match) throw new Error('--param requires name=value');
    params.push([`demo.${match[1]}`, match[2]]);
  } else if (!filename && !args[i].startsWith('--')) filename=args[i];
  else throw new Error('Usage: node app/scripts/query.js sql/file.sql [--local] [--param name=value]');
}
if (!filename) throw new Error('SQL file is required');
// Relative filenames are always relative to coursework root, independent of cwd.
const sql = await readFile(isAbsolute(filename) ? filename : resolve(root,filename),'utf8');
if (local && !process.env.TEST_DATABASE_URL) throw new Error('TEST_DATABASE_URL is required for --local');
if (local) {
  const url = new URL(process.env.TEST_DATABASE_URL);
  if (decodeURIComponent(url.pathname) !== '/coursework_test') throw new Error('--local requires coursework_test database');
}
const pool=createPool(local ? process.env.TEST_DATABASE_URL : process.env.DATABASE_URL,{localTest:local});
let client;
try {
  client=await pool.connect();
  client.on('notice',notice=>process.stdout.write(`${notice.severity}: ${notice.message}\n`));
  await client.query("SET TIME ZONE 'Europe/Moscow'");
  await client.query("SET statement_timeout='60s'");
  await client.query("SET lock_timeout='8s'");
  for (const [key,value] of params) await client.query('SELECT set_config($1,$2,false)',[key,value]);
  const result=await client.query(sql);
  for (const item of Array.isArray(result) ? result : [result]) {
    if (item.rows.length) process.stdout.write(JSON.stringify(item.rows,null,2)+'\n');
    else if (item.rowCount) process.stdout.write(`${item.command}: ${item.rowCount}\n`);
  }
  process.stdout.write('SQL completed\n');
} catch (error) {
  await client?.query('ROLLBACK').catch(()=>{});
  // Avoid connection strings, SQL parameters, Auth details and PG detail fields.
  process.stderr.write(`SQL failed (${error.code ?? 'ERROR'}): ${error.code?.startsWith('P') ? error.message : 'check SQL, database access and constraints'}\n`);
  process.exitCode=1;
} finally {
  client?.release();
  await pool.end();
}
