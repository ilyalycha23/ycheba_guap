import { useEffect, useId, useRef, type ReactNode } from 'react';
import { AlertCircle, Check, Inbox, LoaderCircle, X } from 'lucide-react';

const statuses: Record<string, [string, string]> = {
  confirmed: ['Подтверждена', 'green'], cancelled: ['Отменена', 'gray'], canceled: ['Отменена', 'gray'],
  trip_cancelled: ['Рейс отменён', 'red'], refunded: ['Возвращена', 'gray'], boarded: ['Посадка отмечена', 'blue'],
  published: ['Продажи открыты', 'green'], draft: ['Черновик', 'amber'], available: ['Свободно', 'green'],
  occupied: ['Занято', 'gray'], sold: ['Занято', 'gray'], open: ['Открыта', 'green'], active: ['Открыта', 'green'],
  closed: ['Закрыта', 'gray'], ready: ['Готова', 'green'], completed: ['Завершено', 'green'],
  discarded: ['Отброшен', 'gray'], pending: ['В работе', 'amber'], in_progress: ['В работе', 'amber'],
};
export function Status({ status }: { status: unknown }) {
  const [label, tone] = statuses[String(status)] || ['Статус не указан', 'gray'];
  return <span className={`status status-${tone}`}><span />{label}</span>;
}
export function Spinner({ text = 'Загружаем данные…' }: { text?: string }) {
  return <div className="loading-state" role="status"><LoaderCircle className="spin" size={23} /><span>{text}</span></div>;
}
export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return <div className="empty-state"><span className="empty-icon"><Inbox size={29} strokeWidth={1.5} /></span><h3>{title}</h3>{children ? <p>{children}</p> : null}{action}</div>;
}
export function Banner({ kind = 'error', children, onClose }: { kind?: 'error' | 'success' | 'info'; children: ReactNode; onClose?: () => void }) {
  return <div className={`banner banner-${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
    {kind === 'success' ? <Check size={19} /> : <AlertCircle size={19} />}<div>{children}</div>
    {onClose ? <button className="icon-button" type="button" aria-label="Закрыть сообщение" onClick={onClose}><X size={17} /></button> : null}
  </div>;
}
export function Modal({ title, children, onClose, wide = false }: { title: string; children: ReactNode; onClose: () => void; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    const previous = document.activeElement as HTMLElement | null;
    dialog?.showModal();
    return () => { dialog?.close(); previous?.focus(); };
  }, []);
  return <dialog ref={ref} className={`modal ${wide ? 'modal-wide' : ''}`} aria-labelledby={titleId} onCancel={e => { e.preventDefault(); onClose(); }}>
    <div className="modal-heading"><h2 id={titleId}>{title}</h2><button className="icon-button" aria-label="Закрыть окно" onClick={onClose}><X size={21} /></button></div>
    {children}
  </dialog>;
}
export function Confirm({ title, children, onClose, onConfirm, busy, label = 'Подтвердить' }: { title: string; children: ReactNode; onClose: () => void; onConfirm: () => void; busy: boolean; label?: string }) {
  return <Modal title={title} onClose={() => { if (!busy) onClose(); }}><div className="confirm-copy">{children}</div><div className="form-actions"><button className="button secondary" disabled={busy} onClick={onClose}>Назад</button><button className="button primary" disabled={busy} onClick={onConfirm}>{busy ? <LoaderCircle className="spin" size={18} /> : null}{label}</button></div></Modal>;
}
