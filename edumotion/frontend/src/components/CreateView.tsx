import { useEffect, useState, type FormEvent } from 'react';
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronUp,
  Eye,
  Loader2,
  Play,
  Plus,
  Trash2,
  Volume2,
} from 'lucide-react';
import { api, type CreateJobPayload } from '../api';
import type { AgeProfile, CharacterPlugin, HealthResponse, LessonPlan, UserPreferences } from '../types';
import { CharacterCreator } from './CharacterCreator';

const SUGGESTIONS = [
  { key: 'physics', subject: 'Physics', topic: 'How does electromagnetic induction work?' },
  { key: 'biology', subject: 'Biology', topic: 'How does the human heart work?' },
  { key: 'mathematics', subject: 'Mathematics', topic: 'How do fractions work when adding and comparing them?' },
  { key: 'history', subject: 'History', topic: 'How the printing press transformed European knowledge' },
  { key: 'computer_science', subject: 'Computer science', topic: 'How a CPU fetches, decodes, and executes an instruction' },
];

const DEFAULT_AGE_GROUPS: AgeProfile[] = [
  { id: '4-7', label: 'Ages 4–7', min_age: 4, max_age: 7, default_age: 6, speech_speed: 0.86, default_calm_motion: true, visual_hint: 'Big pictures, very little text' },
  { id: '8-10', label: 'Ages 8–10', min_age: 8, max_age: 10, default_age: 9, speech_speed: 0.93, default_calm_motion: false, visual_hint: 'Simple labelled diagrams' },
  { id: '11-15', label: 'Ages 11–15', min_age: 11, max_age: 15, default_age: 13, speech_speed: 1.0, default_calm_motion: false, visual_hint: 'Balanced diagrams and formulas' },
  { id: '16+', label: 'Ages 16+', min_age: 16, max_age: 99, default_age: 18, speech_speed: 1.04, default_calm_motion: false, visual_hint: 'Detailed technical notation' },
];

interface CreateViewProps {
  prefs: UserPreferences;
  health: HealthResponse | null;
  submitting: boolean;
  error: string | null;
  onGenerate: (payload: CreateJobPayload) => void;
}

