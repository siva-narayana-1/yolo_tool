import { useEffect, useState } from 'react';
import { CheckCircle2, AlertCircle, Info, AlertTriangle, X } from 'lucide-react';
import './Toaster.css';

// Module-level store so any code (not just components) can raise a toast or confirm.
let toasts = [];
let confirmState = null;
const listeners = new Set();
let nextId = 1;

const emit = () => listeners.forEach(l => l());

export function notify(message, type = 'info', duration = 3500) {
  const id = nextId++;
  toasts = [...toasts, { id, message, type }];
  emit();
  if (duration > 0) setTimeout(() => dismiss(id), duration);
  return id;
}

notify.success = (m, d) => notify(m, 'success', d);
notify.error = (m, d = 5000) => notify(m, 'error', d);
notify.warning = (m, d) => notify(m, 'warning', d);
notify.info = (m, d) => notify(m, 'info', d);

function dismiss(id) {
  toasts = toasts.filter(t => t.id !== id);
  emit();
}

export function confirmDialog(message, { title = 'Are you sure?', confirmText = 'Confirm', danger = false } = {}) {
  return new Promise(resolve => {
    confirmState = { message, title, confirmText, danger, resolve };
    emit();
  });
}

function closeConfirm(result) {
  if (!confirmState) return;
  confirmState.resolve(result);
  confirmState = null;
  emit();
}

const ICONS = { success: CheckCircle2, error: AlertCircle, warning: AlertTriangle, info: Info };

export default function Toaster() {
  const [, setTick] = useState(0);

  useEffect(() => {
    const listener = () => setTick(t => t + 1);
    listeners.add(listener);
    return () => listeners.delete(listener);
  }, []);

  useEffect(() => {
    if (!confirmState) return;
    const onKey = (e) => {
      if (e.key === 'Escape') closeConfirm(false);
      if (e.key === 'Enter') closeConfirm(true);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  return (
    <>
      <div className="toast-stack" role="status" aria-live="polite">
        {toasts.map(t => {
          const Icon = ICONS[t.type] || Info;
          return (
            <div key={t.id} className={`toast toast-${t.type}`}>
              <Icon size={18} className="toast-icon" />
              <span className="toast-msg">{t.message}</span>
              <button type="button" className="toast-close" onClick={() => dismiss(t.id)} aria-label="Dismiss">
                <X size={14} />
              </button>
            </div>
          );
        })}
      </div>

      {confirmState && (
        <div className="confirm-backdrop" onMouseDown={() => closeConfirm(false)}>
          <div className="confirm-box" role="alertdialog" aria-modal="true" onMouseDown={e => e.stopPropagation()}>
            <div className={`confirm-icon ${confirmState.danger ? 'danger' : ''}`}>
              <AlertTriangle size={20} />
            </div>
            <h3>{confirmState.title}</h3>
            <p>{confirmState.message}</p>
            <div className="confirm-actions">
              <button type="button" className="confirm-btn" onClick={() => closeConfirm(false)}>Cancel</button>
              <button
                type="button"
                className={`confirm-btn primary ${confirmState.danger ? 'danger' : ''}`}
                onClick={() => closeConfirm(true)}
                autoFocus
              >
                {confirmState.confirmText}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
