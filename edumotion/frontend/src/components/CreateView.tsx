import { useState, type FormEvent } from 'react';
import { AlertCircle, Loader2 } from 'lucide-react';
import type { HealthResponse, UserPreferences } from '../types';

const SUGGESTIONS = [
  { subject: 'Physics', dot: 'var(--sub-physics)', topic: 'How does electromagnetic induction work?' },
  { subject: 'Biology', dot: 'var(--sub-biology)', topic: 'How does the human heart work?' },
  { subject: 'Mathematics', dot: 'var(--sub-math)', topic: 'How do differential equations model motion?' },
  { subject: 'History', dot: 'var(--sub-history)', topic: 'How the printing press transformed European knowledge' },
  { subject: 'Computer science', dot: 'var(--sub-cs)', topic: 'How a CPU fetches, decodes, and executes an instruction' },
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
  const ollamaDown = health !== null && (!health.ollama.online || !health.ollama.model_available);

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
      <header className="page-header">
        <div>
          <h1 className="page-title">Create a lesson video</h1>
          <p className="page-sub">
            Type any subject to generate a narrated, animated MP4 locally on your computer.
          </p>
        </div>
      </header>

      <div className="create-grid">
        <div>
          <form className="topic-form" onSubmit={handleSubmit}>
            <div>
              <label htmlFor="topic-input" className="topic-label">
                Lesson topic
              </label>
              <textarea
                id="topic-input"
                className="topic-textarea"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                onKeyDown={(e) => {
                  if ((e.metaKey || e.ctrlKey) && e.key === 'Enter' && topic.trim() && !submitting) {
                    e.preventDefault();
                    handleSubmit(e as unknown as FormEvent);
                  }
                }}
                placeholder="For example: How does photosynthesis work?"
                maxLength={240}
                rows={4}
              />
            </div>

            <div className="form-row">
              <div className="form-options">
                <div className="field">
                  <label htmlFor="age-select">Age</label>
                  <select
                    id="age-select"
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
                </div>

                <div className="field">
                  <label htmlFor="duration-select">Length</label>
                  <select
                    id="duration-select"
                    className="field-select"
                    value={duration}
                    onChange={(e) => setDuration(Number(e.target.value))}
                  >
                    <option value={1}>1 min</option>
                    <option value={2}>2 min</option>
                    <option value={3}>3 min</option>
                  </select>
                </div>

                <label className="check-inline">
                  <input
                    type="checkbox"
                    checked={enableTts}
                    onChange={(e) => setEnableTts(e.target.checked)}
                  />
                  <span>Narration</span>
                </label>

                {enableTts && (
                  <div className="field field-voice">
                    <label htmlFor="voice-select">Voice</label>
                    <select
                      id="voice-select"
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
                          <option value="lessac">Warm teacher (lessac)</option>
                          <option value="ryan">Calm narrator (ryan)</option>
                          <option value="zira">Zira (SAPI5)</option>
                          <option value="david">David (SAPI5)</option>
                        </>
                      )}
                    </select>
                  </div>
                )}
              </div>

              <button type="submit" className="btn-primary" disabled={!topic.trim() || submitting}>
                {submitting && <Loader2 size={15} className="spin" />}
                <span>{submitting ? 'Starting…' : 'Generate video'}</span>
              </button>
            </div>
          </form>

          {ollamaDown && (
            <div className="notice notice-err" role="alert">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                <strong>Ollama is unavailable.</strong>{' '}
                {health?.ollama.error || `Model ${health?.ollama.selected_model} is not installed.`}
              </div>
            </div>
          )}

          {error && (
            <div className="notice notice-err" role="alert">
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>{error}</div>
            </div>
          )}
        </div>

        <aside className="host-card" aria-label="Lesson host">
          <div className="host-frame">
            <img
              src="/captain_spark/idle.png"
              alt="Captain Spark"
              width={104}
              height={180}
            />
          </div>
          <div>
            <p className="host-title">Hosted by Captain Spark</p>
            <p className="host-copy">
              He introduces the question, guides key examples, and steps aside for full-frame diagrams.
            </p>
          </div>
        </aside>
      </div>

      <section className="suggestions" aria-label="Example topics">
        <h2 className="section-heading">Example topics</h2>
        <div className="suggestion-grid">
          {SUGGESTIONS.map((item) => (
            <button
              key={item.subject}
              type="button"
              className="suggestion-row"
              onClick={() => setTopic(item.topic)}
            >
              <span className="suggestion-subject">
                <span className="subject-dot" style={{ background: item.dot }} aria-hidden="true" />
                {item.subject}
              </span>
              <span>{item.topic}</span>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
