import { useEffect, useRef, useState, type FormEvent } from 'react';
import { AlertCircle, X } from 'lucide-react';
import { api } from '../api';
import type { CharacterPlugin, VoiceOption } from '../types';

interface CharacterCreatorProps {
  voices: VoiceOption[];
  onCreated: (ch: CharacterPlugin) => void;
  onClose: () => void;
}

const DEFAULT_PALETTE = {
  skin: '#f0c8a0',
  primary: '#0f766e',
  accent: '#f59e0b',
  hair: '#334155',
};

export function CharacterCreator({ voices, onCreated, onClose }: CharacterCreatorProps) {
  const nameRef = useRef<HTMLInputElement | null>(null);
  const [name, setName] = useState('');
  const [bodyStyle, setBodyStyle] = useState('explorer');
  const [accessory, setAccessory] = useState('goggles');
  const [voice, setVoice] = useState(voices[0]?.key ?? 'kokoro_heart');
  const [skin, setSkin] = useState(DEFAULT_PALETTE.skin);
  const [primary, setPrimary] = useState(DEFAULT_PALETTE.primary);
  const [accent, setAccent] = useState(DEFAULT_PALETTE.accent);
  const [hair, setHair] = useState(DEFAULT_PALETTE.hair);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (voices.length > 0 && !voices.some((v) => v.key === voice)) {
      setVoice(voices[0].key);
    }
  }, [voices, voice]);

  useEffect(() => {
    nameRef.current?.focus();
    const onKey = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    setError(null);
    try {
      const ch = await api.createCharacter({
        name: name.trim(),
        body_style: bodyStyle,
        accessory,
        voice,
        colors: { skin, primary, accent, hair },
      });
      onCreated(ch);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create character.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="char-creator-title"
      onMouseDown={(ev) => {
        if (ev.target === ev.currentTarget) onClose();
      }}
    >
      <div className="modal-panel">
        <div className="modal-head">
          <h2 id="char-creator-title" className="section-heading" style={{ margin: 0 }}>
            Create your own guide
          </h2>
          <button type="button" className="btn-secondary btn-icon" onClick={onClose} aria-label="Close character creator">
            <X size={18} />
          </button>
        </div>

        <p className="helper-text" style={{ marginBottom: 20 }}>
          Build an original classroom guide from safe shapes and colours. Copyrighted, real-person, and offensive names are blocked. Press Esc to close.
        </p>

        <form onSubmit={handleSubmit} className="page-container tight">
          <div className="field">
            <label htmlFor="char-name">Character name</label>
            <input
              ref={nameRef}
              id="char-name"
              type="text"
              className="field-input"
              placeholder="For example: Sunny Sprout"
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={28}
              required
            />
          </div>

          <div className="creator-grid">
            <div className="field">
              <label htmlFor="char-body">Body style</label>
              <select id="char-body" className="field-select" value={bodyStyle} onChange={(e) => setBodyStyle(e.target.value)}>
                <option value="explorer">Explorer (cape)</option>
                <option value="scholar">Scholar (scarf)</option>
                <option value="helper">Lantern helper (robot)</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="char-acc">Accessory</label>
              <select id="char-acc" className="field-select" value={accessory} onChange={(e) => setAccessory(e.target.value)}>
                <option value="goggles">Goggles</option>
                <option value="glasses">Glasses</option>
                <option value="headband">Headband</option>
                <option value="cap">Cap</option>
                <option value="none">None</option>
              </select>
            </div>

            <div className="field">
              <label htmlFor="char-voice">Voice</label>
              <select
                id="char-voice"
                className="field-select"
                value={voice}
                disabled={voices.length === 0}
                onChange={(e) => setVoice(e.target.value)}
              >
                {voices.length === 0 ? (
                  <option value={voice}>Loading local voices…</option>
                ) : (
                  voices.map((v) => (
                    <option key={v.key} value={v.key}>
                      {v.name}
                    </option>
                  ))
                )}
              </select>
            </div>
          </div>

          <div className="field">
            <label>Colours</label>
            <div className="color-pickers">
              <label className="color-chip">
                <input type="color" value={skin} onChange={(e) => setSkin(e.target.value)} aria-label="Skin colour" />
                <span>Skin</span>
              </label>
              <label className="color-chip">
                <input type="color" value={primary} onChange={(e) => setPrimary(e.target.value)} aria-label="Outfit colour" />
                <span>Outfit</span>
              </label>
              <label className="color-chip">
                <input type="color" value={accent} onChange={(e) => setAccent(e.target.value)} aria-label="Accent colour" />
                <span>Accent</span>
              </label>
              <label className="color-chip">
                <input type="color" value={hair} onChange={(e) => setHair(e.target.value)} aria-label="Hair colour" />
                <span>Hair</span>
              </label>
            </div>
          </div>

          {error && (
            <div className="notice notice-err" role="alert">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{error}</span>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={!name.trim() || saving}>
              {saving ? 'Creating…' : 'Create guide'}
            </button>
          </div>
          {!name.trim() && (
            <p className="disabled-hint" style={{ textAlign: 'right' }}>
              Enter a character name to enable Create guide.
            </p>
          )}
        </form>
      </div>
    </div>
  );
}
