import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { BottomNav } from './components/BottomNav';
import { BudgetModal } from './components/BudgetModal';
import { ChatHistoryModal } from './components/ChatHistoryModal';
import { ChatTab } from './components/ChatTab';
import { DashboardTab } from './components/DashboardTab';
import { Header } from './components/Header';
import { SettingsModal } from './components/SettingsModal';
import { Toast } from './components/Toast';
import { TransactionModal } from './components/TransactionModal';
import { WalletModal } from './components/WalletModal';
import { WalletsTab } from './components/WalletsTab';
import { api } from './lib/api';
import { currentMonthISO } from './lib/format';

export default function App() {
  const [activeTab, setActiveTab] = useState('chat');
  const [month, setMonth] = useState(currentMonthISO());
  const [darkMode, setDarkMode] = useState(() => {
    try {
      const saved = localStorage.getItem('dompetai_theme');
      return saved ? saved === 'dark' : true;
    } catch {
      return true;
    }
  });

  const [health, setHealth] = useState(null);
  const [wallets, setWallets] = useState([]);
  const [categories, setCategories] = useState([]);
  const [summary, setSummary] = useState(null);
  const [transactions, setTransactions] = useState([]);
  const [messages, setMessages] = useState([]);
  const [sending, setSending] = useState(false);

  const [txModalOpen, setTxModalOpen] = useState(false);
  const [editingTx, setEditingTx] = useState(null);
  const [walletModalOpen, setWalletModalOpen] = useState(false);
  const [editingWallet, setEditingWallet] = useState(null);
  const [budgetModalOpen, setBudgetModalOpen] = useState(false);
  const [focusBudgetCategoryId, setFocusBudgetCategoryId] = useState(null);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const [toast, setToast] = useState(null);
  const toastTimerRef = useRef(null);

  const showToast = useCallback((message, type = 'info', action = null) => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    setToast({
      message,
      type,
      actionLabel: action?.label,
      onAction: action?.onClick,
    });
    toastTimerRef.current = setTimeout(() => setToast(null), action ? 6000 : 3500);
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
    try {
      localStorage.setItem('dompetai_theme', darkMode ? 'dark' : 'light');
    } catch {
      // ignore
    }
  }, [darkMode]);

  const categoriesMap = useMemo(() => {
    const map = {};
    categories.forEach((c) => {
      map[c.id] = c;
    });
    return map;
  }, [categories]);

  const walletsMap = useMemo(() => {
    const map = {};
    wallets.forEach((w) => {
      map[w.id] = w;
    });
    return map;
  }, [wallets]);

  const loadHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth(h);
    } catch {
      setHealth({ offline: true });
    }
  }, []);

  const loadAll = useCallback(
    async (targetMonth = month) => {
      await loadHealth();
      try {
        const [wData, cData, sData, tData, mData] = await Promise.all([
          api.listWallets(false),
          api.listCategories('', true),
          api.getSummary(targetMonth),
          api.listTransactions({ month: targetMonth, limit: 100 }),
          api.listChatMessages({ limit: 50, active_only: true }),
        ]);
        setWallets(wData);
        setCategories(cData);
        setSummary(sData);
        setTransactions(tData);
        setMessages(mData);
      } catch (err) {
        if (err.status === 401) {
          showToast('Token akses diperlukan. Buka ikon Pengaturan.', 'error');
        } else {
          showToast(err.message || 'Gagal memuat data dari server.', 'error');
        }
      }
    },
    [month, loadHealth, showToast],
  );

  const loadMonthData = useCallback(
    async (targetMonth) => {
      try {
        const [sData, tData] = await Promise.all([
          api.getSummary(targetMonth),
          api.listTransactions({ month: targetMonth, limit: 100 }),
        ]);
        setSummary(sData);
        setTransactions(tData);
      } catch (err) {
        showToast(err.message || 'Gagal memuat data bulan ini.', 'error');
      }
    },
    [showToast],
  );

  useEffect(() => {
    loadAll(month);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleMonthChange = (nextMonth) => {
    setMonth(nextMonth);
    loadMonthData(nextMonth);
  };

  const handleSendMessage = async (text, source = 'chat') => {
    setSending(true);
    try {
      const res = await api.parseChat(text, source);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      await Promise.all([loadMonthData(month), api.listWallets(false).then(setWallets)]);
    } catch (err) {
      showToast(err.message || 'Gagal memproses pesan.', 'error');
    } finally {
      setSending(false);
    }
  };

  const handleUploadReceipt = async (file) => {
    setSending(true);
    try {
      const res = await api.parseReceipt(file);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      await Promise.all([loadMonthData(month), api.listWallets(false).then(setWallets)]);
    } catch (err) {
      showToast(err.message || 'Gagal membaca foto struk.', 'error');
    } finally {
      setSending(false);
    }
  };

  const handleSaveTx = async (payload, txId) => {
    if (txId) {
      await api.updateTransaction(txId, payload);
      showToast('Transaksi diperbarui.', 'success');
    } else {
      await api.createTransaction(payload);
      showToast('Transaksi ditambahkan.', 'success');
    }
    await loadAll(month);
  };

  const handleDeleteTx = async (tx) => {
    try {
      await api.deleteTransaction(tx.id);
      await loadAll(month);
      showToast('Transaksi dihapus.', 'info', {
        label: 'Undo',
        onClick: async () => {
          try {
            await api.restoreTransaction(tx.id);
            await loadAll(month);
            showToast('Transaksi dipulihkan.', 'success');
          } catch (err) {
            showToast(err.message || 'Gagal memulihkan transaksi.', 'error');
          }
        },
      });
    } catch (err) {
      showToast(err.message || 'Gagal menghapus transaksi.', 'error');
    }
  };

  const handleSaveWallet = async (payload, walletId) => {
    if (walletId) {
      await api.updateWallet(walletId, payload);
      showToast('Dompet diperbarui.', 'success');
    } else {
      await api.createWallet(payload);
      showToast('Dompet ditambahkan.', 'success');
    }
    const wData = await api.listWallets(false);
    setWallets(wData);
  };

  const handleDeleteWallet = async (wallet) => {
    await api.deleteWallet(wallet.id);
    showToast(`Dompet "${wallet.name}" dinonaktifkan.`, 'success');
    const wData = await api.listWallets(false);
    setWallets(wData);
  };

  const handleClearChat = async () => {
    if (!window.confirm('Bersihkan tampilan percakapan di halaman utama? Riwayat tetap tersimpan di menu Riwayat dan transaksi tidak ikut terhapus.')) {
      return;
    }
    try {
      await api.clearChatView();
      setMessages([]);
      showToast('Tampilan chat dibersihkan. Riwayat tetap aman.', 'success');
    } catch (err) {
      showToast(err.message || 'Gagal membersihkan chat.', 'error');
    }
  };

  const handleSaveBudgets = async (updates) => {
    await Promise.all(
      updates.map((item) => api.updateCategory(item.id, { monthly_budget: item.monthly_budget })),
    );
    showToast('Budget bulanan diperbarui.', 'success');
    await Promise.all([api.listCategories('', true).then(setCategories), loadMonthData(month)]);
  };

  const activeCategories = useMemo(
    () => categories.filter((c) => c.is_active === 1 || c.is_active === true),
    [categories],
  );

  return (
    <div className="fixed inset-0 bg-slate-200 dark:bg-slate-950 text-slate-900 dark:text-slate-100 flex items-center justify-center p-0 sm:p-4 overflow-hidden overscroll-none transition-colors duration-200">
      <div className="w-full sm:max-w-[420px] h-full sm:h-[844px] sm:max-h-[calc(100dvh-2rem)] bg-slate-50 dark:bg-slate-900 sm:rounded-[36px] sm:shadow-2xl sm:border sm:border-slate-300 dark:sm:border-slate-800 flex flex-col overflow-hidden relative">
        <Header
          month={month}
          onMonthChange={handleMonthChange}
          health={health}
          darkMode={darkMode}
          onToggleTheme={() => setDarkMode((d) => !d)}
          onOpenSettings={() => setSettingsOpen(true)}
        />

        <main className="flex-1 min-h-0 overflow-hidden relative">
          {activeTab === 'chat' && (
            <ChatTab
              messages={messages}
              summary={summary}
              categoriesMap={categoriesMap}
              walletsMap={walletsMap}
              sending={sending}
              onSendMessage={handleSendMessage}
              onUploadReceipt={handleUploadReceipt}
              onOpenHistory={() => setHistoryOpen(true)}
              onClearChat={handleClearChat}
              onEditTx={(tx) => {
                setEditingTx(tx);
                setTxModalOpen(true);
              }}
              onDeleteTx={handleDeleteTx}
              onNotify={showToast}
            />
          )}

          {activeTab === 'dashboard' && (
            <DashboardTab
              month={month}
              summary={summary}
              transactions={transactions}
              categoriesMap={categoriesMap}
              walletsMap={walletsMap}
              onAddManual={() => {
                setEditingTx(null);
                setTxModalOpen(true);
              }}
              onEditBudget={(categoryId) => {
                setFocusBudgetCategoryId(categoryId || null);
                setBudgetModalOpen(true);
              }}
              onEditTx={(tx) => {
                setEditingTx(tx);
                setTxModalOpen(true);
              }}
              onDeleteTx={handleDeleteTx}
            />
          )}

          {activeTab === 'wallets' && (
            <WalletsTab
              wallets={wallets}
              onAddWallet={() => {
                setEditingWallet(null);
                setWalletModalOpen(true);
              }}
              onEditWallet={(w) => {
                setEditingWallet(w);
                setWalletModalOpen(true);
              }}
            />
          )}
        </main>

        <BottomNav activeTab={activeTab} onChange={setActiveTab} />
      </div>

      <TransactionModal
        open={txModalOpen}
        initialTx={editingTx}
        categories={activeCategories}
        wallets={wallets}
        onClose={() => setTxModalOpen(false)}
        onSave={handleSaveTx}
      />

      <WalletModal
        open={walletModalOpen}
        initialWallet={editingWallet}
        onClose={() => setWalletModalOpen(false)}
        onSave={handleSaveWallet}
        onDelete={handleDeleteWallet}
      />

      <BudgetModal
        open={budgetModalOpen}
        categories={activeCategories}
        focusCategoryId={focusBudgetCategoryId}
        onClose={() => setBudgetModalOpen(false)}
        onSave={handleSaveBudgets}
      />

      <ChatHistoryModal
        open={historyOpen}
        categoriesMap={categoriesMap}
        walletsMap={walletsMap}
        onClose={() => setHistoryOpen(false)}
      />

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        onSaved={(msg) => {
          showToast(msg || 'Pengaturan koneksi disimpan.', 'success');
          loadAll(month);
        }}
      />

      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  );
}
