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
      <header className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-sub">Defaults for new videos and local system status.</p>
        </div>
        <button type="button" className="btn-secondary" onClick={onRefreshHealth}>
          Refresh checks
        </button>
      </header>

      <section className="settings-section">
        <h2 className="section-heading">Defaults</h2>

        <div className="setting-row">
          <div>
            <label htmlFor="pref-age" className="setting-label">Learner age</label>
            <div className="setting-hint">Currently {prefs.defaultAge} years</div>
          </div>
          <input
            id="pref-age"
            type="range"
            min={6}
            max={25}
            value={prefs.defaultAge}
            style={{ accentColor: 'var(--accent)', width: 180, maxWidth: '100%' }}
            onChange={(e) => onUpdatePrefs({ ...prefs, defaultAge: Number(e.target.value) })}
          />
        </div>

        <div className="setting-row">
          <label htmlFor="pref-dur" className="setting-label">Target length</label>
          <select
            id="pref-dur"
            className="field-select"
            value={prefs.defaultDuration}
            onChange={(e) => onUpdatePrefs({ ...prefs, defaultDuration: Number(e.target.value) })}
          >
            <option value={1}>1 min</option>
            <option value={2}>2 min</option>
            <option value={3}>3 min</option>
          </select>
        </div>

        <div className="setting-row">
          <label htmlFor="pref-tts" className="setting-label">Narration</label>
          <label className="check-inline">
            <input
              id="pref-tts"
              type="checkbox"
              checked={prefs.enableTts}
              onChange={(e) => onUpdatePrefs({ ...prefs, enableTts: e.target.checked })}
            />
            <span>Enabled by default</span>
          </label>
        </div>

        <div className="setting-row">
          <label htmlFor="pref-voice" className="setting-label">Narrator voice</label>
          <select
            id="pref-voice"
            className="field-select"
            value={prefs.voice}
            onChange={(e) => onUpdatePrefs({ ...prefs, voice: e.target.value })}
          >
            {voices.length > 0 ? (
              voices.map((v) => (
                <option key={v.key} value={v.key}>
                  {v.role} ({v.key})
                </option>
              ))
            ) : (
              <>
                <option value="lessac">Warm teacher (lessac)</option>
                <option value="ryan">Calm narrator (ryan)</option>
                <option value="zira">Zira (SAPI5)</option>
                <option value="david">David (SAPI5)</option>
              </>
            )}
          </select>
        </div>
      </section>

      <section className="settings-section">
        <h2 className="section-heading">Local diagnostics</h2>

        {!health ? (
          <p className="setting-hint">Checking local services…</p>
        ) : (
          <div>
            {[
              {
                label: 'Ollama',
                ok: health.ollama.online,
                detail: health.ollama.online ? health.ollama.url : health.ollama.error ?? 'Not reachable',
              },
              {
                label: 'Gemma model',
                ok: health.ollama.model_available,
                detail: health.ollama.model_available
                  ? health.ollama.selected_model
                  : `Missing ${health.ollama.selected_model}`,
              },
              {
                label: 'FFmpeg',
                ok: health.ffmpeg.available,
                detail: health.ffmpeg.version,
              },
              {
                label: 'Voice engine',
                ok: health.tts.available,
                detail: health.tts.voices.length > 0
                  ? `${health.tts.engine}: ${health.tts.voices.map((v) => v.key).join(', ')}`
                  : health.tts.engine,
              },
              {
                label: 'Offline readiness',
                ok: health.offline_ready,
                detail: health.offline_ready
                  ? 'All required local tools and voices are available.'
                  : 'One or more required dependencies failed checks.',
              },
              {
                label: 'Storage',
                ok: true,
                detail: `${health.output_dir}${health.storage ? ` (${health.storage.disk_free_gb.toFixed(1)} GB free, ${health.storage.total_videos} videos)` : ''}`,
              },
            ].map((row) => (
              <div key={row.label} className="setting-row">
                <div style={{ minWidth: 0 }}>
                  <div className="setting-label">{row.label}</div>
                  <div className="setting-hint">{row.detail}</div>
                </div>
                <span className={`status-text ${row.ok ? 'ok' : 'err'}`}>
                  {row.ok ? 'Ready' : 'Unavailable'}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
