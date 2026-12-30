import { useState, type FormEvent } from 'react';
import { AlertCircle, X } from 'lucide-react';
import { api } from '../api';
import type { CharacterPlugin, VoiceOption } from '../types';

interface CharacterCreatorProps {
  voices: VoiceOption[];
  onCreated: (ch: CharacterPlugin) => void;
  onClose: () => void;
}

export function CharacterCreator({ voices, onCreated, onClose }: CharacterCreatorProps) {
  const [name, setName] = useState('');
  const [bodyStyle, setBodyStyle] = useState('explorer');
  const [accessory, setAccessory] = useState('goggles');
  const [voice, setVoice] = useState(voices[0]?.key ?? 'lessac');
  const [skin, setSkin] = useState('#f0c8a0');
  const [primary, setPrimary] = useState('#2a5d9e');
  const [accent, setAccent] = useState('#b32922');
  const [hair, setHair] = useState('#4f2f1e');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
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
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="char-creator-title">
      <div className="modal-panel">
        <div className="modal-head">
          <h2 id="char-creator-title" className="section-heading" style={{ margin: 0 }}>
            Create your own character
          </h2>
          <button type="button" className="btn-secondary btn-icon" onClick={onClose} aria-label="Close">
            <X size={16} />
          </button>
        </div>

        <p className="setting-hint" style={{ marginBottom: 16 }}>
          Build an original guide from safe shapes and colours. Copyrighted, real-person, and offensive names are blocked.
        </p>

        <form onSubmit={handleSubmit} className="topic-form">
          <div className="field">
            <label htmlFor="char-name">Character name</label>
            <input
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

          <div className="creator-row">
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
              <select id="char-voice" className="field-select" value={voice} onChange={(e) => setVoice(e.target.value)}>
                {voices.map((v) => (
                  <option key={v.key} value={v.key}>
                    {v.role} ({v.key})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="color-pickers">
            <label className="color-chip">
              <input type="color" value={skin} onChange={(e) => setSkin(e.target.value)} />
              <span>Skin</span>
            </label>
            <label className="color-chip">
              <input type="color" value={primary} onChange={(e) => setPrimary(e.target.value)} />
              <span>Outfit</span>
            </label>
            <label className="color-chip">
              <input type="color" value={accent} onChange={(e) => setAccent(e.target.value)} />
              <span>Accent</span>
            </label>
            <label className="color-chip">
              <input type="color" value={hair} onChange={(e) => setHair(e.target.value)} />
              <span>Hair</span>
            </label>
          </div>

          {error && (
            <div className="notice notice-err" role="alert" style={{ marginTop: 0 }}>
              <AlertCircle size={15} style={{ flexShrink: 0, marginTop: 2 }} />
              <span>{error}</span>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
            <button type="button" className="btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" disabled={!name.trim() || saving}>
              {saving ? 'Creating…' : 'Create character'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
