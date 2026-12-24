import { pathToFileURL } from 'node:url';
import { createApp } from './app.js';
import { getPool } from './db.js';

export { createApp } from './app.js';
export { createPool, getPool } from './db.js';

if(process.argv[1] && import.meta.url===pathToFileURL(process.argv[1]).href) {
  const pool=getPool();
  const port=Number(process.env.PORT || 4311);
  const server=createApp({pool}).listen(port,process.env.HOST || '127.0.0.1',()=>console.log(`Railway API http://127.0.0.1:${port}`));
  let stopping=false;
  const stop=()=>{
    if(stopping) return; stopping=true;
    server.close(async()=>{ await pool.end(); process.exit(0); });
    setTimeout(()=>process.exit(1),10000).unref();
  };
  process.on('SIGINT',stop); process.on('SIGTERM',stop);
}
