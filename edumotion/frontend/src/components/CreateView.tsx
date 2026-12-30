import { useEffect, useState, type FormEvent } from 'react';
import { AlertCircle, Loader2, Play, Plus, Trash2, Volume2 } from 'lucide-react';
import { api, type CreateJobPayload } from '../api';
import type { AgeProfile, CharacterPlugin, HealthResponse, LessonPlan, UserPreferences } from '../types';
import { CharacterCreator } from './CharacterCreator';

const SUGGESTIONS = [
  { subject: 'Physics', dot: 'var(--sub-physics)', topic: 'How does electromagnetic induction work?' },
  { subject: 'Biology', dot: 'var(--sub-biology)', topic: 'How does the human heart work?' },
  { subject: 'Mathematics', dot: 'var(--sub-math)', topic: 'How do differential equations model motion?' },
  { subject: 'History', dot: 'var(--sub-history)', topic: 'How the printing press transformed European knowledge' },
  { subject: 'Computer science', dot: 'var(--sub-cs)', topic: 'How a CPU fetches, decodes, and executes an instruction' },
];

const DEFAULT_AGE_GROUPS: AgeProfile[] = [
  { id: '4-7', label: 'Ages 4–7', min_age: 4, max_age: 7, default_age: 6, speech_speed: 0.86, default_calm_motion: true, visual_hint: 'Big pictures, minimal text, slow pace' },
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
  const [language, setLanguage] = useState(prefs.language || 'en');
  const [duration, setDuration] = useState(prefs.defaultDuration);
  const [enableTts, setEnableTts] = useState(prefs.enableTts);
  const [voice, setVoice] = useState(prefs.voice);
  const [speed, setSpeed] = useState(prefs.speed || 1.0);
  const [calmMotion, setCalmMotion] = useState(prefs.calmMotion || false);
  const [colorBlindSafe, setColorBlindSafe] = useState(prefs.colorBlindSafe || false);

  const [previewingVoice, setPreviewingVoice] = useState(false);
  const [previewAudioUrl, setPreviewAudioUrl] = useState<string | null>(null);

  // Storyboard preview & edit before rendering (Phase 6)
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
    if (!topic.trim() || planning) return;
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

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (!topic.trim() || submitting) return;
    onGenerate(buildPayload(storyboard ?? undefined));
  };

  const handlePreviewVoice = async () => {
    setPreviewingVoice(true);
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

  return (
    <div className="create-wrap">
      <header className="page-header">
        <div>
          <h1 className="page-title">Create a lesson video</h1>
          <p className="page-sub">
            Choose an age group, pick your guide, preview the storyboard, and render offline.
          </p>
        </div>
      </header>

      {/* Step 1: Age group */}
      <section className="flow-step">
        <h2 className="flow-label">1. Age group</h2>
        <div className="pill-grid">
          {DEFAULT_AGE_GROUPS.map((g) => (
            <button
              key={g.id}
              type="button"
              className={`choice-tile ${ageGroup === g.id ? 'active' : ''}`}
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

      {/* Step 2: Character plug-in selector */}
      <section className="flow-step">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <h2 className="flow-label" style={{ margin: 0 }}>2. Guide character</h2>
          <button type="button" className="btn-secondary" onClick={() => setShowCreator(true)}>
            <Plus size={14} />
            <span>Create your own</span>
          </button>
        </div>
        <div className="char-strip">
          {characters.map((ch) => (
            <button
              key={ch.id}
              type="button"
              className={`char-card ${characterId === ch.id ? 'active' : ''}`}
              onClick={() => {
                setCharacterId(ch.id);
                if (ch.voice && voices.some((v) => v.key === ch.voice)) {
                  setVoice(ch.voice);
                }
              }}
            >
              <div className="char-thumb">
                <img src={ch.preview_url} alt={ch.name} width={44} height={64} />
              </div>
              <span className="char-name">{ch.name}</span>
            </button>
          ))}
          <button
            type="button"
            className={`char-card ${characterId === 'none' ? 'active' : ''}`}
            onClick={() => setCharacterId('none')}
          >
            <div className="char-thumb char-plain">Aa</div>
            <span className="char-name">Plain (no guide)</span>
          </button>
        </div>
      </section>

      {/* Step 3: Topic, optional source notes, options */}
      <div className="create-grid">
        <form className="topic-form" onSubmit={handleSubmit}>
          <div>
            <label htmlFor="topic-input" className="flow-label" style={{ display: 'block' }}>
              3. Lesson topic
            </label>
            <textarea
              id="topic-input"
              className="topic-textarea"
              value={topic}
              onChange={(e) => {
                setTopic(e.target.value);
                if (storyboard) setStoryboard(null);
              }}
              placeholder="For example: How does photosynthesis work?"
              maxLength={240}
              rows={3}
            />
          </div>

          <div>
            <button
              type="button"
              className="btn-link"
              onClick={() => setShowNotes((v) => !v)}
            >
              {showNotes ? 'Hide source notes' : 'Attach notes or textbook text (optional)'}
            </button>
            {showNotes && (
              <textarea
                id="source-notes"
                className="topic-textarea"
                style={{ marginTop: 6, minHeight: 84, fontSize: '0.875rem' }}
                placeholder="Paste verified textbook facts or class notes. The model will treat these as the primary source of facts."
                value={sourceNotes}
                onChange={(e) => setSourceNotes(e.target.value)}
                maxLength={12000}
              />
            )}
          </div>

          <div className="form-options">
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
              <input type="checkbox" checked={enableTts} onChange={(e) => setEnableTts(e.target.checked)} />
              <span>Narration</span>
            </label>

            {enableTts && (
              <div className="field field-voice">
                <label htmlFor="voice-select">Voice</label>
                <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                  <select
                    id="voice-select"
                    className="field-select"
                    value={voice}
                    onChange={(e) => setVoice(e.target.value)}
                    style={{ flex: 1 }}
                  >
                    {voices.length > 0 ? (
                      voices.map((v) => (
                        <option key={v.key} value={v.key}>
                          {v.role} ({v.key})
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
                    {previewingVoice ? <Loader2 size={14} className="spin" /> : <Volume2 size={14} />}
                  </button>
                </div>
              </div>
            )}
          </div>

          {previewAudioUrl && (
            <audio src={previewAudioUrl} controls autoPlay style={{ width: '100%', height: 34 }} />
          )}

          <div className="form-options">
            {enableTts && (
              <label className="field" style={{ minWidth: 140 }}>
                <span style={{ fontSize: 'var(--t-xs)', fontWeight: 600, color: 'var(--ink-secondary)' }}>
                  Speed ({speed.toFixed(2)}×)
                </span>
                <input
                  type="range"
                  min={0.75}
                  max={1.3}
                  step={0.05}
                  value={speed}
                  style={{ accentColor: 'var(--accent)' }}
                  onChange={(e) => setSpeed(Number(e.target.value))}
                />
              </label>
            )}
            <label className="check-inline">
              <input type="checkbox" checked={calmMotion} onChange={(e) => setCalmMotion(e.target.checked)} />
              <span>Calm motion</span>
            </label>
            <label className="check-inline">
              <input type="checkbox" checked={colorBlindSafe} onChange={(e) => setColorBlindSafe(e.target.checked)} />
              <span>Colour-blind-safe</span>
            </label>
          </div>

          {language !== 'en' && (
            <p className="setting-hint" style={{ color: 'var(--warn)' }}>
              {language === 'hi' ? 'Hindi' : 'Gujarati'} output is labelled <strong>pending native speaker review</strong>. Local shaping uses Windows Nirmala + HarfBuzz.
              {language === 'gu' ? ' Note: no offline neural Gujarati voice is bundled yet; fallback audio may be silent or English.' : ''}
            </p>
          )}

          <div className="header-actions" style={{ paddingTop: 4 }}>
            <button
              type="button"
              className="btn-secondary"
              disabled={!topic.trim() || planning || submitting}
              onClick={handlePlanStoryboard}
            >
              {planning && <Loader2 size={14} className="spin" />}
              <span>{planning ? 'Planning storyboard…' : '4. Preview storyboard'}</span>
            </button>
            <button type="submit" className="btn-primary" disabled={!topic.trim() || submitting || planning}>
              {submitting && <Loader2 size={15} className="spin" />}
              <Play size={14} />
              <span>{submitting ? 'Starting…' : storyboard ? '5. Render edited video' : 'Generate video'}</span>
            </button>
          </div>

          {(ollamaDown || error || planError) && (
            <div className="notice notice-err" role="alert" style={{ marginTop: 0 }}>
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                {error || planError || `Ollama is unavailable (${health?.ollama.error || health?.ollama.selected_model}).`}
              </div>
            </div>
          )}
        </form>

        <aside className="host-card" aria-label="Selected guide">
          <div className="host-frame">
            {activeChar ? (
              <img src={activeChar.preview_url} alt={activeChar.name} width={104} height={180} />
            ) : (
              <div style={{ color: 'var(--slate-ink-muted)', padding: '68px 12px', fontSize: 'var(--t-xs)' }}>
                Diagram-only mode
              </div>
            )}
          </div>
          <div>
            <p className="host-title">{activeChar ? activeChar.name : 'Plain visual mode'}</p>
            <p className="host-copy">
              {activeChar
                ? 'Introduces the topic, asks questions, and steps aside while dense diagrams play.'
                : 'No character shown — diagrams take the full frame.'}
            </p>
          </div>
        </aside>
      </div>

      {/* Step 4: Editable Storyboard Preview */}
      {storyboard && (
        <section className="scenes-section" aria-label="Storyboard preview">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: 8 }}>
            <h2 className="section-heading">4. Storyboard preview — edit or reject scenes before rendering</h2>
            <span className="tile-meta">
              {storyboard.scenes.length} scenes · model: {storyboard.generated_by}
            </span>
          </div>
          {storyboard.playback_warning && (
            <div className="notice notice-err" role="alert" style={{ marginBottom: 14 }}>
              <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
              <div>{storyboard.playback_warning}</div>
            </div>
          )}
          <div className="storyboard-list">
            {storyboard.scenes.map((sc, idx) => (
              <div key={`${sc.scene_number}-${idx}`} className="sb-card">
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <strong style={{ fontFamily: 'var(--font-display)' }}>
                    Scene {sc.scene_number} · {sc.visual_motif}
                  </strong>
                  <button
                    type="button"
                    className="btn-ghost-danger"
                    title="Reject scene"
                    aria-label={`Reject scene ${sc.scene_number}`}
                    disabled={storyboard.scenes.length <= 2}
                    onClick={() => rejectScene(idx)}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
                <input
                  type="text"
                  className="field-input"
                  value={sc.title}
                  aria-label={`Scene ${sc.scene_number} title`}
                  onChange={(e) => updateScene(idx, { title: e.target.value })}
                />
                <textarea
                  className="topic-textarea"
                  rows={2}
                  style={{ minHeight: 64, fontSize: '0.875rem' }}
                  aria-label={`Scene ${sc.scene_number} narration`}
                  value={sc.narration}
                  onChange={(e) => updateScene(idx, { narration: e.target.value })}
                />
                {sc.review_warning && (
                  <p className="setting-hint" style={{ color: 'var(--err)' }}>
                    Review warning: {sc.review_warning}
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="suggestions" aria-label="Example topics">
        <h2 className="section-heading">Example topics</h2>
        <div className="suggestion-grid">
          {SUGGESTIONS.map((item) => (
            <button
              key={item.subject}
              type="button"
              className="suggestion-row"
              onClick={() => {
                setTopic(item.topic);
                setStoryboard(null);
              }}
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
    </div>
  );
}
