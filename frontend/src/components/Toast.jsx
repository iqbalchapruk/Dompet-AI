import { RotateCcw, X } from 'lucide-react';

export function Toast({ toast, onDismiss }) {
  if (!toast) return null;

  const tone =
    toast.type === 'error'
      ? 'bg-rose-600 text-white'
      : toast.type === 'success'
        ? 'bg-emerald-600 text-white'
        : 'bg-slate-900 dark:bg-slate-100 text-white dark:text-slate-900';

  return (
    <div className="fixed top-16 left-1/2 -translate-x-1/2 z-50 w-[calc(100%-2rem)] max-w-[388px] pointer-events-none">
      <div
        className={`pointer-events-auto rounded-2xl shadow-lg px-3.5 py-2.5 flex items-center justify-between gap-2 text-xs font-medium ${tone}`}
      >
        <span className="leading-snug">{toast.message}</span>
        <div className="flex items-center gap-1.5 shrink-0">
          {toast.onAction && (
            <button
              type="button"
              onClick={toast.onAction}
              className="px-2 py-1 rounded-lg bg-white/20 hover:bg-white/30 flex items-center gap-1 font-semibold transition"
            >
              <RotateCcw className="w-3 h-3" />
              {toast.actionLabel || 'Undo'}
            </button>
          )}
          <button
            type="button"
            onClick={onDismiss}
            className="p-1 rounded-lg hover:bg-white/15 transition"
            aria-label="Tutup notifikasi"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );
}
