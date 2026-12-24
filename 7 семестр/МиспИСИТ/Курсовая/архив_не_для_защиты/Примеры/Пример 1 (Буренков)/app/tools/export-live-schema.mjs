import {writeFileSync,mkdirSync} from 'node:fs';
import {createPool} from '../server/db.js';

// Metadata only: no user rows or credentials enter the report evidence.
const pool=createPool();
try {
  const tables=(await pool.query(`
    SELECT c.relname AS name,
           array_agg(a.attname ORDER BY a.attnum) FILTER (WHERE a.attname IS NOT NULL) AS columns
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    LEFT JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
    WHERE n.nspname='coursework' AND c.relkind='r'
    GROUP BY c.relname ORDER BY c.relname`)).rows;
  const keys=(await pool.query(`
    SELECT src.relname AS source, dst.relname AS target, c.conname AS constraint_name,
           (SELECT array_agg(a.attname ORDER BY u.ord)
              FROM unnest(c.conkey) WITH ORDINALITY AS u(attnum,ord)
              JOIN pg_attribute a ON a.attrelid=c.conrelid AND a.attnum=u.attnum) AS source_columns,
           (SELECT array_agg(a.attname ORDER BY u.ord)
              FROM unnest(c.confkey) WITH ORDINALITY AS u(attnum,ord)
              JOIN pg_attribute a ON a.attrelid=c.confrelid AND a.attnum=u.attnum) AS target_columns
    FROM pg_constraint c
    JOIN pg_class src ON src.oid=c.conrelid
    JOIN pg_namespace n ON n.oid=src.relnamespace
    JOIN pg_class dst ON dst.oid=c.confrelid
    WHERE n.nspname='coursework' AND c.contype='f'
    ORDER BY src.relname,c.conname`)).rows;
  const names=value=>Array.isArray(value)?value:(value ? value.slice(1,-1).split(',') : []);
  const data={captured_at:new Date().toISOString(),project_ref:'uibtzlqaewszbykfwncr',schema:'coursework',source:'Supabase PostgreSQL pg_catalog; actual foreign-key constraints',tables:tables.map(t=>({...t,columns:names(t.columns)})),foreign_keys:keys.map(k=>({...k,source_columns:names(k.source_columns),target_columns:names(k.target_columns)}))};
  mkdirSync('../evidence',{recursive:true});
  writeFileSync('../evidence/live-schema.json',JSON.stringify(data,null,2));
  console.log(`Captured ${tables.length} live tables, ${keys.length} FK constraints`);
} finally { await pool.end(); }
