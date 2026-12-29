import { Check, RefreshCw, X } from 'lucide-react';
import type { HealthResponse, UserPreferences } from '../types';

interface SettingsViewProps {
  prefs: UserPreferences;
  onUpdatePrefs: (next: UserPreferences) => void;
  health: HealthResponse | null;
  onRefreshHealth: () => void;
}

export function SettingsView({ prefs, onUpdatePrefs, health, onRefreshHealth }: SettingsViewProps) {
  const voices = health?.tts.voices ?? [];

  return (
    <div>
      <header className="view-header">
        <div>
          <h1 className="view-title">Settings</h1>
          <p className="view-sub">Defaults for new films and live checks of offline local dependencies.</p>
        </div>
        <button type="button" className="btn-secondary btn-icon-left" onClick={onRefreshHealth}>
          <RefreshCw size={14} />
          <span>Run checks</span>
        </button>
      </header>

      <div className="settings-grid">
        <section>
          <h2 className="kicker">Defaults</h2>

          <div className="setting-row">
            <label htmlFor="pref-age" style={{ fontSize: 'var(--t-sm)', fontWeight: 500 }}>
              Learner age ({prefs.defaultAge})
            </label>
            <input
              id="pref-age"
              type="range"
              min={6}
              max={25}
              value={prefs.defaultAge}
              style={{ accentColor: 'var(--accent)', width: '100%' }}
              onChange={(e) => onUpdatePrefs({ ...prefs, defaultAge: Number(e.target.value) })}
            />
          </div>

          <div className="setting-row">
            <label htmlFor="pref-dur" style={{ fontSize: 'var(--t-sm)', fontWeight: 500 }}>
              Target duration
            </label>
            <select
              id="pref-dur"
              className="field-select"
              value={prefs.defaultDuration}
              onChange={(e) => onUpdatePrefs({ ...prefs, defaultDuration: Number(e.target.value) })}
            >
              <option value={1}>1 minute</option>
              <option value={2}>2 minutes</option>
              <option value={3}>3 minutes</option>
            </select>
          </div>

          <div className="setting-row">
            <label style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 'var(--t-sm)', cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={prefs.enableTts}
                style={{ accentColor: 'var(--accent)' }}
                onChange={(e) => onUpdatePrefs({ ...prefs, enableTts: e.target.checked })}
              />
              Generate local voiceover by default
            </label>
          </div>

          <div className="setting-row" style={{ borderBottom: 'none' }}>
            <label htmlFor="pref-voice" style={{ fontSize: 'var(--t-sm)', fontWeight: 500 }}>
              Default voice
            </label>
            <select
              id="pref-voice"
              className="field-select"
              value={prefs.voice}
              onChange={(e) => onUpdatePrefs({ ...prefs, voice: e.target.value })}
            >
              {voices.length > 0 ? (
                voices.map((v) => (
                  <option key={v.key} value={v.key}>
                    {v.role} — {v.name} ({v.engine})
                  </option>
                ))
              ) : (
                <>
                  <option value="lessac">Lessac (Piper Neural)</option>
                  <option value="ryan">Ryan (Piper Neural)</option>
                  <option value="zira">Zira (SAPI5 fallback)</option>
                  <option value="david">David (SAPI5 fallback)</option>
                </>
              )}
            </select>
          </div>
        </section>

        <section>
          <h2 className="kicker">Local diagnostics</h2>
          {!health ? (
            <p style={{ fontSize: 'var(--t-sm)', color: 'var(--ink-muted)' }}>
              Checking backend at <code>127.0.0.1:8000</code>…
            </p>
          ) : (
            <div>
              {[
                {
                  label: 'Ollama service',
                  ok: health.ollama.online,
                  detail: health.ollama.online ? health.ollama.url : health.ollama.error ?? 'Unreachable',
                },
                {
                  label: `Model (${health.ollama.selected_model})`,
                  ok: health.ollama.model_available,
                  detail: health.ollama.models.join(', ') || 'Not installed',
                },
                {
                  label: 'FFmpeg & FFprobe',
                  ok: health.ffmpeg.available,
                  detail: health.ffmpeg.version,
                },
                {
                  label: 'Local TTS engine',
                  ok: health.tts.available,
                  detail: `${health.tts.engine}: ${health.tts.voices.map((v) => `${v.key} (${v.engine})`).join(', ') || 'none'}`,
                },
                {
                  label: 'Visual engine',
                  ok: true,
                  detail: health.visual_engine?.label ?? 'Local procedural 2D/2.5D motion engine',
                },
                {
                  label: 'Local storage',
                  ok: true,
                  detail: `${health.output_dir}${health.storage ? ` · ${health.storage.disk_free_gb.toFixed(1)} GB free · ${health.storage.total_videos} films` : ''}`,
                },
                {
                  label: 'Offline readiness',
                  ok: health.offline_ready,
                  detail: health.offline_ready
                    ? 'All required local tools and voice assets detected.'
                    : 'One or more required local dependencies failed checks.',
                },
              ].map((row) => (
                <div key={row.label} className="diag-row">
                  <div style={{ minWidth: 0 }}>
                    <div className="diag-label">{row.label}</div>
                    <div className="diag-detail">{row.detail}</div>
                  </div>
                  {row.ok ? (
                    <Check size={16} color="var(--ok)" style={{ flexShrink: 0, marginTop: 2 }} />
                  ) : (
                    <X size={16} color="var(--err)" style={{ flexShrink: 0, marginTop: 2 }} />
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
