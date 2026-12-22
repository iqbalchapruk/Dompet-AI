import { ChevronLeft, ChevronRight, Moon, Settings, Sun, Wallet } from 'lucide-react';
import { formatMonthShort, shiftMonth } from '../lib/format';

export function Header({
  month,
  onMonthChange,
  health,
  darkMode,
  onToggleTheme,
  onOpenSettings,
}) {
  const isOnline = health?.status === 'ok';
  const llmReady = Boolean(health?.llm?.configured);

  let statusText = 'Menghubungkan...';
  let dotClass = 'bg-slate-400';
  let textClass = 'text-slate-400';

  if (health === null) {
    statusText = 'Menghubungkan...';
  } else if (health.offline) {
    statusText = 'Backend offline';
    dotClass = 'bg-rose-500';
    textClass = 'text-rose-500';
  } else if (isOnline && llmReady) {
    statusText = 'AI Siap Mencatat';
    dotClass = 'bg-emerald-500';
    textClass = 'text-emerald-500';
  } else if (isOnline) {
    statusText = 'API OK • LLM belum siap';
    dotClass = 'bg-amber-500';
    textClass = 'text-amber-500';
  }

  return (
    <header className="px-4 py-3 bg-white/90 dark:bg-slate-900/90 backdrop-blur border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 shrink-0 z-10">
      <div className="flex items-center gap-2.5 min-w-0">
        <div className="w-9 h-9 rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-600 flex items-center justify-center text-white shadow-sm shrink-0">
          <Wallet className="w-4 h-4" />
        </div>
        <div className="min-w-0">
          <h1 className="font-bold text-sm leading-tight truncate">DompetAI</h1>
          <p className={`text-[11px] flex items-center gap-1 font-medium truncate ${textClass}`}>
            <span className={`w-1.5 h-1.5 rounded-full inline-block shrink-0 ${dotClass}`} />
            {statusText}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-1.5 shrink-0">
        <div className="flex items-center rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 px-1 py-0.5">
          <button
            type="button"
            onClick={() => onMonthChange(shiftMonth(month, -1))}
            className="w-6 h-6 rounded-full flex items-center justify-center hover:bg-slate-200 dark:hover:bg-slate-700 transition"
            aria-label="Bulan sebelumnya"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
          <span className="text-[11px] font-medium px-1 whitespace-nowrap">
            {formatMonthShort(month)}
          </span>
          <button
            type="button"
            onClick={() => onMonthChange(shiftMonth(month, 1))}
            className="w-6 h-6 rounded-full flex items-center justify-center hover:bg-slate-200 dark:hover:bg-slate-700 transition"
            aria-label="Bulan berikutnya"
          >
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <button
          type="button"
          onClick={onOpenSettings}
          className="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 flex items-center justify-center hover:bg-slate-200 dark:hover:bg-slate-700 transition"
          title="Pengaturan Server & Token"
          aria-label="Pengaturan"
        >
          <Settings className="w-3.5 h-3.5" />
        </button>

        <button
          type="button"
          onClick={onToggleTheme}
          className="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 flex items-center justify-center hover:bg-slate-200 dark:hover:bg-slate-700 transition"
          title="Ganti Tema"
          aria-label="Ganti Tema"
        >
          {darkMode ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
        </button>
      </div>
    </header>
  );
}
