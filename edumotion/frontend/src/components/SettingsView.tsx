import { useEffect, useState } from 'react';
import { RefreshCw, Volume2 } from 'lucide-react';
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
  const [pronOk, setPronOk] = useState(true);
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
      setPronOk(true);
      setPronMsg(`Saved ${Object.keys(entries).length} entries locally.`);
    } catch (err) {
      setPronOk(false);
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

  const modelMismatch =
    health !== null &&
    health.ollama.selected_model !== prefs.model;

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-sub">Default lesson options, offline pronunciation dictionary, and live system checks.</p>
        </div>
        <button type="button" className="btn-secondary" onClick={onRefreshHealth}>
          <RefreshCw size={16} />
          <span>Refresh checks</span>
        </button>
      </header>

      <div className="settings-grid">
        {/* Card 1: Defaults */}
        <section className="card">
          <h2 className="section-heading">Defaults</h2>

          <div className="setting-row">
            <div>
              <label htmlFor="pref-model" className="label-text">Local AI model (Ollama)</label>
              <p className="helper-text">
                Used for Create, Storyboard Preview, and Regenerate.
                {modelMismatch ? ` Backend checked: ${health?.ollama.selected_model}.` : ''}
              </p>
            </div>
            <div className="setting-control">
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
          </div>

          <div className="setting-row">
            <div>
              <label htmlFor="pref-age-group" className="label-text">Default age group</label>
              <p className="helper-text">Adjusts wording, pace, and visual density.</p>
            </div>
            <div className="setting-control">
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
          </div>

          <div className="setting-row">
            <div>
              <label htmlFor="pref-dur" className="label-text">Target length</label>
              <p className="helper-text">Typical scene count scales with video duration.</p>
            </div>
            <div className="setting-control">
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
          </div>

          <div className="setting-row">
            <div>
              <label htmlFor="pref-voice" className="label-text">Narrator voice</label>
              <p className="helper-text">Offline voices installed locally.</p>
            </div>
            <div className="setting-control">
              <select
                id="pref-voice"
                className="field-select"
                value={prefs.voice}
                onChange={(e) => onUpdatePrefs({ ...prefs, voice: e.target.value })}
              >
                {voices.map((v) => (
                  <option key={v.key} value={v.key}>
                    {v.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn-secondary btn-icon"
                onClick={previewVoice}
                disabled={previewing}
                aria-label="Preview voice"
              >
                <Volume2 size={16} />
              </button>
            </div>
          </div>

          {previewUrl && (
            <div className="setting-row">
              <span className="helper-text">Preview audio</span>
              <audio src={previewUrl} controls autoPlay style={{ height: 36, maxWidth: '100%' }} />
            </div>
          )}

          <div className="setting-row">
            <div>
              <label htmlFor="pref-speed" className="label-text">Speech speed</label>
              <p className="helper-text tabular">{prefs.speed.toFixed(2)}×</p>
            </div>
            <div className="setting-control">
              <input
                id="pref-speed"
                type="range"
                min={0.75}
                max={1.3}
                step={0.05}
                value={prefs.speed}
                style={{ width: '100%', accentColor: 'var(--teal)' }}
                onChange={(e) => onUpdatePrefs({ ...prefs, speed: Number(e.target.value) })}
              />
            </div>
          </div>

          <div className="setting-row setting-row-inline">
            <label htmlFor="pref-calm" className="label-text">Calm motion (reduced zooms &amp; fades)</label>
            <input
              id="pref-calm"
              type="checkbox"
              checked={prefs.calmMotion}
              style={{ width: 20, height: 20, accentColor: 'var(--teal)', flexShrink: 0 }}
              onChange={(e) => onUpdatePrefs({ ...prefs, calmMotion: e.target.checked })}
            />
          </div>

          <div className="setting-row setting-row-inline">
            <label htmlFor="pref-cvd" className="label-text">Colour-blind-safe palette (Okabe–Ito)</label>
            <input
              id="pref-cvd"
              type="checkbox"
              checked={prefs.colorBlindSafe}
              style={{ width: 20, height: 20, accentColor: 'var(--teal)', flexShrink: 0 }}
              onChange={(e) => onUpdatePrefs({ ...prefs, colorBlindSafe: e.target.checked })}
            />
          </div>
        </section>

        {/* Card 2: Pronunciation */}
        <section className="card">
          <h2 className="section-heading">Pronunciation</h2>
          <p className="helper-text" style={{ marginBottom: 12 }}>
            One entry per line as <code>term = spoken hint</code>. Applied offline before TTS synthesis.
          </p>
          <textarea
            className="topic-textarea"
            aria-label="Pronunciation dictionary entries"
            style={{ fontFamily: 'var(--font-mono)', fontSize: 'var(--t-label)', minHeight: 228 }}
            value={pronText}
            onChange={(e) => setPronText(e.target.value)}
          />
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 12, marginTop: 12 }}>
            <button type="button" className="btn-primary" onClick={savePron}>
              Save dictionary
            </button>
            {pronMsg && (
              <span className={`badge ${pronOk ? 'badge-ok' : 'badge-err'}`}>{pronMsg}</span>
            )}
          </div>
        </section>

        {/* Card 3: System Status */}
        <section className="card">
          <h2 className="section-heading">System status</h2>

          {!health ? (
            <p className="helper-text">Checking local services…</p>
          ) : (
            <div>
              {[
                {
                  label: 'Ollama',
                  status: health.ollama.online ? 'ok' : 'err',
                  badge: health.ollama.online ? 'Ready' : 'Offline',
                  detail: health.ollama.online ? health.ollama.url : health.ollama.error ?? 'Not reachable',
                },
                {
                  label: 'Active model',
                  status: health.ollama.model_available ? 'ok' : 'err',
                  badge: health.ollama.model_available ? 'Ready' : 'Missing',
                  detail: health.ollama.model_available
                    ? `${health.ollama.selected_model} (installed: ${health.ollama.models.join(', ')})`
                    : `Missing ${health.ollama.selected_model}`,
                },
                {
                  label: 'FFmpeg',
                  status: health.ffmpeg.available ? 'ok' : 'err',
                  badge: health.ffmpeg.available ? 'Ready' : 'Missing',
                  detail: health.ffmpeg.version,
                },
                {
                  label: 'Voice engine',
                  status: health.tts.available ? 'ok' : 'err',
                  badge: health.tts.available ? 'Ready' : 'Unavailable',
                  detail: health.tts.voices.length > 0
                    ? `${health.tts.engine}: ${health.tts.voices.map((v) => v.key).join(', ')}`
                    : health.tts.engine,
                },
                {
                  label: 'Manim templates',
                  status: health.manim_available ? 'ok' : 'warn',
                  badge: health.manim_available ? 'Installed' : 'Optional',
                  detail: health.manim_available
                    ? 'Data-only maths & physics templates enabled'
                    : 'Not installed — Pillow renderer handles every scene automatically',
                },
                {
                  label: 'Indic text shaping (Hindi / Gujarati)',
                  status: health.indic_shaping?.proper_indic_shaping ? 'ok' : 'warn',
                  badge: health.indic_shaping?.proper_indic_shaping ? 'Ready' : 'Fallback',
                  detail: health.indic_shaping?.proper_indic_shaping
                    ? 'Nirmala.ttc + HarfBuzz shaping ready (pending native speaker review)'
                    : 'Fallback shaping only',
                },
                {
                  label: 'Render queue',
                  status: 'ok',
                  badge: 'Single worker',
                  detail: `Active: ${health.queue?.active_job ?? 'none'}, queued: ${health.queue?.pending_jobs.length ?? 0}`,
                },
                {
                  label: 'Offline readiness',
                  status: health.offline_ready ? 'ok' : 'err',
                  badge: health.offline_ready ? 'Ready' : 'Needs setup',
                  detail: health.offline_ready
                    ? 'All required local tools and voices are available.'
                    : 'One or more required dependencies failed checks.',
                },
                {
                  label: 'Storage',
                  status: 'ok',
                  badge: health.storage ? `${health.storage.disk_free_gb.toFixed(1)} GB free` : 'Local',
                  detail: `${health.output_dir}${health.storage ? ` (${health.storage.total_videos} videos)` : ''}`,
                },
              ].map((row) => (
                <div key={row.label} className="setting-row">
                  <div style={{ minWidth: 0 }}>
                    <div className="label-text">{row.label}</div>
                    <p className="helper-text" style={{ wordBreak: 'break-word' }}>{row.detail}</p>
                  </div>
                  <span className={`badge badge-${row.status}`}>{row.badge}</span>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
