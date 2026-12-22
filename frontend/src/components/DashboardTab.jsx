import { useMemo, useState } from 'react';
import { ArrowDownLeft, ArrowUpRight, Pencil, Plus } from 'lucide-react';
import { formatMonthFull, formatRupiah, formatShortRupiah } from '../lib/format';
import { AppIcon } from '../lib/icons';
import { TransactionCard } from './TransactionCard';

export function DashboardTab({
  month,
  summary,
  transactions,
  categoriesMap,
  walletsMap,
  onAddManual,
  onEditBudget,
  onEditTx,
  onDeleteTx,
}) {
  const [kindFilter, setKindFilter] = useState('all');
  const [reviewOnly, setReviewOnly] = useState(false);

  const totalIncome = summary?.total_income ?? 0;
  const totalExpense = summary?.total_expense ?? 0;
  const totalBudget = summary?.total_budget ?? 0;
  const remaining = summary?.remaining_budget ?? 0;
  const budgetPct =
    totalBudget > 0 ? Math.min(100, Math.round((totalExpense / totalBudget) * 100)) : 0;

  const filteredTx = useMemo(() => {
    return transactions.filter((tx) => {
      if (kindFilter !== 'all' && tx.kind !== kindFilter) return false;
      if (reviewOnly && tx.needs_review !== 1) return false;
      return true;
    });
  }, [transactions, kindFilter, reviewOnly]);

  const progressColor = (percent) => {
    if (percent === null || percent === undefined) return 'bg-slate-400';
    if (percent >= 100) return 'bg-rose-500';
    if (percent >= 80) return 'bg-amber-500';
    return 'bg-emerald-500';
  };

  return (
    <section className="h-full overflow-y-auto overscroll-contain px-4 py-4 space-y-4">
      {/* Balance / Budget Hero Card */}
      <div className="rounded-2xl bg-gradient-to-br from-indigo-600 via-indigo-600 to-violet-700 p-4 text-white shadow-lg">
        <p className="text-xs text-indigo-100">Sisa Budget Bulan Ini</p>
        <h2 className="text-2xl font-bold mt-1 tracking-tight">{formatRupiah(remaining)}</h2>
        <div className="w-full bg-white/20 rounded-full h-2 mt-3 overflow-hidden">
          <div
            className={`h-2 rounded-full transition-all duration-500 ${
              totalBudget > 0 && totalExpense >= totalBudget
                ? 'bg-rose-300'
                : totalBudget > 0 && totalExpense >= totalBudget * 0.8
                  ? 'bg-amber-300'
                  : 'bg-emerald-300'
            }`}
            style={{ width: `${budgetPct}%` }}
          />
        </div>
        <div className="flex justify-between text-[11px] text-indigo-100 mt-1.5">
          <span>
            Terpakai: <strong>{formatRupiah(totalExpense)}</strong>
          </span>
          <span>Target: {formatRupiah(totalBudget)}</span>
        </div>

        <div className="grid grid-cols-2 gap-2.5 mt-4 pt-3 border-t border-white/15">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-emerald-400/20 flex items-center justify-center text-emerald-300 shrink-0">
              <ArrowDownLeft className="w-3.5 h-3.5" />
            </div>
            <div className="min-w-0">
              <p className="text-[10px] text-indigo-100">Pemasukan</p>
              <p className="text-xs font-bold truncate">{formatRupiah(totalIncome)}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-rose-400/20 flex items-center justify-center text-rose-300 shrink-0">
              <ArrowUpRight className="w-3.5 h-3.5" />
            </div>
            <div className="min-w-0">
              <p className="text-[10px] text-indigo-100">Pengeluaran</p>
              <p className="text-xs font-bold truncate">{formatRupiah(totalExpense)}</p>
            </div>
          </div>
        </div>
      </div>

      {/* Budget Per Category */}
      <div className="bg-white dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700/80 rounded-2xl p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold">Budget per Kategori</h3>
            <span className="text-[10px] text-indigo-500 font-medium">{formatMonthFull(month)}</span>
          </div>
          {onEditBudget && (
            <button
              type="button"
              onClick={() => onEditBudget(null)}
              className="inline-flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-full bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 font-semibold hover:bg-indigo-500/20 transition shrink-0"
            >
              <Pencil className="w-3 h-3" />
              Edit Budget
            </button>
          )}
        </div>

        <div className="space-y-3 text-xs">
          {(summary?.by_category || []).map((cat) => {
            const pctWidth =
              cat.budget > 0 ? Math.min(100, Math.round((cat.spent / cat.budget) * 100)) : 0;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => onEditBudget && onEditBudget(cat.id)}
                className="w-full text-left group rounded-lg hover:bg-slate-50 dark:hover:bg-slate-700/30 p-1 -m-1 transition"
              >
                <div className="flex justify-between items-center mb-1 gap-2">
                  <span className="font-medium flex items-center gap-1.5 truncate">
                    <AppIcon name={cat.icon} className="w-3.5 h-3.5 shrink-0" style={{ color: cat.color }} />
                    <span className="truncate">{cat.name}</span>
                  </span>
                  <span className="whitespace-nowrap">
                    <strong>Rp {formatShortRupiah(cat.spent)}</strong>
                    {cat.budget > 0 ? (
                      <span className="text-slate-400"> / {formatShortRupiah(cat.budget)}</span>
                    ) : (
                      <span className="text-slate-400"> • bebas</span>
                    )}
                  </span>
                </div>
                {cat.budget > 0 && (
                  <div className="w-full bg-slate-100 dark:bg-slate-700 rounded-full h-1.5 overflow-hidden">
                    <div
                      className={`h-1.5 rounded-full transition-all duration-300 ${progressColor(cat.percent)}`}
                      style={{ width: `${pctWidth}%` }}
                    />
                  </div>
                )}
              </button>
            );
          })}
          {(!summary || summary.by_category.length === 0) && (
            <p className="text-slate-400 text-center py-2">Belum ada data kategori.</p>
          )}
        </div>
      </div>

      {/* Recent Transactions */}
      <div className="bg-white dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700/80 rounded-2xl p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-sm font-bold">Riwayat Terbaru</h3>
          <button
            type="button"
            onClick={onAddManual}
            className="inline-flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-full bg-indigo-600 text-white font-semibold hover:bg-indigo-700 transition"
          >
            <Plus className="w-3 h-3" />
            Tambah Manual
          </button>
        </div>

        {/* Simple Filters */}
        <div className="flex items-center gap-1.5 overflow-x-auto no-scrollbar text-[11px]">
          {[
            { id: 'all', label: 'Semua' },
            { id: 'expense', label: 'Keluar' },
            { id: 'income', label: 'Masuk' },
            { id: 'transfer', label: 'Transfer' },
          ].map((f) => (
            <button
              key={f.id}
              type="button"
              onClick={() => setKindFilter(f.id)}
              className={`shrink-0 px-2.5 py-1 rounded-full border transition ${
                kindFilter === f.id
                  ? 'bg-indigo-600 text-white border-indigo-600'
                  : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
              }`}
            >
              {f.label}
            </button>
          ))}
          <button
            type="button"
            onClick={() => setReviewOnly((v) => !v)}
            className={`shrink-0 px-2.5 py-1 rounded-full border transition ${
              reviewOnly
                ? 'bg-amber-500 text-white border-amber-500'
                : 'bg-slate-50 dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'
            }`}
          >
            Perlu dicek
          </button>
        </div>

        <div className="divide-y divide-slate-100 dark:divide-slate-700/60">
          {filteredTx.map((tx) => (
            <TransactionCard
              key={tx.id}
              tx={tx}
              categoriesMap={categoriesMap}
              walletsMap={walletsMap}
              onEdit={onEditTx}
              onDelete={onDeleteTx}
            />
          ))}
          {filteredTx.length === 0 && (
            <p className="text-xs text-slate-400 text-center py-4">
              Belum ada transaksi pada filter ini.
            </p>
          )}
        </div>
      </div>
    </section>
  );
}
