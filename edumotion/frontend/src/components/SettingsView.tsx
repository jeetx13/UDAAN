import { useEffect, useState } from 'react';
import { Volume2 } from 'lucide-react';
import { api } from '../api';
import type { HealthResponse, UserPreferences } from '../types';

interface SettingsViewProps {
  prefs: UserPreferences;
  onUpdatePrefs: (next: UserPreferences) => void;
  health: HealthResponse | null;
  onRefreshHealth: () => void;
}

export function SettingsView({ prefs, onUpdatePrefs, health, onRefreshHealth }: SettingsViewProps) {
  const voices = health?.tts.voices ?? [];
  const models = health?.ollama.models ?? [];
  const [pronText, setPronText] = useState('');
  const [pronMsg, setPronMsg] = useState<string | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewing, setPreviewing] = useState(false);

  useEffect(() => {
    api
      .getPronunciation()
      .then((res) => {
        const lines = Object.entries(res.entries).map(([k, v]) => `${k} = ${v}`);
        setPronText(lines.join('\n'));
      })
      .catch(() => {});
  }, []);

  const savePron = async () => {
    const entries: Record<string, string> = {};
    for (const line of pronText.split('\n')) {
      const idx = line.indexOf('=');
      if (idx <= 0) continue;
      const k = line.slice(0, idx).trim();
      const v = line.slice(idx + 1).trim();
      if (k && v) entries[k] = v;
    }
    try {
      await api.savePronunciation(entries);
      setPronMsg(`Saved ${Object.keys(entries).length} entries locally.`);
    } catch (err) {
      setPronMsg(err instanceof Error ? err.message : 'Save failed.');
    }
  };

  const previewVoice = async () => {
    setPreviewing(true);
    try {
      const res = await api.previewVoice({ voice: prefs.voice, speed: prefs.speed });
      setPreviewUrl(`${res.audio_url}?t=${Date.now()}`);
    } finally {
      setPreviewing(false);
    }
  };

  return (
    <div>
      <header className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-sub">Model selection, voice, accessibility defaults, and local diagnostics.</p>
        </div>
        <button type="button" className="btn-secondary" onClick={onRefreshHealth}>
          Refresh checks
        </button>
      </header>

      <section className="settings-section">
        <h2 className="section-heading">Defaults & accessibility</h2>

        <div className="setting-row">
          <div>
            <label htmlFor="pref-model" className="setting-label">Local AI model (Ollama)</label>
            <div className="setting-hint">Choose among installed offline models.</div>
          </div>
          <select
            id="pref-model"
            className="field-select"
            value={prefs.model}
            onChange={(e) => onUpdatePrefs({ ...prefs, model: e.target.value })}
          >
            {(models.length > 0 ? models : [prefs.model]).map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </div>

        <div className="setting-row">
          <div>
            <label htmlFor="pref-age-group" className="setting-label">Default age group</label>
            <div className="setting-hint">Adjusts text amount, pace, and diagram style.</div>
          </div>
          <select
            id="pref-age-group"
            className="field-select"
            value={prefs.defaultAgeGroup}
            onChange={(e) => onUpdatePrefs({ ...prefs, defaultAgeGroup: e.target.value })}
          >
            <option value="4-7">Ages 4–7</option>
            <option value="8-10">Ages 8–10</option>
            <option value="11-15">Ages 11–15</option>
            <option value="16+">Ages 16+</option>
          </select>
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
          <label htmlFor="pref-voice" className="setting-label">Narrator voice</label>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
            <select
              id="pref-voice"
              className="field-select"
              value={prefs.voice}
              onChange={(e) => onUpdatePrefs({ ...prefs, voice: e.target.value })}
            >
              {voices.map((v) => (
                <option key={v.key} value={v.key}>
                  {v.role} ({v.key})
                </option>
              ))}
            </select>
            <button type="button" className="btn-secondary btn-icon" onClick={previewVoice} disabled={previewing} aria-label="Preview voice">
              <Volume2 size={15} />
            </button>
          </div>
        </div>

        {previewUrl && (
          <div className="setting-row">
            <span className="setting-hint">Voice preview</span>
            <audio src={previewUrl} controls autoPlay style={{ height: 32 }} />
          </div>
        )}

        <div className="setting-row">
          <div>
            <label htmlFor="pref-speed" className="setting-label">Speech speed</label>
            <div className="setting-hint tabular">{prefs.speed.toFixed(2)}×</div>
          </div>
          <input
            id="pref-speed"
            type="range"
            min={0.75}
            max={1.3}
            step={0.05}
            value={prefs.speed}
            style={{ accentColor: 'var(--accent)', width: 180 }}
            onChange={(e) => onUpdatePrefs({ ...prefs, speed: Number(e.target.value) })}
          />
        </div>

        <div className="setting-row">
          <label htmlFor="pref-calm" className="setting-label">Calm motion (reduced zooms & fades)</label>
          <input
            id="pref-calm"
            type="checkbox"
            checked={prefs.calmMotion}
            style={{ width: 18, height: 18, accentColor: 'var(--accent)' }}
            onChange={(e) => onUpdatePrefs({ ...prefs, calmMotion: e.target.checked })}
          />
        </div>

        <div className="setting-row">
          <label htmlFor="pref-cvd" className="setting-label">Colour-blind-safe palette (Okabe–Ito)</label>
          <input
            id="pref-cvd"
            type="checkbox"
            checked={prefs.colorBlindSafe}
            style={{ width: 18, height: 18, accentColor: 'var(--accent)' }}
            onChange={(e) => onUpdatePrefs({ ...prefs, colorBlindSafe: e.target.checked })}
          />
        </div>
      </section>

      <section className="settings-section">
        <h2 className="section-heading">Pronunciation dictionary</h2>
        <p className="setting-hint" style={{ marginBottom: 8 }}>
          One entry per line as <code>term = spoken hint</code>. Applied offline before TTS synthesis.
        </p>
        <textarea
          className="topic-textarea"
          style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem', minHeight: 140 }}
          value={pronText}
          onChange={(e) => setPronText(e.target.value)}
        />
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginTop: 10 }}>
          <button type="button" className="btn-secondary" onClick={savePron}>
            Save dictionary
          </button>
          {pronMsg && <span className="setting-hint">{pronMsg}</span>}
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
                label: 'Selected model',
                ok: health.ollama.model_available,
                detail: health.ollama.model_available
                  ? `${health.ollama.selected_model} (installed: ${health.ollama.models.join(', ')})`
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
                label: 'Manim templates',
                ok: Boolean(health.manim_available),
                detail: health.manim_available
                  ? 'Installed (data-only templates enabled)'
                  : 'Optional — not installed; Pillow renderer handles math/physics cleanly',
              },
              {
                label: 'Indic text shaping (Hindi / Gujarati)',
                ok: Boolean(health.indic_shaping?.proper_indic_shaping),
                detail: health.indic_shaping?.proper_indic_shaping
                  ? 'Nirmala.ttc + HarfBuzz ready (pending native speaker review)'
                  : 'Fallback shaping only',
              },
              {
                label: 'Render queue',
                ok: true,
                detail: `Single worker (active: ${health.queue?.active_job ?? 'none'}, queued: ${health.queue?.pending_jobs.length ?? 0})`,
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
                  {row.ok ? 'Ready' : 'Fallback / Off'}
                </span>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
