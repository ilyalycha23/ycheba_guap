import { useMemo, useState, type FormEvent } from 'react';
import { ArrowDownUp, ArrowLeft, ArrowRight, CalendarDays, Check, ChevronRight, Clock3, Info, MapPin, Search, Ticket, TrainFront, UserRound } from 'lucide-react';
import type { ActionRunner, RailwayState, Row } from '../types';
import { arrival, clock, date, departure, destination, duration, id, list, localDay, money, moscowDay, name, origin, tripNumber, value } from '../lib/format';
import { Banner, Confirm, Empty, Modal, Spinner, Status } from './ui';
import { request } from '../lib/api';
import { Benefits, Hero } from './Hero';

export interface PassengerProps {
  stations: Row[]; trips: Row[]; state: RailwayState; user: Row | null; loading: boolean; stateLoading: boolean;
  stateError: string; busy: boolean; run: ActionRunner; login: () => void; refresh: () => void;
  view: 'search' | 'bookings'; setView: (view: 'search' | 'bookings') => void;
}
function RouteLine({ trip, stations }: { trip: Row; stations: Row[] }) {
  return <div className="route-line"><div><strong>{clock(departure(trip))}</strong><span>{origin(trip, stations)}</span><small>{date(departure(trip))}</small></div><div className="route-connector"><span>{duration(trip)}</span><div><i /><span /><TrainFront size={17} /><span /><i /></div><small>Без пересадок</small></div><div><strong>{clock(arrival(trip))}</strong><span>{destination(trip, stations)}</span><small>{date(arrival(trip))}</small></div></div>;
}

