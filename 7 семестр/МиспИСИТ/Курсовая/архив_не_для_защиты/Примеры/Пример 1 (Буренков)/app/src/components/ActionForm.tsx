import { useState, type Dispatch, type FormEvent, type SetStateAction } from 'react';
import { ArrowDown, ArrowUp, Check, LoaderCircle, Plus, Trash2 } from 'lucide-react';
import type { ActionRunner, Row } from '../types';
import { id, name } from '../lib/format';
import { Banner } from './ui';

export type Drafts = Record<string, Row>;
export interface Field {
  key: string; label: string; type?: 'text' | 'number' | 'date' | 'datetime-local' | 'textarea' | 'select' | 'checkbox' | 'stations';
  options?: { value: string; label: string }[]; placeholder?: string; min?: number; max?: number; step?: string;
  hint?: string; optional?: boolean; defaultValue?: unknown;
}
export interface FormSpec { action: string; title: string; description?: string; submit: string; fields: Field[]; base?: Row; transform?: (data: Row) => Row }
export interface DraftProps { drafts: Drafts; setDrafts: Dispatch<SetStateAction<Drafts>> }
export function options(rows: Row[]) { return rows.map(row => ({ value: id(row), label: name(row) })); }

export default function ActionForm({ spec, formKey, drafts, setDrafts, run, busy, onSuccess }: DraftProps & { spec: FormSpec; formKey: string; run: ActionRunner; busy: boolean; onSuccess?: () => void }) {
  const [error, setError] = useState('');
  const values = drafts[formKey] || {};
  function get(field: Field) { return values[field.key] ?? field.defaultValue ?? (field.type === 'checkbox' ? false : field.type === 'stations' ? ['', ''] : ''); }
  function update(key: string, value: unknown) { setDrafts(previous => ({ ...previous, [formKey]: { ...previous[formKey], [key]: value } })); }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setError('');
    try {
      let payload: Row = { ...spec.base };
      for (const field of spec.fields) {
        const input = get(field);
        if (field.optional && (input === '' || input === undefined)) continue;
        if (field.type === 'number') payload[field.key] = Number(input);
        else if (field.type === 'datetime-local') payload[field.key] = `${input}${String(input).length === 16 ? ':00' : ''}+03:00`;
        else if (field.type === 'stations') {
          const stationIds = (input as string[]).filter(Boolean);
          if (stationIds.length < 2 || new Set(stationIds).size !== stationIds.length) throw new Error('В маршруте нужны хотя бы две разные станции без повторов.');
          payload[field.key] = stationIds;
        } else payload[field.key] = typeof input === 'string' ? input.trim() : input;
      }
      if (spec.transform) payload = spec.transform(payload);
      await run(spec.action, payload);
      setDrafts(previous => { const next = { ...previous }; delete next[formKey]; return next; });
      onSuccess?.();
    } catch (e) { setError(e instanceof Error ? e.message : 'Операция не выполнена. Данные формы сохранены.'); }
  }
  return <form className="action-form" onSubmit={submit}><div className="form-intro"><h3>{spec.title}</h3>{spec.description ? <p>{spec.description}</p> : null}</div>{error ? <Banner>{error}</Banner> : null}<div className="form-grid">{spec.fields.map(field => {
    const fieldValue = get(field);
    const fieldId = `field-${formKey}-${field.key}`;
    const hintId = field.hint ? `${fieldId}-hint` : undefined;
    if (field.type === 'stations') {
      const selected = fieldValue as string[];
      return <fieldset className="ordered-stations field-full" key={field.key}><legend>{field.label}</legend><p className="muted small">Порядок станций задаёт направление маршрута.</p>{selected.map((station, index) => <div className="ordered-station" key={index}><span className="stop-number">{String(index + 1).padStart(2, '0')}</span><select aria-label={`Станция ${index + 1}`} required value={station} onChange={e => update(field.key, selected.map((s, i) => i === index ? e.target.value : s))}><option value="">Выберите станцию</option>{field.options?.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select><button type="button" className="icon-button" disabled={index === 0 || busy} aria-label={`Переместить станцию ${index + 1} выше`} onClick={() => { const next = [...selected]; [next[index - 1], next[index]] = [next[index], next[index - 1]]; update(field.key, next); }}><ArrowUp size={16} /></button><button type="button" className="icon-button" disabled={index === selected.length - 1 || busy} aria-label={`Переместить станцию ${index + 1} ниже`} onClick={() => { const next = [...selected]; [next[index + 1], next[index]] = [next[index], next[index + 1]]; update(field.key, next); }}><ArrowDown size={16} /></button><button type="button" className="icon-button" disabled={selected.length <= 2 || busy} aria-label={`Удалить станцию ${index + 1}`} onClick={() => update(field.key, selected.filter((_, i) => i !== index))}><Trash2 size={16} /></button></div>)}<button type="button" className="text-button" disabled={busy} onClick={() => update(field.key, [...selected, ''])}><Plus size={16} />Добавить остановку</button></fieldset>;
    }
    if (field.type === 'checkbox') return <label className="checkbox-field field-full" key={field.key}><input type="checkbox" required={!field.optional} checked={Boolean(fieldValue)} onChange={e => update(field.key, e.target.checked)} /><span><strong>{field.label}</strong>{field.hint ? <small>{field.hint}</small> : null}</span><Check className="checkbox-check" size={17} /></label>;
    return <label key={field.key} htmlFor={fieldId} className={field.type === 'textarea' ? 'field-full' : ''}>{field.label}{field.optional ? <span className="optional"> · необязательно</span> : null}{field.type === 'select' ? <select id={fieldId} required={!field.optional} value={String(fieldValue)} onChange={e => update(field.key, e.target.value)} aria-describedby={hintId}><option value="">Выберите из списка</option>{field.options?.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select> : field.type === 'textarea' ? <textarea id={fieldId} rows={3} value={String(fieldValue)} required={!field.optional} maxLength={2000} placeholder={field.placeholder} onChange={e => update(field.key, e.target.value)} aria-describedby={hintId} /> : <input id={fieldId} type={field.type || 'text'} value={String(fieldValue)} required={!field.optional} min={field.min} max={field.max} step={field.step || (field.type === 'number' ? '1' : undefined)} maxLength={field.type === 'text' || !field.type ? 180 : undefined} placeholder={field.placeholder} onChange={e => update(field.key, e.target.value)} aria-describedby={hintId} />}{field.hint ? <small id={hintId}>{field.hint}</small> : null}</label>;
  })}</div><div className="form-actions"><span className="muted small">Изменения сохраняются на сервере</span><button type="submit" className="button primary" disabled={busy}>{busy ? <LoaderCircle className="spin" size={17} /> : <Plus size={17} />}{busy ? 'Сохраняем…' : spec.submit}</button></div></form>;
}
