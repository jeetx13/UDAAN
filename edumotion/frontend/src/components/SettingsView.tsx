import { CheckCircle2, Cpu, RefreshCw, XCircle } from 'lucide-react';
import type { HealthResponse, UserPreferences } from '../types';

interface SettingsViewProps {
  prefs: UserPreferences;
  onUpdatePrefs: (next: UserPreferences) => void;
  health: HealthResponse | null;
  onRefreshHealth: () => void;
}

export function SettingsView({ prefs, onUpdatePrefs, health, onRefreshHealth }: SettingsViewProps) {
  return (
    <div className="view-fade">
      <div className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">Default generation preferences and live local environment health.</p>
        </div>
        <button type="button" className="btn-secondary" onClick={onRefreshHealth}>
          <RefreshCw size={15} /> Refresh Diagnostics
        </button>
      </div>

      <div className="result-grid" style={{ gridTemplateColumns: '1fr 1fr' }}>
        <div className="panel">
          <div className="section-label">Default Studio Preferences</div>

          <div style={{ display: 'grid', gap: 18 }}>
            <div>
              <label htmlFor="pref-age" style={{ display: 'block', fontSize: '0.84rem', color: 'var(--text-secondary)', marginBottom: 6 }}>
                Default Learner Age ({prefs.defaultAge} yrs)
              </label>
              <input
                id="pref-age"
                type="range"
                min={5}
                max={25}
                className="control-range"
                style={{ width: '100%' }}
                value={prefs.defaultAge}
                onChange={(e) => onUpdatePrefs({ ...prefs, defaultAge: Number(e.target.value) })}
              />
            </div>

            <div>
              <label htmlFor="pref-dur" style={{ display: 'block', fontSize: '0.84rem', color: 'var(--text-secondary)', marginBottom: 6 }}>
                Default Target Duration
              </label>
              <select
                id="pref-dur"
                className="control-select"
                style={{ width: '100%' }}
                value={prefs.defaultDuration}
                onChange={(e) => onUpdatePrefs({ ...prefs, defaultDuration: Number(e.target.value) })}
              >
                <option value={1}>~1 minute (Recommended for live demos)</option>
                <option value={2}>~2 minutes (Balanced lesson)</option>
                <option value={3}>~3 minutes (Detailed lesson)</option>
              </select>
            </div>

            <div>
              <label style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: 'pointer', fontSize: '0.9rem' }}>
                <input
                  type="checkbox"
                  checked={prefs.enableTts}
                  onChange={(e) => onUpdatePrefs({ ...prefs, enableTts: e.target.checked })}
                />
                Enable local voiceover narration (Windows SAPI5)
              </label>
            </div>

            <div>
              <label htmlFor="pref-voice" style={{ display: 'block', fontSize: '0.84rem', color: 'var(--text-secondary)', marginBottom: 6 }}>
                Default Narrator Voice
              </label>
              <select
                id="pref-voice"
                className="control-select"
                style={{ width: '100%' }}
                value={prefs.voice}
                onChange={(e) => onUpdatePrefs({ ...prefs, voice: e.target.value as 'zira' | 'david' })}
              >
                <option value="zira">Microsoft Zira (US English)</option>
                <option value="david">Microsoft David (US English)</option>
              </select>
            </div>
          </div>
        </div>

        <div className="panel">
          <div className="section-label">
            <Cpu size={13} /> Local System Diagnostics
          </div>
          {!health ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.88rem' }}>
              Checking local backend at <code>127.0.0.1:8000</code>…
            </p>
          ) : (
            <div style={{ display: 'grid', gap: 12 }}>
              {[
                {
                  label: 'Ollama Service',
                  ok: health.ollama.online,
                  detail: health.ollama.online ? health.ollama.url : health.ollama.error ?? 'Offline',
                },
                {
                  label: `Model (${health.ollama.selected_model})`,
                  ok: health.ollama.model_available,
                  detail: health.ollama.models.join(', ') || 'None detected',
                },
                {
                  label: 'FFmpeg Video Assembler',
                  ok: health.ffmpeg.available,
                  detail: health.ffmpeg.version,
                },
                {
                  label: 'Local TTS Narration',
                  ok: health.tts.available,
                  detail: `${health.tts.engine} (${health.tts.voices.map((v) => v.key).join(', ') || 'none'})`,
                },
                {
                  label: 'Export Directory',
                  ok: true,
                  detail: `D:\\AI\\AdaptiveLearningDemo\\${health.output_dir}`,
                },
              ].map((item) => (
                <div
                  key={item.label}
                  style={{
                    padding: '12px 14px',
                    borderRadius: 11,
                    background: 'rgba(255,255,255,0.03)',
                    border: '1px solid var(--border)',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 4 }}>
                    <span style={{ fontWeight: 600, fontSize: '0.87rem' }}>{item.label}</span>
                    {item.ok ? (
                      <CheckCircle2 size={16} color="#10b981" />
                    ) : (
                      <XCircle size={16} color="#f43f5e" />
                    )}
                  </div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: 'var(--text-muted)', wordBreak: 'break-word' }}>
                    {item.detail}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
