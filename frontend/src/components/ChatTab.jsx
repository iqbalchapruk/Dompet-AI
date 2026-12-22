import { useEffect, useRef, useState } from 'react';
import { Bot, Camera, History, Loader2, Mic, MicOff, Paperclip, Send, Trash2 } from 'lucide-react';
import { formatRupiah } from '../lib/format';
import { compressReceiptImage } from '../lib/image';
import { TransactionCard } from './TransactionCard';

const QUICK_CHIPS = [
  { label: '🍛 Makan 38rb QRIS', text: 'makan siang gudeg 38rb qris' },
  { label: '⛽ Bensin 50rb BRImo', text: 'isi bensin pertamax 50rb brimo' },
  { label: '💰 Gajian 5jt Mandiri', text: 'gajian 5jt masuk mandiri' },
  { label: '🔄 Transfer 100rb', text: 'transfer 100rb dari mandiri ke gopay' },
];

const ALLOWED_IMAGE_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp']);
const MAX_RECEIPT_BYTES = 5 * 1024 * 1024;

export function ChatTab({
  messages,
  summary,
  categoriesMap,
  walletsMap,
  sending,
  onSendMessage,
  onUploadReceipt,
  onOpenHistory,
  onClearChat,
  onEditTx,
  onDeleteTx,
  onNotify,
}) {
  const [input, setInput] = useState('');
  const [isRecording, setIsRecording] = useState(false);
  const recognitionRef = useRef(null);
  const fileInputRef = useRef(null);
  const endRef = useRef(null);

  const SpeechRecognitionAPI =
    typeof window !== 'undefined'
      ? window.SpeechRecognition || window.webkitSpeechRecognition
      : null;

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
      }
    };
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;
    setInput('');
    await onSendMessage(text, 'chat');
  };

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (!ALLOWED_IMAGE_TYPES.has(file.type)) {
      onNotify('Format gambar harus JPEG, PNG, atau WebP.', 'error');
      return;
    }
    if (file.size === 0) {
      onNotify('File gambar kosong.', 'error');
      return;
    }
    if (file.size > MAX_RECEIPT_BYTES) {
      onNotify('Ukuran foto struk maksimal 5 MB.', 'error');
      return;
    }
    const processed = await compressReceiptImage(file);
    await onUploadReceipt(processed);
  };

  const toggleVoice = () => {
    if (!SpeechRecognitionAPI) {
      onNotify(
        'Input suara (Web Speech API) tidak didukung di browser ini. Silakan ketik atau pakai Chrome di Android.',
        'info',
      );
      return;
    }
    if (isRecording && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsRecording(false);
      return;
    }

    const recognition = new SpeechRecognitionAPI();
    recognition.lang = 'id-ID';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognitionRef.current = recognition;

    recognition.onstart = () => setIsRecording(true);
    recognition.onend = () => setIsRecording(false);
    recognition.onerror = () => {
      setIsRecording(false);
      onNotify('Gagal menangkap suara. Coba ulangi atau ketik langsung.', 'error');
    };
    recognition.onresult = async (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript?.trim();
      setIsRecording(false);
      if (transcript) {
        await onSendMessage(transcript, 'voice');
      }
    };

    try {
      recognition.start();
    } catch {
      setIsRecording(false);
      onNotify('Tidak dapat mengakses mikrofon.', 'error');
    }
  };

  const totalExpense = summary?.total_expense ?? 0;
  const remaining = summary?.remaining_budget ?? 0;

  return (
    <section className="h-full min-h-0 flex flex-col">
      {/* Mini Summary Pill + History/Clear Actions */}
      <div className="px-3 py-2 bg-indigo-50/80 dark:bg-indigo-950/30 border-b border-indigo-100 dark:border-indigo-900/50 flex items-center justify-between gap-2 text-xs shrink-0">
        <div className="min-w-0 flex items-center gap-2 flex-1">
          <div className="flex items-center gap-1 min-w-0">
            <span className="text-slate-500 dark:text-slate-400 text-[11px] truncate">Keluar:</span>
            <span className="font-bold text-indigo-600 dark:text-indigo-400 whitespace-nowrap text-[11px]">
              {formatRupiah(totalExpense)}
            </span>
          </div>
          <span className="text-[11px] text-slate-500 dark:text-slate-400 whitespace-nowrap hidden min-[375px]:inline">
            • Sisa:{' '}
            <strong className={remaining < 0 ? 'text-rose-500' : 'text-emerald-600 dark:text-emerald-400'}>
              {formatRupiah(remaining)}
            </strong>
          </span>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          {onOpenHistory && (
            <button
              type="button"
              onClick={onOpenHistory}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-white/80 dark:bg-slate-800/90 border border-slate-200 dark:border-slate-700 text-[11px] font-medium text-slate-600 dark:text-slate-300 hover:border-indigo-400 transition"
              title="Riwayat percakapan (per bulan & hari)"
              aria-label="Riwayat percakapan"
            >
              <History className="w-3 h-3" />
              <span>Riwayat</span>
            </button>
          )}
          {onClearChat && messages.length > 0 && (
            <button
              type="button"
              disabled={sending}
              onClick={onClearChat}
              className="inline-flex items-center gap-1 px-2 py-1 rounded-lg bg-white/80 dark:bg-slate-800/90 border border-slate-200 dark:border-slate-700 text-[11px] font-medium text-slate-500 dark:text-slate-400 hover:text-rose-500 hover:border-rose-300 disabled:opacity-50 transition"
              title="Bersihkan tampilan chat (riwayat & transaksi tetap aman)"
              aria-label="Bersihkan chat"
            >
              <Trash2 className="w-3 h-3" />
            </button>
          )}
        </div>
      </div>

      {/* Chat Messages */}
      <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain px-4 py-4 space-y-3">
        {/* Welcome Bubble */}
        <div className="flex items-start gap-2.5">
          <div className="w-7 h-7 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
            <Bot className="w-3.5 h-3.5" />
          </div>
          <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700/80 rounded-2xl rounded-tl-sm px-3.5 py-2.5 text-[13px] leading-relaxed shadow-sm max-w-[85%]">
            Halo! Ketik pengeluaran, pemasukan, atau transfer pakai bahasa santai. Contoh:{' '}
            <em>"beli kopi 25rb qris"</em> atau <em>"transfer 200rb dari mandiri ke gopay"</em>.
            Bisa juga pakai suara atau foto struk!
          </div>
        </div>

        {messages.map((msg) => {
          if (msg.role === 'user') {
            return (
              <div key={msg.id} className="flex justify-end">
                <div className="bg-indigo-600 text-white rounded-2xl rounded-tr-sm px-3.5 py-2 text-[13px] max-w-[82%] shadow-sm break-words">
                  {msg.source === 'receipt' ? (
                    <span className="inline-flex items-center gap-1.5">
                      <Paperclip className="w-3.5 h-3.5 shrink-0" />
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
            <div key={msg.id} className="flex items-start gap-2.5">
              <div className="w-7 h-7 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
                <Bot className="w-3.5 h-3.5" />
              </div>
              <div className="space-y-2 max-w-[86%] min-w-0 flex-1">
                <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700/80 rounded-2xl rounded-tl-sm px-3.5 py-2.5 text-[13px] leading-relaxed shadow-sm break-words">
                  {msg.content}
                </div>
                {Array.isArray(msg.transactions) && msg.transactions.length > 0 && (
                  <div className="space-y-1.5">
                    {msg.transactions.map((tx) => (
                      <TransactionCard
                        key={tx.id}
                        tx={tx}
                        categoriesMap={categoriesMap}
                        walletsMap={walletsMap}
                        onEdit={onEditTx}
                        onDelete={onDeleteTx}
                        compact
                      />
                    ))}
                  </div>
                )}
              </div>
            </div>
          );
        })}

        {sending && (
          <div className="flex items-start gap-2.5">
            <div className="w-7 h-7 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            </div>
            <div className="bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700/80 rounded-2xl rounded-tl-sm px-3.5 py-2 text-xs text-slate-400 shadow-sm">
              Memproses dengan AI...
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      {/* Quick Suggestion Chips */}
      <div className="px-4 py-1.5 flex gap-1.5 overflow-x-auto no-scrollbar shrink-0">
        {QUICK_CHIPS.map((chip) => (
          <button
            key={chip.label}
            type="button"
            disabled={sending}
            onClick={() => onSendMessage(chip.text, 'chat')}
            className="shrink-0 text-[11px] px-2.5 py-1 rounded-full bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:border-indigo-400 disabled:opacity-50 transition"
          >
            {chip.label}
          </button>
        ))}
      </div>

      {/* Input Bar */}
      <div className="p-3 bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-800 shrink-0">
        <form onSubmit={handleSubmit} className="flex items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={handleFileChange}
          />
          <button
            type="button"
            disabled={sending}
            onClick={() => fileInputRef.current?.click()}
            className="w-9 h-9 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-500 dark:text-slate-300 hover:text-indigo-500 flex items-center justify-center shrink-0 disabled:opacity-50 transition"
            title="Upload Foto Struk / Bukti QRIS"
            aria-label="Upload Foto Struk"
          >
            <Camera className="w-4 h-4" />
          </button>

          <div className="flex-1 relative">
            <input
              type="text"
              value={input}
              disabled={sending}
              onChange={(e) => setInput(e.target.value)}
              placeholder={isRecording ? 'Mendengarkan...' : 'Ketik transaksi... (mis: kopi 20rb)'}
              className="w-full bg-slate-100 dark:bg-slate-800 text-sm rounded-full pl-4 pr-10 py-2.5 outline-none focus:ring-2 focus:ring-indigo-500/50 placeholder:text-slate-400 transition"
            />
            <button
              type="button"
              disabled={sending}
              onClick={toggleVoice}
              className={`absolute right-1.5 top-1/2 -translate-y-1/2 w-7 h-7 rounded-full flex items-center justify-center transition ${
                isRecording
                  ? 'text-rose-500 recording-ring'
                  : SpeechRecognitionAPI
                    ? 'text-slate-500 dark:text-slate-400 hover:text-indigo-500'
                    : 'text-slate-400/60'
              }`}
              title={SpeechRecognitionAPI ? 'Input Suara' : 'Input suara tidak didukung browser ini'}
              aria-label="Input Suara"
            >
              {SpeechRecognitionAPI ? (
                <Mic className="w-3.5 h-3.5" />
              ) : (
                <MicOff className="w-3.5 h-3.5" />
              )}
            </button>
          </div>

          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="w-9 h-9 rounded-full bg-indigo-600 hover:bg-indigo-700 text-white flex items-center justify-center shrink-0 shadow-sm disabled:opacity-50 transition"
            aria-label="Kirim"
          >
            <Send className="w-3.5 h-3.5" />
          </button>
        </form>
      </div>
    </section>
  );
}
