import { createClient } from '@supabase/supabase-js';

export const ROLES = ['passenger', 'dispatcher', 'cashier', 'controller', 'catalog', 'station', 'repair', 'inventory', 'superuser'];
export class HttpError extends Error {
  constructor(status, message, code = 'INVALID_REQUEST') { super(message); this.status = status; this.code = code; }
}

export function createAuthVerifier() {
  const url = process.env.SUPABASE_URL || process.env.VITE_SUPABASE_URL;
  const key = process.env.SUPABASE_PUBLISHABLE_KEY || process.env.SUPABASE_ANON_KEY || process.env.VITE_SUPABASE_ANON_KEY;
  if (!url || !key) throw new Error('SUPABASE_URL and SUPABASE_ANON_KEY are required');
  const auth = createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false, detectSessionInUrl: false } });
  return async (token) => {
    const { data, error } = await auth.auth.getUser(token);
    if (error || !data.user || data.user.is_anonymous) throw new HttpError(401, 'Требуется действующий вход в систему', 'UNAUTHORIZED');
    return data.user;
  };
}

export async function contexts(client, userId) {
  const { rows } = await client.query('SELECT role FROM coursework.user_roles WHERE user_id=$1', [userId]);
  const assigned = rows.map(x => x.role);
  return assigned.includes('superuser') ? [...ROLES] : ROLES.filter(x => x === 'passenger' || assigned.includes(x));
}

export function authorize(roles, role) {
  if (!ROLES.includes(role) || !roles.includes(role)) throw new HttpError(403, 'Рабочее место не назначено пользователю', 'FORBIDDEN');
}
