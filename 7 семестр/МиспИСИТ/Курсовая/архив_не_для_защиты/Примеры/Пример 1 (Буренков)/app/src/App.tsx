import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { ArrowRight, Clock3, LogOut, Shield, Ticket, TrainFront, UserRound } from 'lucide-react';
import AuthDialog from './components/AuthDialog';
import Passenger from './components/Passenger';
import type { Drafts } from './components/ActionForm';
import { Banner, Spinner } from './components/ui';
import { request } from './lib/api';
import { authMessage, supabase } from './lib/auth';
import { id, value } from './lib/format';
import { emptyState, roleNames, type Bootstrap, type RailwayState, type Role, type Row } from './types';

const Workspace = lazy(() => import('./components/Workspace'));
const emptyBootstrap: Bootstrap = { stations: [], trips: [], roles: [], user: null };
type Notice = { kind: 'success' | 'error' | 'info'; text: string };
const errorText = (error: unknown) => error instanceof Error ? error.message : 'Не удалось получить данные. Повторите запрос.';

export default function App() {
  const [identity, setIdentity] = useState<string | null | undefined>(supabase ? undefined : null);
  const [bootstrap, setBootstrap] = useState<Bootstrap>(emptyBootstrap);
  const [bootLoading, setBootLoading] = useState(true);
  const [bootError, setBootError] = useState('');
  const [revision, setRevision] = useState(0);
  const [selectedRole, setSelectedRole] = useState<Role>('passenger');
  const [snapshot, setSnapshot] = useState<{ key: string; data: RailwayState } | null>(null);
  const [stateLoading, setStateLoading] = useState(false);
  const [stateError, setStateError] = useState('');
  const [authOpen, setAuthOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [view, setView] = useState<'search' | 'bookings'>('search');
  const [drafts, setDrafts] = useState<Drafts>({});
  const actionLock = useRef(false);
  const identityRef = useRef(identity);
  identityRef.current = identity;

  useEffect(() => {
    if (!supabase) return;
    // Keep this callback synchronous: requests read the session outside the Auth lock.
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, session) => {
      setIdentity(session?.user.id ?? null);
    });
    return () => subscription.unsubscribe();
  }, []);

  useEffect(() => {
    setBootstrap(emptyBootstrap); setSnapshot(null); setDrafts({});
    setSelectedRole('passenger'); setStateError(''); setNotice(null);
  }, [identity]);

  useEffect(() => {
    if (identity === undefined) return;
    const controller = new AbortController();
    setBootLoading(true); setBootError('');
    request<Bootstrap>('/bootstrap', { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setBootstrap(data);
    }).catch(error => {
      if (!controller.signal.aborted) setBootError(errorText(error));
    }).finally(() => { if (!controller.signal.aborted) setBootLoading(false); });
    return () => controller.abort();
  }, [identity, revision]);

  const user = bootstrap.user && identity === id(bootstrap.user) ? bootstrap.user : null;
  const availableRoles = user ? bootstrap.roles.map(r => typeof r === 'string' ? r : r.slug)
    .filter((r): r is Role => Object.hasOwn(roleNames, r)) : [];
  const role: Role = availableRoles.includes(selectedRole) ? selectedRole : 'passenger';
  const stateKey = user ? `${id(user)}:${role}` : '';
  const state = snapshot?.key === stateKey ? snapshot.data : emptyState;
  const refresh = useCallback(() => setRevision(n => n + 1), []);

  useEffect(() => {
    if (!stateKey) { setStateLoading(false); return; }
    const controller = new AbortController();
    setStateLoading(true); setStateError('');
    request<RailwayState>(`/state?role=${role}`, { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setSnapshot({ key: stateKey, data });
    }).catch(error => {
      if (!controller.signal.aborted) setStateError(errorText(error));
    }).finally(() => { if (!controller.signal.aborted) setStateLoading(false); });
    return () => controller.abort();
  }, [stateKey, role, revision]);

  useEffect(() => {
    if (!Object.keys(drafts).length) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ''; };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [drafts]);

  async function run(action: string, payload: Row): Promise<Row | undefined> {
    if (!user || actionLock.current) throw new Error('Дождитесь завершения операции или войдите снова.');
    actionLock.current = true; setBusy(true); setNotice(null);
    const owner = identity;
    try {
      const result = await request<{ ok: boolean; message: string; data?: Row }>('/action', { body: { action, role, payload } });
      if (identityRef.current === owner) {
        setNotice({ kind: 'success', text: action === 'book' ? 'Бронь подтверждена' : result.message });
        // A refresh failure must never turn a committed action into a failed action.
        refresh();
      }
      return result.data;
    } finally { actionLock.current = false; setBusy(false); }
  }

  async function signOut() {
    if (!supabase || busy || signingOut) return;
    setSigningOut(true);
    try {
      const { error } = await supabase.auth.signOut({ scope: 'local' });
      if (error) throw error;
      setView('search'); setAuthOpen(false);
    } catch (error) { setNotice({ kind: 'error', text: authMessage(errorText(error)) }); }
    finally { setSigningOut(false); }
  }

  function navigate(next: 'search' | 'bookings') { setSelectedRole('passenger'); setView(next); }
  const staff = availableRoles.some(r => r !== 'passenger');
  const loading = identity === undefined || bootLoading;
  return <div className="app-shell">
    <a className="skip-link" href="#main">Перейти к содержимому</a>
    <div className="service-strip"><div className="container"><span>МАГИСТРАЛЬ <i /> ПАССАЖИРСКИЕ ПЕРЕВОЗКИ</span><span><Clock3 size={12} /> Время московское · UTC+3</span></div></div>
    <header className="site-header"><div className="container header-inner">
      <button className="brand" onClick={() => navigate('search')} aria-label="Магистраль — главная"><span className="brand-mark"><TrainFront size={27} strokeWidth={2} /></span><span>магистраль<strong>СОЕДИНЯЕМ ВАШИ ПЛАНЫ</strong></span></button>
      <nav className="main-nav" aria-label="Основная навигация"><button className={role === 'passenger' && view === 'search' ? 'active' : ''} onClick={() => navigate('search')}>Найти поезд</button><button className={role === 'passenger' && view === 'bookings' ? 'active' : ''} onClick={() => navigate('bookings')}><Ticket size={16} />Мои брони</button></nav>
      <div className="header-account">{user ? <><div className="account-name"><UserRound size={17} /><span title={value(user, 'email')}>{value(user, 'name', 'email')}</span></div><button className="icon-button" disabled={busy || signingOut} onClick={signOut} aria-label="Выйти из аккаунта" title="Выйти"><LogOut size={18} /></button></> : <button className="button secondary login-button" disabled={identity === undefined} onClick={() => setAuthOpen(true)}><UserRound size={17} />Войти<ArrowRight size={15} /></button>}</div>
    </div></header>
    {user && staff ? <div className="role-bar"><div className="container"><label><Shield size={17} /><span>Рабочее место</span><select aria-label="Рабочее место" value={role} disabled={busy || signingOut} onChange={event => { setSelectedRole(event.target.value as Role); setNotice(null); }}>{availableRoles.map(r => <option key={r} value={r}>{roleNames[r]}</option>)}</select></label><span>Вы вошли под своей учётной записью</span></div></div> : null}
    <main id="main" className={`container main-content ${role !== 'passenger' ? 'staff-content' : ''}`}>
      {notice ? <div className="global-message"><Banner kind={notice.kind} onClose={() => setNotice(null)}>{notice.text}</Banner></div> : null}
      {bootError ? <div className="global-message"><Banner>{bootError}<button className="text-button" disabled={bootLoading} onClick={refresh}>Повторить подключение</button></Banner></div> : null}
      {role === 'passenger' ? <Passenger stations={bootstrap.stations} trips={bootstrap.trips} state={state} user={user} loading={loading} stateLoading={Boolean(user) && (stateLoading || snapshot?.key !== stateKey) && !stateError} stateError={stateError} busy={busy} run={run} login={() => setAuthOpen(true)} refresh={refresh} view={view} setView={setView} /> : user ? <Suspense fallback={<Spinner text="Открываем рабочее место…" />}><Workspace key={id(user)} role={role} state={state} user={user} busy={busy} loading={stateLoading || (snapshot?.key !== stateKey && !stateError)} error={stateError} refresh={refresh} run={run} drafts={drafts} setDrafts={setDrafts} availableRoles={availableRoles} /></Suspense> : null}
    </main>
    <footer className="site-footer"><div className="container footer-inner"><div><span className="footer-brand"><TrainFront size={20} />магистраль</span><p>Ближе к людям. Ближе к вашим планам.</p></div><div><strong>Учебная информационная система</strong><p>Бронирование без оплаты · Не является сервисом ОАО «РЖД»</p></div><span className="footer-time">Все отправления — по московскому времени</span></div></footer>
    {authOpen ? <AuthDialog onClose={() => setAuthOpen(false)} /> : null}
  </div>;
}
