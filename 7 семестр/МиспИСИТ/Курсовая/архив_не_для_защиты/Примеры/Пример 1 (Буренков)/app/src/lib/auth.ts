import { createClient } from '@supabase/supabase-js';

const url = import.meta.env.VITE_SUPABASE_URL?.trim();
const key = import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY?.trim();
export const authConfigured = Boolean(url && key);
export const supabase = url && key ? createClient(url, key, {
  auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
}) : null;

export function authMessage(message: string): string {
  if (/invalid login credentials/i.test(message)) return 'Неверный email или пароль. Проверьте данные и попробуйте ещё раз.';
  if (/email not confirmed/i.test(message)) return 'Подтвердите email по ссылке из письма, затем войдите.';
  if (/already registered|already been registered/i.test(message)) return 'Этот email уже зарегистрирован. Войдите в аккаунт.';
  if (/rate limit|too many requests/i.test(message)) return 'Слишком много попыток. Подождите немного и повторите.';
  if (/fetch|network/i.test(message)) return 'Не удалось связаться с сервисом входа. Проверьте подключение.';
  return message;
}
