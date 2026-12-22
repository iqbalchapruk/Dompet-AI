import { AlertTriangle, Pencil, Trash2 } from 'lucide-react';
import { formatRupiah, formatTxDate } from '../lib/format';
import { AppIcon } from '../lib/icons';

export function TransactionCard({ tx, categoriesMap, walletsMap, onEdit, onDelete, compact = false }) {
  const isTransfer = tx.kind === 'transfer';
  const isIncome = tx.kind === 'income';
  const category = tx.category_id ? categoriesMap[tx.category_id] : null;
  const wallet = tx.wallet_id ? walletsMap[tx.wallet_id] : null;
  const targetWallet = tx.target_wallet_id ? walletsMap[tx.target_wallet_id] : null;

  const title = isTransfer ? 'Transfer' : category?.name || 'Lainnya';
  const walletLabel = isTransfer
    ? `${wallet?.name || '?'} → ${targetWallet?.name || '?'}`
    : wallet?.name || 'Belum dipilih';

  const iconName = isTransfer ? 'transfer' : category?.icon || 'circle';
  const accentColor = isTransfer ? '#6366f1' : category?.color || '#6366f1';

  const amountColor = isTransfer
    ? 'text-indigo-500'
    : isIncome
      ? 'text-emerald-500'
      : 'text-rose-500';
  const amountPrefix = isTransfer ? '' : isIncome ? '+' : '-';

  const subtitleParts = [formatTxDate(tx.tx_date)];
  if (tx.tx_time) subtitleParts.push(tx.tx_time);
  const desc = tx.merchant || tx.note;
  if (desc) subtitleParts.push(desc);

  return (
    <div
      className={
        compact
          ? 'bg-white dark:bg-slate-800/90 border border-slate-200 dark:border-slate-700 rounded-xl p-2.5 shadow-sm'
          : 'py-2.5'
      }
    >
      <div className="flex items-start justify-between gap-2.5">
        <div className="flex items-start gap-2.5 min-w-0">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 mt-0.5"
            style={{ backgroundColor: `${accentColor}22`, color: accentColor }}
          >
            <AppIcon name={iconName} className="w-3.5 h-3.5" />
          </div>
          <div className="min-w-0">
            <p className="text-xs font-semibold truncate">
              {title}{' '}
              <span className="text-slate-500 dark:text-slate-400 font-normal">
                • {walletLabel}
              </span>
            </p>
            <p className="text-[11px] text-slate-400 truncate">{subtitleParts.join(' • ')}</p>
            <div className="flex items-center gap-1.5 mt-1 flex-wrap">
              {tx.needs_review === 1 && (
                <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-400">
                  <AlertTriangle className="w-2.5 h-2.5" />
                  Perlu dicek
                </span>
              )}
              {(onEdit || onDelete) && (
                <div className="flex items-center gap-1">
                  {onEdit && (
                    <button
                      type="button"
                      onClick={() => onEdit(tx)}
                      className="inline-flex items-center gap-0.5 text-[10px] text-slate-500 dark:text-slate-400 hover:text-indigo-500 px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-700/70 transition"
                    >
                      <Pencil className="w-2.5 h-2.5" />
                      Edit
                    </button>
                  )}
                  {onDelete && (
                    <button
                      type="button"
                      onClick={() => onDelete(tx)}
                      className="inline-flex items-center gap-0.5 text-[10px] text-slate-500 dark:text-slate-400 hover:text-rose-500 px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-700/70 transition"
                    >
                      <Trash2 className="w-2.5 h-2.5" />
                      Hapus
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>
        </div>
        <span className={`text-xs font-bold whitespace-nowrap ${amountColor}`}>
          {amountPrefix}
          {formatRupiah(tx.amount)}
        </span>
      </div>
    </div>
  );
}
