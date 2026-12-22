import { useEffect, useMemo, useState } from 'react';
import { Loader2, Save, X } from 'lucide-react';
import { formatRupiah } from '../lib/format';
import { AppIcon } from '../lib/icons';

export function BudgetModal({ open, categories, focusCategoryId, onClose, onSave }) {
  const expenseCategories = useMemo(
    () =>
      (categories || []).filter(
        (c) => c.kind === 'expense' && (c.is_active === 1 || c.is_active === true),
      ),
    [categories],
  );

  const [drafts, setDrafts] = useState({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setError('');
    const next = {};
    expenseCategories.forEach((c) => {
      next[c.id] = String(c.monthly_budget ?? 0);
    });
    setDrafts(next);
  }, [open, expenseCategories]);

  if (!open) return null;

  const totalBudget = expenseCategories.reduce((sum, c) => {
    const val = parseInt(drafts[c.id] ?? '0', 10);
    return sum + (Number.isFinite(val) && val > 0 ? val : 0);
  }, 0);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const updates = [];
    for (const cat of expenseCategories) {
      const raw = (drafts[cat.id] ?? '0').trim();
      const val = raw === '' ? 0 : parseInt(raw, 10);
      if (Number.isNaN(val) || val < 0) {
        setError(`Budget "${cat.name}" harus angka bulat ≥ 0.`);
        return;
      }
      if (val !== (cat.monthly_budget ?? 0)) {
        updates.push({ id: cat.id, monthly_budget: val });
      }
    }

    if (updates.length === 0) {
      onClose();
      return;
    }

    setSaving(true);
    try {
      await onSave(updates);
      onClose();
    } catch (err) {
      setError(err.message || 'Gagal menyimpan budget.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="w-full sm:max-w-[400px] max-h-[88dvh] bg-white dark:bg-slate-900 rounded-t-3xl sm:rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl flex flex-col overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <div>
            <h3 className="text-sm font-bold">Edit Budget Bulanan</h3>
            <p className="text-[11px] text-slate-400">
              Total target: <strong className="text-indigo-500">{formatRupiah(totalBudget)}</strong>
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            aria-label="Tutup"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col min-h-0 flex-1">
          <div className="p-4 space-y-2.5 overflow-y-auto overscroll-contain flex-1 min-h-0 text-xs">
            <p className="text-[11px] text-slate-400">
              Isi <strong>0</strong> jika kategori bebas (tanpa batas budget).
            </p>

            {expenseCategories.map((cat) => (
              <div
                key={cat.id}
                className={`flex items-center gap-2.5 rounded-xl px-2.5 py-2 border transition ${
                  focusCategoryId === cat.id
                    ? 'border-indigo-500 bg-indigo-50/50 dark:bg-indigo-950/30'
                    : 'border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/40'
                }`}
              >
                <div
                  className="w-7 h-7 rounded-lg flex items-center justify-center shrink-0 bg-white dark:bg-slate-900 border border-slate-200/70 dark:border-slate-700/70"
                >
                  <AppIcon name={cat.icon} className="w-3.5 h-3.5" style={{ color: cat.color }} />
                </div>
                <span className="font-semibold flex-1 min-w-0 truncate">{cat.name}</span>
                <div className="flex items-center gap-1 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg px-2 py-1 w-[132px] shrink-0">
                  <span className="text-[10px] text-slate-400">Rp</span>
                  <input
                    type="number"
                    inputMode="numeric"
                    min="0"
                    step="1000"
                    autoFocus={focusCategoryId === cat.id}
                    value={drafts[cat.id] ?? ''}
                    onChange={(e) =>
                      setDrafts((prev) => ({
                        ...prev,
                        [cat.id]: e.target.value,
                      }))
                    }
                    className="w-full bg-transparent text-right font-semibold outline-none tabular-nums"
                  />
                </div>
              </div>
            ))}

            {expenseCategories.length === 0 && (
              <p className="text-center text-slate-400 py-4">Belum ada kategori pengeluaran.</p>
            )}

            {error && (
              <p className="text-[11px] text-rose-500 bg-rose-500/10 rounded-xl px-3 py-2">{error}</p>
            )}
          </div>

          <div className="p-4 pt-2 border-t border-slate-200 dark:border-slate-800 flex gap-2 shrink-0 safe-bottom">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 font-semibold text-xs hover:bg-slate-200 dark:hover:bg-slate-700 transition"
            >
              Batal
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex-1 py-2.5 rounded-xl bg-indigo-600 text-white font-semibold text-xs hover:bg-indigo-700 disabled:opacity-50 inline-flex items-center justify-center gap-1.5 transition"
            >
              {saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
              {saving ? 'Menyimpan...' : 'Simpan Budget'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
