import express from 'express';
import { getPool } from './db.js';
import { createAuthVerifier, HttpError } from './auth.js';
import { bootstrap, search, readState, executeAction } from './service.js';

const businessMessages = {
  'Station service is not open today':'На станции не открыты текущие сутки обслуживания',
  'Your open shift at departure station is required':'Откройте свою смену на станции отправления',
  'Trip is unavailable for booking':'Рейс отменён или уже отправился; оформление недоступно',
  'Seat is already booked':'Это место уже занято. Выберите другое место',
  'Only confirmed future booking can be cancelled before boarding':'Отменить можно только действующую бронь до отправления и посадки',
  'Only future published trip can be cancelled':'Отменить можно только будущий опубликованный рейс',
  'Published trip history cannot be deleted':'Историю опубликованного рейса нельзя удалять',
  'Published trip structure is immutable':'Структуру опубликованного рейса менять нельзя. Отмените его и создайте новый',
  'Cancelled trip is immutable':'Отменённый рейс нельзя изменять',
  'Published seat snapshot is immutable':'Места опубликованного рейса нельзя изменять',
};

export function createApp({ pool = getPool(), verifyToken = createAuthVerifier() } = {}) {
  const app = express();
  app.disable('x-powered-by');
  app.use((req,res,next)=>{
    const origin=req.headers.origin;
    const allowed=(process.env.APP_ORIGIN || 'http://localhost:5173,http://127.0.0.1:5173').split(',').map(x=>x.trim());
    if(origin && allowed.includes(origin)) {
      res.set('Access-Control-Allow-Origin',origin);
      res.vary('Origin');
      res.set('Access-Control-Allow-Headers','Authorization,Content-Type');
      res.set('Access-Control-Allow-Methods','GET,POST,OPTIONS');
    }
    res.set('Cache-Control','no-store');
    if(req.method==='OPTIONS') return res.sendStatus(204);
    next();
  });
  app.use(express.json({limit:'256kb'}));
  app.get('/api/health',async(req,res,next)=>{
    try { await pool.query('SELECT 1'); res.json({ok:true}); } catch(error) { next(error); }
  });
  app.use('/api',async(req,res,next)=>{
    try {
      const header=req.headers.authorization;
      req.user=null;
      if(header) {
        const match=/^Bearer (\S+)$/i.exec(header);
        if(!match) throw new HttpError(401,'Некорректный заголовок Authorization','UNAUTHORIZED');
        const verified=await verifyToken(match[1]);
        req.user={...verified,name:verified.user_metadata?.full_name || verified.email || ''};
        // Profile data is descriptive only. No roles are ever derived from user metadata.
        await pool.query('INSERT INTO coursework.profiles(id,email,name) VALUES($1,$2,$3) ON CONFLICT(id) DO UPDATE SET email=excluded.email,name=excluded.name',[req.user.id,req.user.email??'',req.user.name]);
      }
      next();
    } catch(error) { next(error); }
  });
  app.get('/api/bootstrap',async(req,res,next)=>{
    try { res.json(await bootstrap(pool,req.user)); } catch(error) { next(error); }
  });
  app.get('/api/search',async(req,res,next)=>{
    try { res.json(await search(pool,req.query)); } catch(error) { next(error); }
  });
  app.use('/api',(req,res,next)=>req.user ? next() : next(new HttpError(401,'Войдите в систему','UNAUTHORIZED')));
  app.get('/api/state',async(req,res,next)=>{
    try { res.json(await readState(pool,req.user,req.query.role??'passenger')); } catch(error) { next(error); }
  });
  app.post('/api/action',async(req,res,next)=>{
    try {
      const {action,role,payload}=req.body??{};
      res.json(await executeAction(pool,req.user,role,action,payload));
    } catch(error) { next(error); }
  });
  app.use((req,res)=>res.status(404).json({ok:false,code:'NOT_FOUND',message:'Маршрут API не найден'}));
  app.use((error,req,res,next)=>{
    const mapped={
      '42501':[403,'FORBIDDEN','Недостаточно прав'],
      P0002:[404,'NOT_FOUND','Запись не найдена'],
      P0001:[409,'BUSINESS_RULE',businessMessages[error.message] || 'Операция недоступна в текущем состоянии данных'],
      '23505':[409,'CONFLICT','Запись уже существует: место, смена или объект заняты'],
      '23503':[400,'INVALID_REFERENCE','Связанная запись не найдена'],
      '23514':[400,'VALIDATION_ERROR','Нарушено ограничение данных'],
      '23502':[400,'VALIDATION_ERROR','Не заполнено обязательное поле'],
      '22P02':[400,'VALIDATION_ERROR','Неверный формат значения'],
      '22007':[400,'VALIDATION_ERROR','Неверная дата'], '22008':[400,'VALIDATION_ERROR','Недопустимая дата'],
      '22023':[400,'VALIDATION_ERROR',error.message==='Cancellation reason required' ? 'Укажите причину отмены рейса (не менее трёх символов)' : 'Недопустимый параметр операции'],
      '55P03':[409,'RETRY','Объект занят другой операцией, повторите запрос'],
      '40P01':[409,'RETRY','Конфликт транзакций, повторите запрос'],
      '40001':[409,'RETRY','Данные изменились, повторите запрос'],
      '57014':[503,'TIMEOUT','Превышено время ожидания БД'],
    }[error.code];
    let status=error.status || mapped?.[0] || 503;
    const code=error instanceof HttpError ? error.code : mapped?.[1] || 'DATABASE_UNAVAILABLE';
    let message=error instanceof HttpError ? error.message : mapped?.[2] || 'База данных недоступна. Операция не подтверждена';
    if(error.type==='entity.parse.failed') {status=400;message='Некорректный JSON';}
    if(error.type==='entity.too.large') {status=413;message='Слишком большой запрос';}
    if(!mapped && !(error instanceof HttpError) && status!==400) console.error('API error:',error.code || error.name);
    res.status(status).json({ok:false,code,message});
  });
  return app;
}
