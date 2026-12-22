import { Pencil, Plus } from 'lucide-react';
import { formatRupiah } from '../lib/format';
import { AppIcon } from '../lib/icons';

const TYPE_LABEL = {
  bank: 'Rekening Bank',
  ewallet: 'E-Wallet',
  cash: 'Tunai / Dompet Fisik',
  card: 'Kartu',
};

export function WalletsTab({ wallets, onAddWallet, onEditWallet }) {
  const totalBalance = wallets.reduce((acc, w) => acc + Number(w.current_balance || 0), 0);

  return (
    <section className="h-full overflow-y-auto px-4 py-4 space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-base font-bold">Dompet & Akun</h2>
        <button
          type="button"
          onClick={onAddWallet}
          className="inline-flex items-center gap-1 text-xs px-3 py-1.5 rounded-full bg-indigo-600 text-white font-medium hover:bg-indigo-700 transition"
        >
          <Plus className="w-3.5 h-3.5" />
          Tambah
        </button>
      </div>

      {/* Total Net Balance */}
      <div className="rounded-2xl bg-gradient-to-br from-slate-800 to-slate-900 dark:from-indigo-950 dark:to-slate-800 border border-slate-700/60 p-4 text-white shadow-sm">
        <p className="text-xs text-slate-300">Total Saldo Semua Dompet</p>
        <p className="text-2xl font-bold mt-1 tracking-tight">{formatRupiah(totalBalance)}</p>
        <p className="text-[11px] text-slate-400 mt-1">
          Dihitung real-time dari saldo awal & transaksi aktif ({wallets.length} dompet)
        </p>
      </div>

      <div className="grid grid-cols-1 gap-3">
        {wallets.map((w) => (
          <button
            key={w.id}
            type="button"
            onClick={() => onEditWallet(w)}
            className="text-left bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:border-indigo-400 rounded-2xl p-4 flex items-center justify-between gap-3 transition"
          >
            <div className="flex items-center gap-3 min-w-0">
              <div
                className="w-10 h-10 rounded-xl flex items-center justify-center shrink-0"
                style={{ backgroundColor: `${w.color || '#6366f1'}22`, color: w.color || '#6366f1' }}
              >
                <AppIcon name={w.icon} className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <p className="text-sm font-bold truncate">{w.name}</p>
                <p className="text-[11px] text-slate-400 truncate">
                  {TYPE_LABEL[w.type] || w.type} • Awal {formatRupiah(w.initial_balance)}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <p
                className={`text-sm font-bold ${
                  w.current_balance < 0 ? 'text-rose-500' : 'text-slate-900 dark:text-slate-100'
                }`}
              >
                {formatRupiah(w.current_balance)}
              </p>
              <Pencil className="w-3.5 h-3.5 text-slate-400" />
            </div>
          </button>
        ))}

        {wallets.length === 0 && (
          <p className="text-xs text-slate-400 text-center py-6">
            Belum ada dompet aktif. Ketuk <strong>+ Tambah</strong> untuk membuat dompet baru.
          </p>
        )}
      </div>
    </section>
  );
}
