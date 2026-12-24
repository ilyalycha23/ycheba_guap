import { supabase } from './auth';
import type { Row } from '../types';

export async function request<T>(path: string, options: { signal?: AbortSignal; body?: Row } = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (supabase) {
    const { data, error } = await supabase.auth.getSession();
    if (error) throw new Error('Не удалось обновить сессию. Войдите снова.');
    if (data.session) headers.Authorization = `Bearer ${data.session.access_token}`;
  }
  if (options.body) headers['Content-Type'] = 'application/json';
  const timeout = AbortSignal.timeout(20000);
  const controller = new AbortController();
  const abort = () => controller.abort();
  timeout.addEventListener('abort', abort);
  options.signal?.addEventListener('abort', abort);
  if (options.signal?.aborted) controller.abort();
  try {
    const response = await fetch(`/api${path}`, {
      method: options.body ? 'POST' : 'GET', headers, signal: controller.signal,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
    const raw = await response.text();
    let data: T & { ok?: boolean; message?: string; error?: string };
    try { data = JSON.parse(raw); }
    catch { throw new Error('Сервер вернул непонятный ответ. Проверьте, что API запущен, и повторите запрос.'); }
    if (!response.ok || data.ok === false) throw new Error(data.message || data.error || (response.status === 401 ? 'Войдите в аккаунт, чтобы продолжить.' : `Не удалось выполнить запрос (${response.status}).`));
    return data;
  } catch (error) {
    if (options.signal?.aborted) throw new DOMException('Запрос отменён', 'AbortError');
    if (timeout.aborted) throw new Error('Сервер отвечает слишком долго. Повторите запрос немного позже.');
    if (error instanceof TypeError) throw new Error('Нет соединения с сервером. Проверьте подключение и повторите.');
    throw error;
  } finally {
    timeout.removeEventListener('abort', abort);
    options.signal?.removeEventListener('abort', abort);
  }
}
