import { useState, type FormEvent } from 'react';
import { AlertCircle, ArrowRight, Loader2, Mic, MicOff } from 'lucide-react';
import type { ExampleTopic, HealthResponse, UserPreferences } from '../types';

const EXAMPLES: ExampleTopic[] = [
  {
    subject: 'Physics',
    topic: 'How does electromagnetic induction work?',
    dotColor: '#6ea8c9',
  },
  {
    subject: 'Biology',
    topic: 'How does the human heart work?',
    dotColor: '#6ea884',
  },
  {
    subject: 'Mathematics',
    topic: 'How do differential equations model motion?',
    dotColor: '#c9a66b',
  },
  {
    subject: 'History',
    topic: 'How the printing press transformed European knowledge',
    dotColor: '#c97e5e',
  },
  {
    subject: 'Computer Sci',
    topic: 'How a CPU fetches, decodes, and executes an instruction',
    dotColor: '#9b96c9',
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
    voice: string;
  }) => void;
}

export function CreateView({ prefs, health, submitting, error, onGenerate }: CreateViewProps) {
  const [topic, setTopic] = useState('');
  const [age, setAge] = useState(prefs.defaultAge);
  const [duration, setDuration] = useState(prefs.defaultDuration);
  const [enableTts, setEnableTts] = useState(prefs.enableTts);
  const [voice, setVoice] = useState(prefs.voice);

  const voices = health?.tts.voices ?? [];
  const ollamaOffline = health && (!health.ollama.online || !health.ollama.model_available);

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

  return (
    <div className="create-wrap">
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 24, marginBottom: 28 }}>
        <div style={{ minWidth: 0 }}>
          <h1 className="create-headline" style={{ marginBottom: 12 }}>
            Give us a topic. We’ll turn it into a lesson worth watching.
          </h1>
          <p className="create-lead" style={{ marginBottom: 0 }}>
            Write any subject below. Your local model structures the explanation, drafts natural
            narration, directs animated visuals, and exports a playable MP4 offline.
          </p>
        </div>
        <div className="spark-host-badge" aria-hidden="true">
          <img src="/captain_spark/idle.png" alt="Captain Spark" width={78} height={135} />
          <span>Hosted by Captain Spark</span>
        </div>
      </div>

      <form className="brief-box" onSubmit={handleSubmit}>
        <label htmlFor="topic-brief" className="kicker" style={{ display: 'block', marginBottom: 8 }}>
          Film brief
        </label>
        <textarea
          id="topic-brief"
          className="brief-textarea"
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
          onKeyDown={(e) => {
            if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && topic.trim() && !submitting) {
              e.preventDefault();
              handleSubmit(e as unknown as FormEvent);
            }
          }}
          placeholder="What do you want to teach or understand today?"
          maxLength={240}
          rows={3}
        />

        <div className="brief-bar">
          <div className="brief-controls">
            <label className="field-inline">
              <span>Age</span>
              <select
                className="field-select"
                value={age}
                onChange={(e) => setAge(Number(e.target.value))}
              >
                <option value={10}>10</option>
                <option value={12}>12</option>
                <option value={14}>14</option>
                <option value={18}>18</option>
                <option value={22}>22</option>
              </select>
            </label>

            <label className="field-inline">
              <span>Length</span>
              <select
                className="field-select"
                value={duration}
                onChange={(e) => setDuration(Number(e.target.value))}
              >
                <option value={1}>1 min</option>
                <option value={2}>2 min</option>
                <option value={3}>3 min</option>
              </select>
            </label>

            <button
              type="button"
              className="toggle-btn"
              aria-pressed={enableTts}
              onClick={() => setEnableTts((v) => !v)}
            >
              {enableTts ? <Mic size={14} /> : <MicOff size={14} />}
              <span>{enableTts ? 'Narration' : 'Silent'}</span>
            </button>

            {enableTts && (
              <label className="field-inline">
                <span>Voice</span>
                <select
                  className="field-select"
                  value={voice}
                  onChange={(e) => setVoice(e.target.value)}
                >
                  {voices.length > 0 ? (
                    voices.map((v) => (
                      <option key={v.key} value={v.key}>
                        {v.role} ({v.key})
                      </option>
                    ))
                  ) : (
                    <>
                      <option value="lessac">Lessac (Neural)</option>
                      <option value="ryan">Ryan (Neural)</option>
                      <option value="zira">Zira (SAPI5)</option>
                      <option value="david">David (SAPI5)</option>
                    </>
                  )}
                </select>
              </label>
            )}
          </div>

          <button type="submit" className="btn-primary" disabled={!topic.trim() || submitting}>
            {submitting ? (
              <>
                <Loader2 size={16} className="spin" />
                <span>Starting…</span>
              </>
            ) : (
              <>
                <span>Create film</span>
                <ArrowRight size={16} />
              </>
            )}
          </button>
        </div>
      </form>

      {ollamaOffline && (
        <div className="notice notice-err" role="alert">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong>Local model unavailable.</strong>{' '}
            {health?.ollama.error || `Model ${health?.ollama.selected_model} is not installed in Ollama.`}
          </div>
        </div>
      )}

      {error && (
        <div className="notice notice-err" role="alert">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>{error}</div>
        </div>
      )}

      <section className="slate-section" aria-label="Example topics">
        <h2 className="kicker">Sample briefs</h2>
        <div className="slate-list">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.subject}
              type="button"
              className="slate-row"
              onClick={() => setTopic(ex.topic)}
            >
              <span className="slate-subject">
                <span className="subject-dot" style={{ background: ex.dotColor }} />
                {ex.subject}
              </span>
              <span className="slate-topic">{ex.topic}</span>
              <span className="slate-action">Use brief</span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
