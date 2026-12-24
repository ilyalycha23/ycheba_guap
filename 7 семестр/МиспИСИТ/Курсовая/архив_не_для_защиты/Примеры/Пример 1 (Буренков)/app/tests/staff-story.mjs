import {chromium,expect} from '@playwright/test';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {createPool} from '../server/db.js';

const users=JSON.parse(readFileSync('.demo-accounts.json','utf8'));
const evidence='../evidence/staff-story';mkdirSync(evidence,{recursive:true});
const browser=await chromium.launch();
const page=await browser.newPage({viewport:{width:1024,height:1000},deviceScaleFactor:1});
const responses=[];
page.on('response',async r=>{if(r.url().endsWith('/api/action'))responses.push({status:r.status(),body:await r.json().catch(()=>({}))});});
const shot=async n=>page.screenshot({path:`${evidence}/${n}.png`});
const nav=label=>page.getByRole('navigation',{name:'Разделы рабочего места'}).getByRole('button',{name:label,exact:true});
async function role(name){
  const response=page.waitForResponse(r=>r.url().includes('/api/state?role='+name));
  await page.getByLabel('Рабочее место',{exact:true}).selectOption(name);
  if((await response).status()!==200)throw Error('Role failed: '+name);
  await expect(page.locator('.workspace-sidebar')).toBeVisible({timeout:15000});
  await expect(page.locator('.workspace .loading-state')).toHaveCount(0,{timeout:15000});
}
async function action(button){
  const response=page.waitForResponse(r=>r.url().endsWith('/api/action'));
  await button.click();const r=await response;const body=await r.json();
  if(r.status()!==200||!body.ok)throw Error(`Action failed ${r.status()}: ${body.message}`);
  await expect(page.locator('.workspace .loading-state')).toHaveCount(0,{timeout:15000});
  return body.data;
}
let ticket;
try {
  await page.goto('http://127.0.0.1:5173');
  const bootstrap=await(await page.request.get('http://127.0.0.1:5173/api/bootstrap')).json();
  const trip=bootstrap.trips.find(t=>t.train_number==='001А'&&new Date(t.departure_at)>new Date());
  if(!trip)throw Error('Future 001А trip is missing');
  await page.getByRole('button',{name:'Войти',exact:true}).click();
  await page.getByLabel('Электронная почта').fill(users[0].email);
  await page.locator('input[name=password]').fill(users[0].password);
  await page.getByRole('dialog').getByRole('button',{name:'Войти в аккаунт',exact:true}).click();
  await page.getByLabel('Рабочее место',{exact:true}).waitFor({timeout:20000});
  await role('station');
  await expect(page.locator('.workspace-main .action-form')).toBeVisible({timeout:15000});
  const pool=createPool();
  let service,shift;
  try {
    service=(await pool.query("SELECT id FROM coursework.service_days WHERE station_id=$1 AND service_date=(now() AT TIME ZONE 'Europe/Moscow')::date AND closed_at IS NULL",[trip.departure_station_id])).rows[0];
    if(!service){
      await page.locator('.workspace-main .action-form select').first().selectOption(trip.departure_station_id);
      for(const text of ['Кассы готовы к работе','Платформы проверены','Зал ожидания готов','Проходы свободны и безопасны'])await page.getByLabel(text).check();
      service=await action(page.getByRole('button',{name:'Открыть обслуживание',exact:true}));
    }
    await expect(page.getByRole('row').filter({hasText:'Санкт-Петербург — Московский'}).first()).toBeVisible();
    await shot('01-station-ready');

    await role('cashier');await nav('Моя смена').click();
    shift=(await pool.query("SELECT id FROM coursework.shifts WHERE user_id=$1 AND station_id=$2 AND role='cashier' AND closed_at IS NULL",[users[0].id,trip.departure_station_id])).rows[0];
    if(!shift){
      await page.locator('.workspace-main .action-form select').first().selectOption(trip.departure_station_id);
      shift=await action(page.getByRole('button',{name:'Открыть смену',exact:true}));
    }
    await expect(page.getByText('Смена открыта · Санкт-Петербург — Московский')).toBeVisible();
    await shot('02-cashier-shift');

    await nav('Оформление билета').click();
    await page.getByLabel('Выберите рейс').selectOption(trip.id);
    const form=page.locator('.workspace-main .action-form');
    const available=form.getByLabel('Свободное место');
    const selected=await available.locator('option:not([value=""])').first().getAttribute('value');
    if(!selected)throw Error('No available seat');
    await available.selectOption(selected);
    const passenger='Мария Тестовая';
    await form.getByLabel('ФИО пассажира').fill(passenger);
    await shot('03-cashier-form');
    ticket=await action(form.getByRole('button',{name:'Оформить билет',exact:true}));
    if(!ticket?.id)throw Error('Booking not returned');
    await nav('Билеты и возвраты').click();
    await page.getByPlaceholder('ID брони, ФИО или номер поезда').fill(ticket.id.slice(0,8));
    await expect(page.getByRole('row').filter({hasText:ticket.id.slice(0,8).toUpperCase()})).toBeVisible();
    await shot('04-cashier-ticket');
    const row=page.getByRole('row').filter({hasText:ticket.id.slice(0,8).toUpperCase()});
    await row.getByRole('button',{name:'Возврат'}).click();
    await shot('05-return-confirm');
    await action(page.getByRole('dialog').getByRole('button',{name:'Подтвердить возврат',exact:true}));
    await expect(page.getByRole('row').filter({hasText:ticket.id.slice(0,8).toUpperCase()})).toBeVisible();
    await shot('06-returned-ticket');

    const stored=(await pool.query('SELECT id,trip_id,seat_id,shift_id,created_by,passenger_name,channel,status,price,cancelled_at FROM coursework.bookings WHERE id=$1',[ticket.id])).rows[0];
    if(stored?.status!=='cancelled'||stored.channel!=='cashier'||stored.shift_id!==shift.id)throw Error('Stored booking does not match workflow');
    writeFileSync('../evidence/staff-story.json',JSON.stringify({captured_at:new Date().toISOString(),trip_id:trip.id,service_id:service.id,shift_id:shift.id,booking:stored,steps:['service_open','shift_open','book','cashier_bookings','cancel_booking'],responses:responses.map(r=>({status:r.status,action:r.body?.data?.id?'write':'unknown',ok:r.body?.ok}))},null,2));
    console.log('Staff story verified:',stored.id,stored.status,stored.channel);
  }finally{await pool.end();}
}catch(error){await shot('failure');writeFileSync(`${evidence}/failure.txt`,String(error));throw error;}finally{await browser.close();}
