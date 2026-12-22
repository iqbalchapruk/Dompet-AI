import { useEffect, useState } from 'react';
import { CheckCircle2, Loader2, RotateCcw, Wifi, X, XCircle } from 'lucide-react';
import { api, getAccessToken, getApiBaseUrl, saveConnectionSettings } from '../lib/api';

export function SettingsModal({ open, onClose, onSaved }) {
  // Koneksi perangkat ke backend DompetAI (disimpan lokal di browser/HP)
  const [serverUrl, setServerUrl] = useState('');
  const [accessToken, setAccessToken] = useState('');

  // Konfigurasi LLM runtime (disimpan di SQLite backend `settings`, fallback `.env`)
  const [llmBaseUrl, setLlmBaseUrl] = useState('');
  const [llmApiKey, setLlmApiKey] = useState('');
  const [llmModel, setLlmModel] = useState('');
  const [visionModel, setVisionModel] = useState('');
  const [llmMeta, setLlmMeta] = useState(null);
  const [loadingLlm, setLoadingLlm] = useState(false);
  const [llmLoadError, setLlmLoadError] = useState('');

  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const fetchLlmConfig = async () => {
    setLoadingLlm(true);
    setLlmLoadError('');
    try {
      const cfg = await api.getLLMSettings();
      setLlmMeta(cfg);
      setLlmBaseUrl(cfg.base_url || '');
      setLlmModel(cfg.llm_model || '');
      setVisionModel(cfg.vision_model || '');
      setLlmApiKey('');
    } catch (err) {
      setLlmMeta(null);
      setLlmLoadError(
        err.status === 401
          ? 'Isi Access Token server dulu lalu simpan untuk mengedit LLM.'
          : err.message || 'Gagal memuat pengaturan LLM dari server.',
      );
    } finally {
      setLoadingLlm(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    setServerUrl(getApiBaseUrl());
    setAccessToken(getAccessToken());
    setLlmApiKey('');
    setTestResult(null);
    setError('');
    fetchLlmConfig();
  }, [open]);

  if (!open) return null;

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    setError('');
    try {
      saveConnectionSettings({ baseUrl: serverUrl, token: accessToken });
      const res = await api.testLLMSettings({
        base_url: llmBaseUrl.trim() || undefined,
        api_key: llmApiKey.trim() || undefined,
        llm_model: llmModel.trim() || undefined,
      });
      setTestResult(res);
    } catch (err) {
      setTestResult({ ok: false, error: err.message || 'Gagal menguji koneksi LLM.' });
    } finally {
      setTesting(false);
    }
  };

  const handleResetLlm = async () => {
    setSaving(true);
    setError('');
    setTestResult(null);
    try {
      saveConnectionSettings({ baseUrl: serverUrl, token: accessToken });
      const cfg = await api.resetLLMSettings();
      setLlmMeta(cfg);
      setLlmBaseUrl(cfg.base_url || '');
      setLlmModel(cfg.llm_model || '');
      setVisionModel(cfg.vision_model || '');
      setLlmApiKey('');
      onSaved('Pengaturan LLM dikembalikan ke .env server.');
    } catch (err) {
      setError(err.message || 'Gagal mereset pengaturan LLM.');
    } finally {
      setSaving(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      saveConnectionSettings({ baseUrl: serverUrl, token: accessToken });

      // Simpan konfigurasi LLM hanya jika berhasil dimuat atau user mengisi field LLM.
      const shouldSaveLlm =
        llmMeta !== null ||
        Boolean(llmBaseUrl.trim() || llmApiKey.trim() || llmModel.trim() || visionModel.trim());
      if (llmMeta !== null || (shouldSaveLlm && accessToken.trim() !== '')) {
        const payload = {
          base_url: llmBaseUrl.trim(),
          llm_model: llmModel.trim(),
          vision_model: visionModel.trim(),
        };
        if (llmApiKey.trim()) {
          payload.api_key = llmApiKey.trim();
        }
        await api.updateLLMSettings(payload);
      }

      onSaved('Pengaturan koneksi & LLM disimpan.');
      onClose();
    } catch (err) {
      setError(err.message || 'Gagal menyimpan pengaturan.');
    } finally {
      setSaving(false);
    }
  };

  const sourceBadge =
    llmMeta?.source === 'db'
      ? { label: 'Aktif: Database', cls: 'bg-indigo-500/15 text-indigo-500' }
      : llmMeta?.source === 'env'
        ? { label: 'Aktif: .env', cls: 'bg-emerald-500/15 text-emerald-500' }
        : llmMeta
          ? { label: 'Belum diatur', cls: 'bg-amber-500/15 text-amber-500' }
          : null;

  return (
    <div className="fixed inset-0 z-40 bg-black/50 backdrop-blur-[1px] flex items-end sm:items-center justify-center p-0 sm:p-4">
      <div className="w-full sm:max-w-[400px] bg-white dark:bg-slate-900 rounded-t-3xl sm:rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl max-h-[90vh] flex flex-col">
        <div className="px-4 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between shrink-0">
          <h3 className="text-sm font-bold">Pengaturan Server & AI</h3>
          <button
            type="button"
            onClick={onClose}
            className="w-8 h-8 rounded-full flex items-center justify-center hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            aria-label="Tutup"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-4 overflow-y-auto text-xs">
          {/* Bagian 1: Koneksi Server */}
          <div className="space-y-2.5">
            <h4 className="text-[11px] font-bold uppercase tracking-wide text-slate-400">
              Koneksi Server
            </h4>
            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                API Base URL (opsional)
              </label>
              <input
                type="url"
                value={serverUrl}
                onChange={(e) => setServerUrl(e.target.value)}
                placeholder="Kosong = /api (mode PWA 1-origin)"
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              />
            </div>

            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                Access Token / Bearer (APP_ACCESS_TOKEN)
              </label>
              <input
                type="password"
                value={accessToken}
                onChange={(e) => setAccessToken(e.target.value)}
                placeholder="Disimpan lokal di perangkat ini"
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              />
            </div>
          </div>

          <hr className="border-slate-200 dark:border-slate-800" />

          {/* Bagian 2: Provider AI / LLM (disimpan di server DB) */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <h4 className="text-[11px] font-bold uppercase tracking-wide text-slate-400">
                Provider AI / LLM
              </h4>
              {sourceBadge && (
                <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${sourceBadge.cls}`}>
                  {sourceBadge.label}
                </span>
              )}
            </div>

            {loadingLlm && (
              <div className="flex items-center gap-1.5 text-slate-400 py-1">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Memuat konfigurasi LLM...
              </div>
            )}

            {llmLoadError && (
              <p className="text-amber-600 dark:text-amber-400 bg-amber-500/10 rounded-xl px-3 py-2">
                {llmLoadError}
              </p>
            )}

            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                LLM Base URL
              </label>
              <input
                type="url"
                value={llmBaseUrl}
                onChange={(e) => setLlmBaseUrl(e.target.value)}
                placeholder="https://generativelanguage.googleapis.com/v1beta/openai/"
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              />
            </div>

            <div>
              <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                LLM API Key
              </label>
              <input
                type="password"
                value={llmApiKey}
                onChange={(e) => setLlmApiKey(e.target.value)}
                placeholder={
                  llmMeta?.api_key_masked
                    ? `Tersimpan: ${llmMeta.api_key_masked} (kosongkan jika tetap)`
                    : 'Masukkan API key baru'
                }
                className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
              />
            </div>

            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                  Model Chat
                </label>
                <input
                  type="text"
                  value={llmModel}
                  onChange={(e) => setLlmModel(e.target.value)}
                  placeholder="gemini-2.5-flash"
                  className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
                />
              </div>
              <div>
                <label className="block font-semibold mb-1 text-slate-600 dark:text-slate-300">
                  Model Vision (Foto)
                </label>
                <input
                  type="text"
                  value={visionModel}
                  onChange={(e) => setVisionModel(e.target.value)}
                  placeholder="gemini-2.5-flash"
                  className="w-full rounded-xl bg-slate-100 dark:bg-slate-800 px-3 py-2 outline-none focus:ring-2 focus:ring-indigo-500/50"
                />
              </div>
            </div>

            <div className="flex items-center gap-2 pt-0.5">
              <button
                type="button"
                disabled={testing || saving}
                onClick={handleTest}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 font-semibold disabled:opacity-50 transition"
              >
                {testing ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Wifi className="w-3.5 h-3.5" />
                )}
                Tes Koneksi
              </button>
              {llmMeta?.has_db_overrides && (
                <button
                  type="button"
                  disabled={testing || saving}
                  onClick={handleResetLlm}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-slate-500 hover:text-rose-500 hover:bg-rose-500/10 font-medium disabled:opacity-50 transition"
                  title="Hapus override DB dan kembali ke .env"
                >
                  <RotateCcw className="w-3 h-3" />
                  Reset ke .env
                </button>
              )}
            </div>

            {testResult && (
              <div
                className={`rounded-xl px-3 py-2 flex items-start gap-2 ${
                  testResult.ok
                    ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                    : 'bg-rose-500/10 text-rose-500'
                }`}
              >
                {testResult.ok ? (
                  <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                ) : (
                  <XCircle className="w-4 h-4 shrink-0 mt-0.5" />
                )}
                <div className="min-w-0 break-words">
                  {testResult.ok ? (
                    <>
                      <p className="font-semibold">
                        Terhubung ({testResult.latency_ms} ms) • {testResult.model}
                      </p>
                      <p className="text-[11px] opacity-80">Balasan: {testResult.reply}</p>
                    </>
                  ) : (
                    <p className="font-semibold">Gagal: {testResult.error}</p>
                  )}
                </div>
              </div>
            )}
          </div>

          {error && (
            <p className="text-rose-500 bg-rose-500/10 rounded-xl px-3 py-2 font-medium">{error}</p>
          )}

          <div className="flex items-center gap-2 pt-1 safe-bottom">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 py-2.5 rounded-xl bg-slate-100 dark:bg-slate-800 font-semibold hover:bg-slate-200 dark:hover:bg-slate-700 transition"
            >
              Batal
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex-1 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold disabled:opacity-60 transition"
            >
              {saving ? 'Menyimpan...' : 'Simpan & Muat Ulang'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
