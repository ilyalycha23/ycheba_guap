// Compare the local HTTP API with the same Supabase PostgreSQL schema it is meant to serve.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createClient} from '@supabase/supabase-js';
import {createPool} from '../server/db.js';

const origin=process.env.COURSEWORK_API_ORIGIN || 'http://127.0.0.1:4311';
const pool=createPool();
const ids=items=>items.map(item=>item.id).sort();
const request=async(path,token)=>{
  const response=await fetch(origin+path,{headers:token ? {Authorization:`Bearer ${token}`} : {}});
  if(!response.ok)throw new Error(`${path}: HTTP ${response.status}`);
  return response.json();
};

try {
  const api=await request('/api/bootstrap');
  const dbTrips=(await pool.query("SELECT id FROM coursework.trips WHERE status='published' AND departure_at>now() ORDER BY departure_at")).rows;
  const dbStations=(await pool.query("SELECT s.id FROM coursework.stations s WHERE EXISTS (SELECT 1 FROM coursework.trips t WHERE t.status='published' AND t.departure_at>now() AND s.id IN (t.departure_station_id,t.arrival_station_id))")).rows;
  assert.deepEqual(ids(api.trips),ids(dbTrips));
  assert.deepEqual(ids(api.stations),ids(dbStations));

  const trip=api.trips[0];
  if(!trip)throw new Error('No future published trip available for comparison');
  const result=await request(`/api/search?from=${trip.departure_station_id}&to=${trip.arrival_station_id}&number=${encodeURIComponent(trip.train_number)}`);
  const matching=(await pool.query("SELECT id FROM coursework.trips WHERE status='published' AND departure_at>now() AND departure_station_id=$1 AND arrival_station_id=$2 AND train_number ILIKE $3",[trip.departure_station_id,trip.arrival_station_id,`%${trip.train_number}%`])).rows;
  assert.deepEqual(ids(result.trips),ids(matching));

  const account=JSON.parse(readFileSync(new URL('../.demo-accounts.json',import.meta.url),'utf8')).find(row=>row.email==='passenger1@railway.test');
  if(!account)throw new Error('Passenger demo account is missing');
  const client=createClient(process.env.SUPABASE_URL,process.env.SUPABASE_PUBLISHABLE_KEY,{auth:{persistSession:false,autoRefreshToken:false}});
  const {data,error}=await client.auth.signInWithPassword({email:account.email,password:account.password});
  if(error||!data.session)throw new Error('Demo Auth sign-in failed');
  const state=await request('/api/state?role=passenger',data.session.access_token);
  const dbBookings=(await pool.query('SELECT id FROM coursework.bookings WHERE owner_id=$1',[data.user.id])).rows;
  assert.deepEqual(ids(state.bookings),ids(dbBookings));
  console.log(JSON.stringify({ok:true,schema:'coursework',project:new URL(process.env.SUPABASE_URL).hostname,stations:api.stations.length,futureTrips:api.trips.length,searchResults:result.trips.length,passengerBookings:state.bookings.length},null,2));
}finally {
  await pool.end();
}
