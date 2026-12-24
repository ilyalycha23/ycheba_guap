import type { Row } from '../types';

export function value(row: Row | undefined, ...keys: string[]): string {
  for (const key of keys) if (row?.[key] !== undefined && row[key] !== null) return String(row[key]);
  return '';
}
export function id(row: Row): string { return value(row, 'id', 'code'); }
export function list(input: unknown): Row[] { return Array.isArray(input) ? input.filter(x => x && typeof x === 'object') as Row[] : []; }
export function name(row: Row): string { return value(row, 'name', 'title', 'label', 'number', 'code', 'id'); }
export function money(input: unknown): string {
  const n = Number(input);
  return input !== null && input !== undefined && input !== '' && Number.isFinite(n) ? `${new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 }).format(n)} ₽` : 'Тариф не указан';
}
export function date(input: unknown, time = false): string {
  if (!input) return '—';
  const d = new Date(String(input));
  return Number.isNaN(d.getTime()) ? String(input) : new Intl.DateTimeFormat('ru-RU', time ? { timeZone: 'Europe/Moscow', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' } : { timeZone: 'Europe/Moscow', day: 'numeric', month: 'long', year: 'numeric' }).format(d);
}
export function clock(input: unknown): string {
  if (!input) return '—';
  if (/^\d{2}:\d{2}/.test(String(input))) return String(input).slice(0, 5);
  const d = new Date(String(input));
  return Number.isNaN(d.getTime()) ? '—' : new Intl.DateTimeFormat('ru-RU', { timeZone: 'Europe/Moscow', hour: '2-digit', minute: '2-digit' }).format(d);
}
export function localDay(offset = 0): string {
  return moscowDay(new Date(Date.now() + offset * 86400000).toISOString());
}
export function moscowDay(input: unknown): string {
  if (!input) return '';
  const d = new Date(String(input));
  if (Number.isNaN(d.getTime())) return '';
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Moscow', year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(d);
  return `${parts.find(p => p.type === 'year')?.value}-${parts.find(p => p.type === 'month')?.value}-${parts.find(p => p.type === 'day')?.value}`;
}
export function stationName(stations: Row[], stationId: unknown): string {
  return name(stations.find(s => id(s) === String(stationId)) || {}) || String(stationId || 'Станция не указана');
}
export function duration(trip: Row): string {
  const start = new Date(value(trip, 'departure_at', 'departure')).getTime();
  const end = new Date(value(trip, 'arrival_at', 'arrival')).getTime();
  const mins = Math.round((end - start) / 60000);
  return Number.isFinite(mins) && mins > 0 ? `${Math.floor(mins / 60)} ч ${mins % 60 ? `${mins % 60} мин` : ''}`.trim() : 'Прямой рейс';
}
export function departure(trip: Row): string { return value(trip, 'departure_at', 'departure', 'departure_time'); }
export function arrival(trip: Row): string { return value(trip, 'arrival_at', 'arrival', 'arrival_time'); }
export function tripNumber(trip: Row): string { return value(trip, 'train_number', 'number', 'code') || 'Рейс'; }
export function origin(trip: Row, stations: Row[]): string { return value(list(trip.stops)[0], 'name', 'station_name') || value(trip, 'origin_name', 'from_name', 'departure_station_name') || stationName(stations, trip.origin_id ?? trip.from_station_id ?? trip.departure_station_id); }
export function destination(trip: Row, stations: Row[]): string { return value(list(trip.stops).at(-1), 'name', 'station_name') || value(trip, 'destination_name', 'to_name', 'arrival_station_name') || stationName(stations, trip.destination_id ?? trip.to_station_id ?? trip.arrival_station_id); }