export function CreateView({ prefs, health, submitting, error, onGenerate }: CreateViewProps) {
  const [ageGroup, setAgeGroup] = useState(prefs.defaultAgeGroup || '11-15');
  const [characterId, setCharacterId] = useState(prefs.characterId || 'captain_spark');
  const [characters, setCharacters] = useState<CharacterPlugin[]>([]);
  const [showCreator, setShowCreator] = useState(false);

  const [topic, setTopic] = useState('');
  const [sourceNotes, setSourceNotes] = useState('');
  const [showNotes, setShowNotes] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [language, setLanguage] = useState(prefs.language || 'en');
  const [duration, setDuration] = useState(prefs.defaultDuration);
  const [enableTts, setEnableTts] = useState(prefs.enableTts);
  const [voice, setVoice] = useState(prefs.voice);
  const [speed, setSpeed] = useState(prefs.speed || 1.0);
  const [calmMotion, setCalmMotion] = useState(prefs.calmMotion || false);
  const [colorBlindSafe, setColorBlindSafe] = useState(prefs.colorBlindSafe || false);

  const [previewingVoice, setPreviewingVoice] = useState(false);
  const [previewAudioUrl, setPreviewAudioUrl] = useState<string | null>(null);

  const [planning, setPlanning] = useState(false);
  const [planError, setPlanError] = useState<string | null>(null);
  const [storyboard, setStoryboard] = useState<LessonPlan | null>(null);

  const voices = health?.tts.voices ?? [];
  const ollamaDown = health !== null && (!health.ollama.online || !health.ollama.model_available);

  useEffect(() => {
    api
      .listCharacters()
      .then((res) => setCharacters(res.characters))
      .catch(() => {});
  }, []);

  const selectedAge = DEFAULT_AGE_GROUPS.find((g) => g.id === ageGroup) ?? DEFAULT_AGE_GROUPS[2];
  const activeChar = characters.find((c) => c.id === characterId) ?? null;
  const activeVoiceLabel = voices.find((v) => v.key === voice)?.name ?? voice;
  const topicReady = topic.trim().length >= 2;

  const missingReason = !topicReady
    ? 'Enter a lesson topic (at least 2 characters) to enable Preview and Generate.'
    : ollamaDown
    ? `Model "${prefs.model}" is unavailable — check Settings.`
    : null;

  const buildPayload = (prebuilt?: LessonPlan): CreateJobPayload => ({
    topic: topic.trim(),
    age: selectedAge.default_age,
    age_group: ageGroup,
    duration_minutes: duration,
    enable_tts: enableTts,
    voice,
    speed,
    model: prefs.model,
    character_id: characterId,
    calm_motion: calmMotion,
    color_blind_safe: colorBlindSafe,
    source_notes: sourceNotes.trim(),
    language,
    lesson: prebuilt,
  });

  const handlePlanStoryboard = async () => {
    if (!topicReady || planning) return;
    setPlanning(true);
    setPlanError(null);
    setStoryboard(null);
    try {
      const res = await api.planStoryboard({
        topic: topic.trim(),
        age: selectedAge.default_age,
        age_group: ageGroup,
        duration_minutes: duration,
        model: prefs.model,
        source_notes: sourceNotes.trim(),
        language,
      });
      setStoryboard(res.lesson);
    } catch (err) {
      setPlanError(err instanceof Error ? err.message : 'Could not plan storyboard.');
    } finally {
      setPlanning(false);
    }
  };

  const handleSubmit = (e?: FormEvent) => {
    if (e) e.preventDefault();
    if (!topicReady || submitting || planning || ollamaDown) return;
    onGenerate(buildPayload(storyboard ?? undefined));
  };

  const handlePreviewVoice = async () => {
    setPreviewingVoice(true);
    setPlanError(null);
    try {
      const res = await api.previewVoice({
        voice,
        speed,
        text: `Hi! Let's explore ${topic.trim() || 'how things work'}, step by step.`,
      });
      setPreviewAudioUrl(`${res.audio_url}?t=${Date.now()}`);
    } catch (err) {
      setPlanError(err instanceof Error ? err.message : 'Voice preview failed.');
    } finally {
      setPreviewingVoice(false);
    }
  };

  const updateScene = (idx: number, patch: Partial<LessonPlan['scenes'][number]>) => {
    if (!storyboard) return;
    setStoryboard({
      ...storyboard,
      scenes: storyboard.scenes.map((s, i) => (i === idx ? { ...s, ...patch } : s)),
    });
  };

  const rejectScene = (idx: number) => {
    if (!storyboard || storyboard.scenes.length <= 2) return;
    const kept = storyboard.scenes
      .filter((_, i) => i !== idx)
      .map((s, i) => ({ ...s, scene_number: i + 1 }));
    setStoryboard({ ...storyboard, scenes: kept });
  };

  const steps = [
    { num: 1, label: 'Age', desc: selectedAge.label, done: true, active: false },
    { num: 2, label: 'Character', desc: activeChar?.name ?? 'Plain mode', done: true, active: false },
    { num: 3, label: 'Topic', desc: topicReady ? 'Ready' : 'Enter topic', done: topicReady, active: !topicReady },
    { num: 4, label: 'Preview', desc: storyboard ? `${storyboard.scenes.length} scenes` : 'Optional', done: Boolean(storyboard), active: topicReady && !storyboard },
  ];

  return (
    <div className="page-container">
      {/* Header Banner */}
      <header className="hero-banner">
        <div>
          <span className="hero-eyebrow">100% offline classroom studio</span>
          <h1 className="hero-title">Turn any topic into a lesson video</h1>
          <p className="hero-sub">
            Plan accurate, narrated lessons with Captain Spark or your own classroom guide, right on your computer.
          </p>
        </div>
        <img
          className="hero-spark"
          src="/captain_spark/point.png"
          alt="Captain Spark"
          width={96}
          height={120}
        />
      </header>

      {/* Step Indicators */}
      <div className="stepper" aria-label="Creation steps">
        {steps.map((s) => (
          <div key={s.num} className={`stepper-item${s.done ? ' done' : s.active ? ' active' : ''}`}>
            <span className="stepper-num" aria-hidden="true">
              {s.done ? <Check size={14} strokeWidth={2.5} /> : s.num}
            </span>
            <div style={{ minWidth: 0 }}>
              <div className="stepper-title">{s.label}</div>
              <div className="stepper-desc">{s.desc}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Form + Sticky Summary */}
      <div className="create-layout">
        <form id="create-lesson-form" className="create-form-col" onSubmit={handleSubmit}>
          {/* 1. Age group */}
          <section className="card">
            <h2 className="card-title" style={{ marginBottom: 16 }}>1. Choose learner age group</h2>
            <div className="pill-grid">
              {DEFAULT_AGE_GROUPS.map((g) => (
                <button
                  key={g.id}
                  type="button"
                  className={`choice-tile${ageGroup === g.id ? ' active' : ''}`}
                  aria-pressed={ageGroup === g.id}
                  onClick={() => {
                    setAgeGroup(g.id);
                    setCalmMotion(g.default_calm_motion);
                  }}
                >
                  <strong>{g.label}</strong>
                  <span>{g.visual_hint}</span>
                </button>
              ))}
            </div>
          </section>

          {/* 2. Character */}
          <section className="card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12, marginBottom: 16 }}>
              <h2 className="card-title">2. Choose your guide character</h2>
              <button type="button" className="btn-secondary btn-sm" onClick={() => setShowCreator(true)}>
                <Plus size={15} />
                <span>Create your own</span>
              </button>
            </div>
            <div className="char-strip">
              {characters.map((ch) => (
                <button
                  key={ch.id}
                  type="button"
                  className={`char-card${characterId === ch.id ? ' active' : ''}`}
                  aria-pressed={characterId === ch.id}
                  onClick={() => {
                    setCharacterId(ch.id);
                    if (ch.voice && voices.some((v) => v.key === ch.voice)) {
                      setVoice(ch.voice);
                    }
                  }}
                >
                  <span className="char-thumb">
                    <img src={ch.preview_url} alt={ch.name} width={72} height={82} />
                  </span>
                  <span className="char-name">{ch.name}</span>
                </button>
              ))}
              <button
                type="button"
                className={`char-card${characterId === 'none' ? ' active' : ''}`}
                aria-pressed={characterId === 'none'}
                onClick={() => setCharacterId('none')}
              >
                <span className="char-thumb char-plain">Aa</span>
                <span className="char-name">Plain (no guide)</span>
              </button>
            </div>
          </section>

          {/* 3. Topic & Advanced options */}
          <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <h2 className="card-title">3. Enter your lesson topic</h2>

            <div className="field">
              <label htmlFor="topic-input">What should this video teach?</label>
              <textarea
                id="topic-input"
                className="topic-textarea"
                value={topic}
                onChange={(e) => {
                  setTopic(e.target.value);
                  if (storyboard) setStoryboard(null);
                }}
                placeholder="For example: How do fractions work when adding and comparing them?"
                maxLength={240}
                rows={3}
              />
            </div>

            <div className="form-grid-2">
              <div className="field">
                <label htmlFor="lang-select">Language</label>
                <select
                  id="lang-select"
                  className="field-select"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                >
                  <option value="en">English</option>
                  <option value="hi">Hindi (pending native speaker review)</option>
                  <option value="gu">Gujarati (pending native speaker review)</option>
                </select>
              </div>
              <div className="field">
                <label htmlFor="duration-select">Target length</label>
                <select
                  id="duration-select"
                  className="field-select"
                  value={duration}
                  onChange={(e) => setDuration(Number(e.target.value))}
                >
                  <option value={1}>1 minute</option>
                  <option value={2}>2 minutes</option>
                  <option value={3}>3 minutes</option>
                </select>
              </div>
            </div>

            {language !== 'en' && (
              <div className="notice notice-warn">
                <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                <span>
                  {language === 'hi' ? 'Hindi' : 'Gujarati'} output is labelled <strong>pending native speaker review</strong>. Local shaping uses Windows Nirmala + HarfBuzz.
                  {language === 'hi' ? ' Offline voice: hi_priyamvada (Piper, CC BY-NC-SA 4.0).' : ' Offline voice: gu_google (Piper, CC BY-SA 4.0).'}
                </span>
              </div>
            )}

            <div>
              <button type="button" className="btn-link" onClick={() => setShowNotes((v) => !v)}>
                {showNotes ? 'Hide textbook / class notes' : 'Attach notes or textbook text (optional)'}
              </button>
              {showNotes && (
                <div className="field" style={{ marginTop: 8 }}>
                  <label htmlFor="source-notes">Source notes</label>
                  <textarea
                    id="source-notes"
                    className="topic-textarea"
                    style={{ minHeight: 88 }}
                    placeholder="Paste verified textbook facts or class notes. The model will treat these as the primary source of facts."
                    value={sourceNotes}
                    onChange={(e) => setSourceNotes(e.target.value)}
                    maxLength={12000}
                  />
                </div>
              )}
            </div>

            {/* Collapsible Advanced Options */}
            <div>
              <button
                type="button"
                className="advanced-toggle"
                aria-expanded={showAdvanced}
                onClick={() => setShowAdvanced((v) => !v)}
              >
                <span>Advanced options (voice, speed, calm motion, colour-blind palette)</span>
                {showAdvanced ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
              </button>

              {showAdvanced && (
                <div className="advanced-body">
                  <div className="form-grid-2">
                    <label className="check-inline">
                      <input type="checkbox" checked={enableTts} onChange={(e) => setEnableTts(e.target.checked)} />
                      <span>Include narration</span>
                    </label>
                    <label className="check-inline">
                      <input type="checkbox" checked={calmMotion} onChange={(e) => setCalmMotion(e.target.checked)} />
                      <span>Calm motion (reduced zooms)</span>
                    </label>
                    <label className="check-inline">
                      <input type="checkbox" checked={colorBlindSafe} onChange={(e) => setColorBlindSafe(e.target.checked)} />
                      <span>Colour-blind-safe palette</span>
                    </label>
                  </div>

                  {enableTts && (
                    <div className="form-grid-2">
                      <div className="field">
                        <label htmlFor="voice-select">Narrator voice</label>
                        <div style={{ display: 'flex', gap: 8 }}>
                          <select
                            id="voice-select"
                            className="field-select"
                            value={voice}
                            onChange={(e) => setVoice(e.target.value)}
                          >
                            {voices.length > 0 ? (
                              voices.map((v) => (
                                <option key={v.key} value={v.key}>
                                  {v.name}
                                </option>
                              ))
                            ) : (
                              <>
                                <option value="kokoro_heart">Heart (Kokoro)</option>
                                <option value="lessac">Warm teacher (lessac)</option>
                                <option value="ryan">Calm narrator (ryan)</option>
                              </>
                            )}
                          </select>
                          <button
                            type="button"
                            className="btn-secondary btn-icon"
                            title="Preview voice"
                            aria-label="Preview voice"
                            onClick={handlePreviewVoice}
                            disabled={previewingVoice}
                          >
                            {previewingVoice ? <Loader2 size={16} className="spin" /> : <Volume2 size={16} />}
                          </button>
                        </div>
                      </div>

                      <div className="field">
                        <label htmlFor="speed-range" className="tabular">
                          Speech speed ({speed.toFixed(2)}×)
                        </label>
                        <input
                          id="speed-range"
                          type="range"
                          min={0.75}
                          max={1.3}
                          step={0.05}
                          value={speed}
                          style={{ minHeight: 44, accentColor: 'var(--teal)' }}
                          onChange={(e) => setSpeed(Number(e.target.value))}
                        />
                      </div>
                    </div>
                  )}

                  {previewAudioUrl && (
                    <audio src={previewAudioUrl} controls autoPlay style={{ width: '100%', height: 36 }} />
                  )}
                </div>
              )}
            </div>

            {(ollamaDown || error || planError) && (
              <div className="notice notice-err" role="alert">
                <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
                <span>
                  {error || planError || `Ollama model "${prefs.model}" is unavailable (${health?.ollama.error || 'check Settings'}).`}
                </span>
              </div>
            )}
          </section>
        </form>

        {/* Sticky Summary Column */}
        <aside className="summary-col" aria-label="Lesson summary">
          <div className="card">
            <h2 className="card-title" style={{ marginBottom: 12 }}>Lesson summary</h2>

            <div className="summary-guide">
              <div className="summary-guide-img">
                {activeChar ? (
                  <img src={activeChar.preview_url} alt={activeChar.name} width={48} height={60} />
                ) : (
                  <span style={{ color: 'var(--navy-ink-muted)', fontWeight: 700 }}>Aa</span>
                )}
              </div>
              <div style={{ minWidth: 0 }}>
                <div className="label-text">{activeChar ? activeChar.name : 'Plain visual mode'}</div>
                <p className="helper-text" style={{ fontSize: 'var(--t-xs)' }}>
                  {activeChar ? 'Guides intro, prompts & quiz.' : 'Full-frame diagrams only.'}
                </p>
              </div>
            </div>

            <div className="summary-list">
              <div className="summary-row">
                <span>Topic</span>
                <strong title={topic || 'Not set'}>{topic.trim() || 'Not entered yet'}</strong>
              </div>
              <div className="summary-row">
                <span>Age group</span>
                <strong>{selectedAge.label}</strong>
              </div>
              <div className="summary-row">
                <span>Length</span>
                <strong>{duration} min</strong>
              </div>
              <div className="summary-row">
                <span>Language</span>
                <strong>{language === 'hi' ? 'Hindi' : language === 'gu' ? 'Gujarati' : 'English'}</strong>
              </div>
              <div className="summary-row">
                <span>Voice</span>
                <strong>{enableTts ? activeVoiceLabel : 'Off (silent)'}</strong>
              </div>
              <div className="summary-row">
                <span>Model</span>
                <strong>{prefs.model}</strong>
              </div>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              <button
                type="button"
                className="btn-secondary"
                disabled={!topicReady || planning || submitting || ollamaDown}
                onClick={handlePlanStoryboard}
              >
                {planning ? <Loader2 size={16} className="spin" /> : <Eye size={16} />}
                <span>{planning ? 'Planning storyboard…' : 'Preview storyboard'}</span>
              </button>

              <button
                type="submit"
                form="create-lesson-form"
                className="btn-primary summary-generate-btn"
                disabled={!topicReady || submitting || planning || ollamaDown}
              >
                {submitting ? <Loader2 size={16} className="spin" /> : <Play size={16} />}
                <span>{submitting ? 'Starting…' : storyboard ? 'Generate edited video' : 'Generate video'}</span>
              </button>

              {missingReason && <p className="disabled-hint">{missingReason}</p>}
            </div>
          </div>
        </aside>
      </div>

      {/* Editable Storyboard Preview */}
      {storyboard && (
        <section aria-label="Storyboard preview">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: 8, marginBottom: 16 }}>
            <h2 className="section-heading" style={{ margin: 0 }}>Storyboard preview</h2>
            <span className="helper-text">
              {storyboard.scenes.length} scenes · model: {storyboard.generated_by}
            </span>
          </div>

          {storyboard.playback_warning && (
            <div className="notice notice-err" role="alert" style={{ marginBottom: 16 }}>
              <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
              <span>{storyboard.playback_warning}</span>
            </div>
          )}

          <div className="storyboard-grid">
            {storyboard.scenes.map((sc, idx) => (
              <div key={`${sc.scene_number}-${idx}`} className="sb-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
                    <span className="badge badge-neutral tabular">Scene {sc.scene_number}</span>
                    <span className="helper-text" style={{ fontSize: 'var(--t-xs)' }}>{sc.visual_motif}</span>
                  </div>
                  <button
                    type="button"
                    className="btn-ghost-danger"
                    title="Reject scene"
                    aria-label={`Reject scene ${sc.scene_number}`}
                    disabled={storyboard.scenes.length <= 2}
                    onClick={() => rejectScene(idx)}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
                <div className="field">
                  <label htmlFor={`sb-title-${idx}`}>Title</label>
                  <input
                    id={`sb-title-${idx}`}
                    type="text"
                    className="field-input"
                    value={sc.title}
                    onChange={(e) => updateScene(idx, { title: e.target.value })}
                  />
                </div>
                <div className="field">
                  <label htmlFor={`sb-narr-${idx}`}>Narration</label>
                  <textarea
                    id={`sb-narr-${idx}`}
                    className="topic-textarea"
                    rows={5}
                    style={{ minHeight: 132 }}
                    value={sc.narration}
                    onChange={(e) => updateScene(idx, { narration: e.target.value })}
                  />
                </div>
                {sc.review_warning && (
                  <div className="notice notice-err" style={{ padding: 10 }}>
                    <AlertCircle size={15} style={{ flexShrink: 0, marginTop: 2 }} />
                    <span>{sc.review_warning}</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Example Topic Cards */}
      <section aria-label="Example topics">
        <h2 className="section-heading">Try an example topic</h2>
        <div className="example-cards">
          {SUGGESTIONS.map((item) => (
            <button
              key={item.key}
              type="button"
              className="example-card"
              onClick={() => {
                setTopic(item.topic);
                setStoryboard(null);
              }}
            >
              <span className={`badge badge-${item.key}`}>{item.subject}</span>
              <span>{item.topic}</span>
            </button>
          ))}
        </div>
      </section>

      {showCreator && (
        <CharacterCreator
          voices={voices}
          onClose={() => setShowCreator(false)}
          onCreated={(ch) => {
            setCharacters((prev) => [...prev, ch]);
            setCharacterId(ch.id);
            setShowCreator(false);
          }}
        />
      )}

      {/* Fixed bottom Generate bar on mobile (<= 640px) */}
      <div className="mobile-generate-bar">
        {missingReason && <span className="mobile-generate-hint">{missingReason}</span>}
        <button
          type="submit"
          form="create-lesson-form"
          className="btn-primary"
          style={{ width: '100%' }}
          disabled={!topicReady || submitting || planning || ollamaDown}
        >
          {submitting ? <Loader2 size={16} className="spin" /> : <Play size={16} />}
          <span>{submitting ? 'Starting…' : storyboard ? 'Generate edited video' : 'Generate video'}</span>
        </button>
      </div>
    </div>
  );
}
