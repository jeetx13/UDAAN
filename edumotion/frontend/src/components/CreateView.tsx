import { useState, type FormEvent } from 'react';
import {
  AlertTriangle,
  Clock,
  Loader2,
  Mic,
  MicOff,
  Sparkles,
  User,
  Wand2,
} from 'lucide-react';
import type { ExampleTopic, HealthResponse, UserPreferences } from '../types';

const EXAMPLES: ExampleTopic[] = [
  {
    subject: 'Physics',
    label: 'Physics',
    topic: 'How prism dispersion splits white light into a rainbow',
    accent: '#38bdf8',
  },
  {
    subject: 'Biology',
    label: 'Biology',
    topic: 'How photosynthesis turns sunlight into chemical energy',
    accent: '#34d399',
  },
  {
    subject: 'Mathematics',
    label: 'Mathematics',
    topic: 'Why the Pythagorean theorem works geometrically',
    accent: '#a78bfa',
  },
  {
    subject: 'History',
    label: 'History',
    topic: 'How the Silk Road connected empires and ideas',
    accent: '#f59e0b',
  },
  {
    subject: 'Computer Science',
    label: 'CS',
    topic: 'How binary search finds an item in logarithmic time',
    accent: '#60a5fa',
  },
];

interface CreateViewProps {
  prefs: UserPreferences;
  health: HealthResponse | null;
  submitting: boolean;
  error: string | null;
  onGenerate: (params: {
    topic: string;
    age: number;
    duration_minutes: number;
    enable_tts: boolean;
    voice: 'zira' | 'david';
  }) => void;
}

export function CreateView({ prefs, health, submitting, error, onGenerate }: CreateViewProps) {
  const [topic, setTopic] = useState('');
  const [age, setAge] = useState(prefs.defaultAge);
  const [duration, setDuration] = useState(prefs.defaultDuration);
  const [enableTts, setEnableTts] = useState(prefs.enableTts);
  const [voice, setVoice] = useState<'zira' | 'david'>(prefs.voice);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!topic.trim() || submitting) return;
    onGenerate({
      topic: topic.trim(),
      age,
      duration_minutes: duration,
      enable_tts: enableTts,
      voice,
    });
  };

  const ollamaOffline = health && (!health.ollama.online || !health.ollama.model_available);

  return (
    <div className="view-fade">
      <div className="hero-block">
        <div className="hero-eyebrow">
          <Sparkles size={13} />
          100% Local AI · Ollama + FFmpeg Studio
        </div>
        <h1 className="hero-title">Turn any topic into a visual learning experience.</h1>
        <p className="hero-subtitle">
          Enter any concept from physics to history. EduMotion AI plans structured scenes,
          generates voiceover narration, animates custom motion graphics, and exports a
          playable MP4 right on your machine.
        </p>
      </div>

      <form className="composer-card" onSubmit={handleSubmit}>
        <div className="composer-input-row">
          <input
            type="text"
            className="topic-input"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="What do you want to learn today?"
            aria-label="Educational topic"
            maxLength={220}
            autoFocus
          />
          <button
            type="submit"
            className="btn-primary"
            disabled={!topic.trim() || submitting}
          >
            {submitting ? (
              <>
                <Loader2 size={18} className="spin" />
                Starting…
              </>
            ) : (
              <>
                <Wand2 size={18} />
                Generate Video
              </>
            )}
          </button>
        </div>

        <div className="composer-controls">
          <div className="control-group">
            <Clock size={14} style={{ color: 'var(--cyan)' }} />
            <label htmlFor="duration-select">Duration</label>
            <select
              id="duration-select"
              className="control-select"
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
            >
              <option value={1}>~1 min (Fast MVP)</option>
              <option value={2}>~2 min (Balanced)</option>
              <option value={3}>~3 min (In-depth)</option>
            </select>
          </div>

          <div className="control-group">
            <User size={14} style={{ color: 'var(--violet)' }} />
            <label htmlFor="age-select">Learner Age</label>
            <select
              id="age-select"
              className="control-select"
              value={age}
              onChange={(e) => setAge(Number(e.target.value))}
            >
              <option value={9}>9 yrs (Elementary)</option>
              <option value={12}>12 yrs (Middle School)</option>
              <option value={14}>14 yrs (High School)</option>
              <option value={18}>18 yrs (College)</option>
              <option value={22}>22 yrs (Adult)</option>
            </select>
          </div>

          <button
            type="button"
            className={`toggle-pill ${enableTts ? 'active' : ''}`}
            onClick={() => setEnableTts((v) => !v)}
          >
            {enableTts ? <Mic size={14} /> : <MicOff size={14} />}
            {enableTts ? 'Narration On' : 'Silent Mode'}
          </button>

          {enableTts && (
            <div className="control-group">
              <label htmlFor="voice-select">Voice</label>
              <select
                id="voice-select"
                className="control-select"
                value={voice}
                onChange={(e) => setVoice(e.target.value as 'zira' | 'david')}
              >
                <option value="zira">Zira (Local SAPI5)</option>
                <option value="david">David (Local SAPI5)</option>
              </select>
            </div>
          )}
        </div>
      </form>

      {ollamaOffline && (
        <div className="error-banner" style={{ maxWidth: 840, margin: '18px auto 0' }}>
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>Local AI unavailable:</strong>{' '}
            {health?.ollama.error ||
              `Model '${health?.ollama.selected_model}' not found in Ollama.`}
          </div>
        </div>
      )}

      {error && (
        <div className="error-banner" style={{ maxWidth: 840, margin: '18px auto 0' }}>
          <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>{error}</div>
        </div>
      )}

      <div className="examples-section">
        <div className="section-label">
          <Sparkles size={13} />
          Try any subject — click a prompt to fill
        </div>
        <div className="examples-grid">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.subject}
              type="button"
              className="example-card"
              onClick={() => setTopic(ex.topic)}
            >
              <span
                className="example-subject"
                style={{ color: ex.accent, border: `1px solid ${ex.accent}33` }}
              >
                {ex.label}
              </span>
              <span className="example-topic">{ex.topic}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
