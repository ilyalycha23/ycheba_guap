import { useState, type FormEvent } from 'react';
import { ArrowRight, Eye, EyeOff, LoaderCircle, Mail } from 'lucide-react';
import { authConfigured, authMessage, supabase } from '../lib/auth';
import { Banner, Modal } from './ui';

export default function AuthDialog({ onClose }: { onClose: () => void }) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [sent, setSent] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!supabase || busy) return;
    const form = new FormData(event.currentTarget);
    const email = String(form.get('email')).trim();
    const password = String(form.get('password'));
    setBusy(true); setError('');
    try {
      if (mode === 'register') {
        const { data, error: authError } = await supabase.auth.signUp({ email, password, options: { data: { full_name: String(form.get('name')).trim() }, emailRedirectTo: window.location.origin } });
        if (authError) throw authError;
        if (data.session) onClose(); else setSent(true);
      } else {
        const { error: authError } = await supabase.auth.signInWithPassword({ email, password });
        if (authError) throw authError;
        onClose();
      }
    } catch (e) { setError(authMessage(e instanceof Error ? e.message : 'Не удалось войти. Повторите попытку.')); }
    finally { setBusy(false); }
  }
  return <Modal title={sent ? 'Проверьте почту' : 'Ваша следующая поездка'} onClose={() => { if (!busy) onClose(); }}>
    {sent ? <div className="auth-sent"><span className="empty-icon"><Mail size={30} /></span><p>Если для этого адреса доступна регистрация, на него придёт письмо с подтверждением. Перейдите по ссылке, затем вернитесь и войдите.</p><button className="button primary" onClick={() => { setSent(false); setMode('login'); }}>Перейти ко входу <ArrowRight size={17} /></button></div> : <>
      <p className="muted auth-description">Войдите, чтобы бронировать места и управлять поездками.</p>
      <div className="segmented"><button type="button" disabled={busy} className={mode === 'login' ? 'selected' : ''} onClick={() => { setMode('login'); setError(''); }}>Вход</button><button type="button" disabled={busy} className={mode === 'register' ? 'selected' : ''} onClick={() => { setMode('register'); setError(''); }}>Регистрация</button></div>
      {!authConfigured ? <Banner kind="info">Вход пока не настроен. Обратитесь к администратору сервиса.</Banner> : null}
      {error ? <Banner>{error}</Banner> : null}
      <form className="stack-form" onSubmit={submit}>
        {mode === 'register' ? <label>Как к вам обращаться<input name="name" autoComplete="name" placeholder="Имя и фамилия" required maxLength={120} /></label> : null}
        <label>Электронная почта<input type="email" name="email" autoComplete="email" placeholder="you@example.ru" required maxLength={254} /></label>
        <label>Пароль<div className="password-field"><input name="password" type={showPassword ? 'text' : 'password'} autoComplete={mode === 'register' ? 'new-password' : 'current-password'} required minLength={mode === 'register' ? 8 : 1} maxLength={128} placeholder={mode === 'register' ? 'Не менее 8 символов' : 'Ваш пароль'} /><button className="icon-button" type="button" aria-label={showPassword ? 'Скрыть пароль' : 'Показать пароль'} onClick={() => setShowPassword(x => !x)}>{showPassword ? <EyeOff size={18} /> : <Eye size={18} />}</button></div></label>
        <button className="button primary full" disabled={busy || !authConfigured}>{busy ? <LoaderCircle className="spin" size={18} /> : null}{mode === 'login' ? 'Войти в аккаунт' : 'Создать аккаунт'}<ArrowRight size={17} /></button>
      </form>
      <p className="auth-footnote">После регистрации может потребоваться подтверждение email. Права сотрудника назначает администратор.</p>
    </>}
  </Modal>;
}
