import { useEffect, useState } from 'react';
import { Bot, Calendar, ChevronDown, ChevronLeft, ChevronRight, History, Loader2, Paperclip, X } from 'lucide-react';
import { api } from '../lib/api';
import { formatMonthFull } from '../lib/format';
import { TransactionCard } from './TransactionCard';

function formatDayLabel(dayISO) {
  if (!dayISO || dayISO.length < 10) return dayISO;
  try {
    const dt = new Date(`${dayISO}T00:00:00`);
    return dt.toLocaleDateString('id-ID', {
      weekday: 'long',
      day: 'numeric',
      month: 'long',
      year: 'numeric',
    });
  } catch {
    return dayISO;
  }
}

export function ChatHistoryModal({ open, categoriesMap, walletsMap, onClose }) {
  const [loading, setLoading] = useState(false);
  const [indexData, setIndexData] = useState({ months: [], total_messages: 0 });
  const [expandedMonth, setExpandedMonth] = useState('');
  const [selectedFilter, setSelectedFilter] = useState(null); // { type: 'month'|'day', value, label }
  const [messages, setMessages] = useState([]);
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open) return;
    setSelectedFilter(null);
    setMessages([]);
    setError('');
    setLoading(true);
    api
      .getChatHistory()
      .then((res) => {
        setIndexData(res || { months: [], total_messages: 0 });
        if (res?.months?.length > 0) {
          setExpandedMonth(res.months[0].month);
        }
      })
      .catch((err) => setError(err.message || 'Gagal memuat indeks riwayat.'))
      .finally(() => setLoading(false));
  }, [open]);

  if (!open) return null;

  const openFilter = async (type, value, label) => {
    setSelectedFilter({ type, value, label });
    setMessages([]);
    setError('');
    setLoadingMsgs(true);
    try {
      const params = type === 'day' ? { day: value, limit: 200 } : { month: value, limit: 200 };
      const rows = await api.listChatMessages(params);
      setMessages(rows || []);
    } catch (err) {
      setError(err.message || 'Gagal memuat pesan.');
    } finally {
      setLoadingMsgs(false);
    }
  };

  return (
    <div className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="w-full sm:max-w-[400px] h-[85dvh] sm:max-h-[760px] bg-slate-50 dark:bg-slate-900 rounded-t-3xl sm:rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-4 py-3 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            {selectedFilter ? (
              <button
                type="button"
                onClick={() => {
                  setSelectedFilter(null);
                  setMessages([]);
                }}
                className="w-7 h-7 rounded-full flex items-center justify-center hover:bg-slate-100 dark:hover:bg-slate-800 shrink-0"
                aria-label="Kembali"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
            ) : (
              <History className="w-4 h-4 text-indigo-500 shrink-0" />
            )}
            <div className="min-w-0">
              <h3 className="text-sm font-bold truncate">
                {selectedFilter ? selectedFilter.label : 'Riwayat Percakapan'}
              </h3>
              {!selectedFilter && (
                <p className="text-[11px] text-slate-400">
                  {indexData.total_messages} pesan tersimpan (per bulan & per hari)
                </p>
              )}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-slate-100 dark:hover:bg-slate-800 shrink-0"
            aria-label="Tutup"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain p-4 space-y-3 text-xs">
          {error && (
            <p className="text-[11px] text-rose-500 bg-rose-500/10 rounded-xl px-3 py-2">{error}</p>
          )}

          {!selectedFilter ? (
            loading ? (
              <div className="py-10 flex items-center justify-center gap-2 text-slate-400">
                <Loader2 className="w-4 h-4 animate-spin" />
                Memuat riwayat...
              </div>
            ) : indexData.months.length === 0 ? (
              <div className="py-12 text-center text-slate-400 space-y-1">
                <Calendar className="w-8 h-8 mx-auto opacity-40" />
                <p>Belum ada riwayat percakapan.</p>
              </div>
            ) : (
              <div className="space-y-2.5">
                {indexData.months.map((m) => {
                  const isOpen = expandedMonth === m.month;
                  return (
                    <div
                      key={m.month}
                      className="rounded-2xl bg-white dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700/80 overflow-hidden"
                    >
                      <div className="flex items-center justify-between px-3.5 py-2.5">
                        <button
                          type="button"
                          onClick={() => setExpandedMonth(isOpen ? '' : m.month)}
                          className="flex items-center gap-2 font-bold text-left flex-1 min-w-0"
                        >
                          {isOpen ? (
                            <ChevronDown className="w-4 h-4 text-indigo-500 shrink-0" />
                          ) : (
                            <ChevronRight className="w-4 h-4 text-slate-400 shrink-0" />
                          )}
                          <span className="truncate">{formatMonthFull(m.month)}</span>
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-600 dark:text-indigo-400">
                            {m.count}
                          </span>
                        </button>
                        <button
                          type="button"
                          onClick={() => openFilter('month', m.month, formatMonthFull(m.month))}
                          className="text-[11px] font-semibold text-indigo-500 hover:underline shrink-0 ml-2"
                        >
                          Lihat Semua
                        </button>
                      </div>

                      {isOpen && (
                        <div className="border-t border-slate-100 dark:border-slate-700/60 divide-y divide-slate-100 dark:divide-slate-700/60">
                          {m.days.map((d) => (
                            <button
                              key={d.day}
                              type="button"
                              onClick={() => openFilter('day', d.day, formatDayLabel(d.day))}
                              className="w-full px-4 py-2.5 flex items-center justify-between hover:bg-slate-50 dark:hover:bg-slate-700/40 text-left transition"
                            >
                              <span className="text-slate-700 dark:text-slate-200 truncate pr-2">
                                {formatDayLabel(d.day)}
                              </span>
                              <span className="text-[11px] text-slate-400 whitespace-nowrap">
                                {d.count} pesan →
                              </span>
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )
          ) : loadingMsgs ? (
            <div className="py-10 flex items-center justify-center gap-2 text-slate-400">
              <Loader2 className="w-4 h-4 animate-spin" />
              Memuat pesan...
            </div>
          ) : messages.length === 0 ? (
            <p className="text-center text-slate-400 py-8">Tidak ada pesan pada periode ini.</p>
          ) : (
            <div className="space-y-3">
              {messages.map((msg) => {
                if (msg.role === 'user') {
                  return (
                    <div key={msg.id} className="flex justify-end">
                      <div className="bg-indigo-600 text-white rounded-2xl rounded-tr-sm px-3.5 py-2 text-[12px] max-w-[85%] shadow-sm break-words">
                        {msg.source === 'receipt' ? (
                          <span className="inline-flex items-center gap-1.5">
                            <Paperclip className="w-3 h-3 shrink-0" />
                            {msg.attachment_name || msg.content}
                          </span>
                        ) : (
                          msg.content
                        )}
                      </div>
                    </div>
                  );
                }

                return (
                  <div key={msg.id} className="flex items-start gap-2">
                    <div className="w-6 h-6 rounded-lg bg-indigo-600 text-white flex items-center justify-center shrink-0">
                      <Bot className="w-3.5 h-3.5" />
                    </div>
                    <div className="space-y-1.5 max-w-[88%] min-w-0 flex-1">
                      <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700/80 rounded-2xl rounded-tl-sm px-3 py-2 text-[12px] leading-relaxed shadow-sm break-words">
                        {msg.content}
                      </div>
                      {Array.isArray(msg.transactions) && msg.transactions.length > 0 && (
                        <div className="space-y-1">
                          {msg.transactions.map((tx) => (
                            <TransactionCard
                              key={tx.id}
                              tx={tx}
                              categoriesMap={categoriesMap}
                              walletsMap={walletsMap}
                              compact
                            />
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