export default function Passenger(props: PassengerProps) {
  const { stations, trips, state, user, loading, stateLoading, stateError, busy, run, login, refresh, view, setView } = props;
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [day, setDay] = useState('');
  const [number, setNumber] = useState('');
  const [filters, setFilters] = useState({ from: '', to: '', day: '', number: '' });
  const [searched, setSearched] = useState(false);
  const [searchError, setSearchError] = useState('');
  const [selectedTrip, setSelectedTrip] = useState<Row | null>(null);
  const [seatId, setSeatId] = useState('');
  const [carriage, setCarriage] = useState('');
  const [bookingError, setBookingError] = useState('');
  const [booked, setBooked] = useState<Row | null>(null);
  const [cancel, setCancel] = useState<Row | null>(null);
  const [cancelError, setCancelError] = useState('');
  const [bookingFilter, setBookingFilter] = useState('active');
  const [visibleBookings, setVisibleBookings] = useState(3);
  const [sort, setSort] = useState('departure');
  const [searchTrips, setSearchTrips] = useState<Row[] | null>(null);
  const [searching, setSearching] = useState(false);
  const filtered = useMemo(() => (searchTrips ?? trips).filter(t => {
    return (!filters.from || value(t, 'departure_station_id') === filters.from)
      && (!filters.to || value(t, 'arrival_station_id') === filters.to)
      && (!filters.day || moscowDay(departure(t)) === filters.day)
      && (!filters.number || tripNumber(t).toLowerCase().includes(filters.number.toLowerCase()));
  }).sort((a, b) => sort === 'price' ? Number(a.price) - Number(b.price) : new Date(departure(a)).getTime() - new Date(departure(b)).getTime()), [trips, searchTrips, filters, sort]);
  const currentTrip = selectedTrip ? state.trips.find(t => id(t) === id(selectedTrip)) || trips.find(t => id(t) === id(selectedTrip)) || selectedTrip : null;
  const seats = currentTrip ? state.seats.filter(s => value(s, 'trip_id') === id(currentTrip)) : [];
  const carriages = [...new Set(seats.map(s => value(s, 'carriage')))].sort((a, b) => Number(a) - Number(b));
  const activeCarriage = carriages.includes(carriage) ? carriage : carriages[0];
  const currentSeat = seats.find(s => id(s) === seatId);
  const bookingRows = state.bookings.filter(b => bookingFilter === 'all' || (bookingFilter === 'active' ? ['confirmed', 'boarded'].includes(value(b, 'status')) : !['confirmed', 'boarded'].includes(value(b, 'status'))));

  async function search(event: FormEvent) {
    event.preventDefault();
    if (from && from === to) { setSearchError('Станции отправления и прибытия должны отличаться.'); return; }
    if (searching) return;
    setSearchError(''); setSearching(true);
    try {
      const params = new URLSearchParams();
      if (from) params.set('from', from); if (to) params.set('to', to);
      if (day) params.set('date', day); if (number.trim()) params.set('number', number.trim());
      const result = await request<{trips: Row[]}>(`/search?${params}`);
      setSearchTrips(result.trips); setFilters({from,to,day,number:number.trim()}); setSearched(true);
      document.getElementById('train-results')?.scrollIntoView({behavior:'smooth',block:'start'});
    } catch (e) { setSearchError(e instanceof Error ? e.message : 'Не удалось найти рейсы'); }
    finally { setSearching(false); }
  }
  function openTrip(trip: Row) {
    setSelectedTrip(trip); setSeatId(''); setCarriage(''); setBookingError(''); setBooked(null);
    if (user) refresh();
  }
  async function book(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!currentTrip || !currentSeat || busy) return;
    setBookingError('');
    try {
      const data = await run('book', { trip_id: id(currentTrip), seat_id: seatId, passenger_name: String(new FormData(event.currentTarget).get('passenger_name')).trim() });
      if (!data) throw new Error('Сервер подтвердил операцию, но не вернул бронь. Обновите «Мои брони», прежде чем повторять оформление.');
      setBooked(data);
    } catch (e) { setBookingError(e instanceof Error ? e.message : 'Не удалось оформить бронь.'); }
  }

  if (view === 'bookings') return <div className="bookings-page page-enter">
    <div className="page-heading"><div><div className="eyebrow">ЛИЧНЫЙ КАБИНЕТ</div><h1>Мои брони</h1><p>Все ваши поездки и история оформлений.</p></div><button className="button secondary" onClick={() => setView('search')}><Search size={17} />Найти поезд</button></div>
    {!user ? <Empty title="Ваши поездки будут здесь" action={<button className="button primary" onClick={login}>Войти в аккаунт <ArrowRight size={17} /></button>}>Войдите, чтобы увидеть свои брони и управлять ими.</Empty> : <>
      <div className="section-toolbar"><div className="tabs"><button className={bookingFilter === 'active' ? 'active' : ''} onClick={() => { setBookingFilter('active'); setVisibleBookings(3); }}>Предстоящие</button><button className={bookingFilter === 'history' ? 'active' : ''} onClick={() => { setBookingFilter('history'); setVisibleBookings(3); }}>История</button><button className={bookingFilter === 'all' ? 'active' : ''} onClick={() => { setBookingFilter('all'); setVisibleBookings(3); }}>Все брони</button></div><button className="text-button" onClick={refresh} disabled={stateLoading}>Обновить</button></div>
      {stateError ? <Banner>{stateError}</Banner> : null}
      {stateLoading ? <Spinner text="Загружаем ваши брони…" /> : bookingRows.length ? <><div className="booking-list">{bookingRows.slice(0, visibleBookings).map(b => {
        const trip = state.trips.find(t => id(t) === value(b, 'trip_id')) || {};
        const seat = state.seats.find(s => id(s) === value(b, 'seat_id')) || {};
        const canCancel = value(b, 'status') === 'confirmed' && !b.boarded_at && new Date(departure(trip)).getTime() > Date.now();
        return <article className="booking-card" key={id(b)}><div className="booking-top"><div><Ticket size={19} /><strong>Поезд {tripNumber(trip)}</strong><span className="muted">Бронь № {id(b).slice(0, 8).toUpperCase()}</span></div><Status status={b.status} /></div><RouteLine trip={trip} stations={stations} /><div className="booking-bottom"><div><span className="muted">Пассажир</span><strong>{value(b, 'passenger_name')}</strong></div><div><span className="muted">Вагон · место</span><strong>{value(seat, 'carriage') || value(b, 'carriage') || '—'} · {value(seat, 'number') || value(b, 'seat_number') || '—'}</strong></div><div><span className="muted">Стоимость</span><strong>{money(b.price)}</strong></div>{canCancel ? <button className="text-button danger" disabled={busy} onClick={() => { setCancel(b); setCancelError(''); }}>Отменить бронь</button> : <span className="booking-date">Оформлена {date(b.created_at, true)}</span>}</div>{value(b, 'status') === 'trip_cancelled' ? <div className="inline-note"><Info size={16} />Перевозчик отменил рейс. Бронь больше не действует.</div> : null}{b.boarded_at ? <div className="inline-note"><Check size={16} />Посадка отмечена {date(b.boarded_at, true)}</div> : null}</article>;
      })}</div>{bookingRows.length > visibleBookings ? <button className="button secondary" type="button" onClick={() => setVisibleBookings(n => n + 3)}>Показать ещё ({bookingRows.length - visibleBookings})</button> : null}</> : <Empty title={bookingFilter === 'active' ? 'Самое время спланировать поездку' : 'Здесь пока нет броней'} action={<button className="button primary" onClick={() => setView('search')}>Выбрать направление <ArrowRight size={17} /></button>}>Подтверждённые брони и их статусы появятся после оформления.</Empty>}
    </>}
    {cancel ? <Confirm title="Отменить бронь?" busy={busy} label="Да, отменить" onClose={() => setCancel(null)} onConfirm={async () => { try { await run('cancel_booking', { id: id(cancel) }); setCancel(null); } catch (e) { setCancelError(e instanceof Error ? e.message : 'Не удалось отменить бронь.'); } }}><p>Место снова станет доступно другим пассажирам. Запись об отменённой брони останется в истории.</p>{cancelError ? <Banner>{cancelError}</Banner> : null}</Confirm> : null}
  </div>;

  return <div className="page-enter"><Hero />
    <section className="search-panel" aria-labelledby="search-title"><div className="search-panel-top"><h2 id="search-title"><TrainFront size={19} /> Билеты на поезд</h2><span>В одну сторону · без пересадок</span></div>
      <form onSubmit={search}><div className="search-fields"><label className="station-field"><span><MapPin size={15} /> Откуда</span><select value={from} onChange={e => setFrom(e.target.value)} aria-label="Станция отправления"><option value="">Все станции</option>{stations.map(s => <option key={id(s)} value={id(s)}>{name(s)}</option>)}</select></label><button className="swap-button" type="button" title="Поменять станции местами" aria-label="Поменять станции местами" onClick={() => { setFrom(to); setTo(from); }}><ArrowDownUp size={18} /></button><label className="station-field"><span><MapPin size={15} /> Куда</span><select value={to} onChange={e => setTo(e.target.value)} aria-label="Станция прибытия"><option value="">Все станции</option>{stations.map(s => <option key={id(s)} value={id(s)}>{name(s)}</option>)}</select></label><label className="date-field"><span><CalendarDays size={15} /> Дата отправления</span><input aria-label="Дата отправления" type="date" min={localDay()} value={day} onChange={e => setDay(e.target.value)} /></label><button className="button primary search-submit" disabled={loading || searching}><Search size={19} />{searching ? 'Ищем…' : 'Найти поезд'}</button></div><div className="search-bottom"><p><Info size={14} />Бронируйте место на весь маршрут. Промежуточные остановки — в карточке рейса.</p><label className="train-number-field"><span>Номер поезда</span><input value={number} onChange={e => setNumber(e.target.value)} placeholder="Любой" maxLength={24} /></label></div></form>
      {searchError ? <Banner>{searchError}</Banner> : null}
    </section>
    <Benefits />
    <section className="results-section" id="train-results"><div className="section-heading"><div><div className="eyebrow">ВЫБИРАЙТЕ СВОЙ МАРШРУТ</div><h2>{searched ? 'Подходящие рейсы' : 'Отправляемся в путь'}</h2><p>{loading ? 'Получаем актуальное расписание' : filtered.length ? `Рейсов в расписании: ${filtered.length}. Время московское.` : 'Актуальное расписание перевозчика'}</p></div><label className="sort-field"><span>Сначала</span><select value={sort} onChange={e => setSort(e.target.value)}><option value="departure">По времени отправления</option><option value="price">По стоимости</option></select></label></div>
      {loading ? <div className="skeleton-list" role="status" aria-label="Загрузка рейсов">{[1, 2, 3].map(n => <div className="skeleton-card" key={n}><i /><i /><i /></div>)}</div> : filtered.length ? <div className="trip-list">{filtered.map(trip => <article className="trip-card" key={id(trip)}><div className="trip-label"><span className="train-icon"><TrainFront size={22} strokeWidth={1.7} /></span><div><strong>Поезд {tripNumber(trip)}</strong><span>{value(trip, 'name') || 'Пассажирский'}</span></div><span className="trip-direct"><Check size={12} />Прямой</span></div><RouteLine trip={trip} stations={stations} /><div className="trip-purchase"><span>{Number(trip.available_seats) > 0 ? `Свободных мест: ${trip.available_seats}` : Number(trip.available_seats) === 0 ? 'Свободных мест нет' : 'Места в карточке рейса'}</span><strong>{money(trip.price)}</strong><button className="button primary" onClick={() => openTrip(trip)}>Выбрать место <ChevronRight size={16} /></button></div></article>)}</div> : <Empty title={searched ? 'Рейсы не найдены' : 'Расписание пока не опубликовано'} action={searched ? <button className="button secondary" onClick={() => { setFrom(''); setTo(''); setDay(''); setNumber(''); setFilters({ from: '', to: '', day: '', number: '' }); setSearched(false); setSearchTrips(null); }}>Сбросить фильтры</button> : undefined}>{searched ? 'Попробуйте другую дату или соседнюю станцию. Можно оставить дату пустой и посмотреть все отправления.' : 'Как только перевозчик откроет продажи, здесь появятся доступные отправления.'}</Empty>}
    </section>
    <aside className="travel-note"><div className="travel-note-icon"><Ticket size={29} strokeWidth={1.5} /></div><div><h3>Поездка начинается с одного решения</h3><p>Выберите место, укажите пассажира — и бронь будет в вашем кабинете.</p></div><span>Учебный сервис<br /><strong>Без онлайн-оплаты</strong></span></aside>
    {currentTrip ? <Modal wide title={booked ? 'Бронь подтверждена' : `Поезд ${tripNumber(currentTrip)} · выбор места`} onClose={() => { if (!busy) { setSelectedTrip(null); setBooked(null); } }}>
      {booked ? <div className="booking-success"><div className="success-check"><Check size={35} /></div><h3>Хорошей поездки!</h3><p>Бронь № {id(booked).slice(0, 8).toUpperCase()} сохранена. Все детали — в личном кабинете.</p><Status status={booked.status} /><div className="success-details"><span>{origin(currentTrip, stations)} <ArrowRight size={16} /> {destination(currentTrip, stations)}</span><strong>{date(departure(currentTrip), true)}</strong><span>Вагон {value(currentSeat, 'carriage')}, место {value(currentSeat, 'number')}</span><strong>{money(booked.price)}</strong></div><button className="button primary" onClick={() => { setSelectedTrip(null); setBooked(null); setView('bookings'); }}>Перейти к моим броням <ArrowRight size={17} /></button></div> : <>
        <RouteLine trip={currentTrip} stations={stations} /><div className="trip-stops"><span><MapPin size={15} />Маршрут</span>{list(currentTrip.stops).length ? list(currentTrip.stops).map((s, i) => <span key={String(s.station_id || i)}>{i ? <ChevronRight size={13} /> : null}{value(s, 'name', 'station_name') || name(stations.find(st => id(st) === value(s, 'station_id')) || {})}</span>) : <span>{origin(currentTrip, stations)} → {destination(currentTrip, stations)}</span>}</div>
        {!user ? <Empty title="Войдите, чтобы выбрать место" action={<button className="button primary" onClick={login}><UserRound size={17} />Войти или зарегистрироваться</button>}>Расписание открыто всем. Для бронирования понадобится аккаунт.</Empty> : stateLoading ? <Spinner text="Проверяем свободные места…" /> : stateError ? <Banner>{stateError}<button className="text-button" onClick={refresh}>Повторить</button></Banner> : <>
          {value(currentTrip, 'status') && value(currentTrip, 'status') !== 'published' ? <Banner>Продажи этого рейса закрыты. Выберите другое отправление.</Banner> : null}
          <div className="seat-layout"><div className="seat-map-area"><div className="seat-toolbar"><h3>Выберите место</h3><button className="text-button" disabled={stateLoading || busy} onClick={refresh}>Обновить места</button></div><div className="carriage-tabs">{carriages.map(c => <button key={c} className={activeCarriage === c ? 'active' : ''} onClick={() => { setCarriage(c); setSeatId(''); }}>Вагон {c}</button>)}</div>{seats.length ? <><div className="carriage-shell"><div className="carriage-direction"><ArrowLeft size={14} /> Направление движения</div><div className="seat-grid">{seats.filter(s => value(s, 'carriage') === activeCarriage).sort((a, b) => Number(a.number) - Number(b.number)).map(seat => <button type="button" key={id(seat)} aria-pressed={id(seat) === seatId} aria-label={`Место ${seat.number}, ${seat.available === true ? 'свободно' : 'занято'}`} disabled={seat.available !== true || busy} className={`seat ${id(seat) === seatId ? 'selected' : ''}`} onClick={() => { setSeatId(id(seat)); setBookingError(''); }}>{String(seat.number)}</button>)}</div></div><div className="seat-legend"><span><i />Свободно</span><span><i className="taken" />Занято</span><span><i className="chosen" />Ваш выбор</span></div></> : <Empty title="Места пока недоступны">Обновите данные или выберите другое отправление.</Empty>}</div><form className="booking-form stack-form" onSubmit={book}><div className="eyebrow">ВАША ПОЕЗДКА</div><h3>{currentSeat ? `Вагон ${currentSeat.carriage}, место ${currentSeat.number}` : 'Выберите свободное место'}</h3><label>ФИО пассажира<input name="passenger_name" autoComplete="name" placeholder="Фамилия Имя Отчество" defaultValue={value(user, 'name')} required minLength={2} maxLength={160} /></label><div className="booking-total"><span>К оформлению</span><strong>{money(currentTrip.price)}</strong></div><p className="muted small">Учебная бронь подтверждается сразу, без оплаты. Место закрепляется после ответа сервера.</p>{bookingError ? <Banner>{bookingError}</Banner> : null}<button className="button primary full" disabled={busy || !currentSeat || currentSeat.available !== true || value(currentTrip, 'status') !== 'published'}>{busy ? 'Оформляем…' : 'Подтвердить бронь'}<ArrowRight size={17} /></button></form></div>
        </>}
      </>}
    </Modal> : null}
  </div>;
}
