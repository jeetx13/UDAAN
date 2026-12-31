import { useEffect, useState } from 'react';
import { AlertCircle, BookOpenCheck, Check, Edit3, Lock, Play, ShieldOff } from 'lucide-react';
import { api, formatDate } from '../api';
import type { LibraryEntry } from '../types';

interface LibraryViewProps {
  onUseLesson: (entry: LibraryEntry) => void;
}

export function LibraryView({ onUseLesson }: LibraryViewProps) {
  const [items, setItems] = useState<LibraryEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<LibraryEntry | null>(null);
  const [draftTitle, setDraftTitle] = useState('');
  const [draftNarrations, setDraftNarrations] = useState<string[]>([]);
  const [reviewerName, setReviewerName] = useState('');
  const [teacherPin, setTeacherPin] = useState('');
  const [newPin, setNewPin] = useState('');
  const [pinConfigured, setPinConfigured] = useState(false);
  const [pinLocked, setPinLocked] = useState(false);
  const [pinMessage, setPinMessage] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, pinSt] = await Promise.all([api.listLibrary(), api.getPinStatus()]);
      setItems(res.items);
      setPinConfigured(pinSt.pin_configured);
      setPinLocked(pinSt.locked);
      if (pinSt.locked) {
        setPinMessage(`Locked for ${pinSt.retry_after_seconds}s after repeated wrong attempts.`);
      } else {
        setPinMessage(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load reviewed library.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSetPin = async () => {
    if (newPin.trim().length < 4) {
      setError('Choose a teacher PIN of at least 4 characters (no spaces).');
      return;
    }
    setError(null);
    try {
      await api.setupTeacherPin(newPin.trim(), pinConfigured ? teacherPin.trim() : undefined);
      setPinConfigured(true);
      setPinLocked(false);
      setTeacherPin(newPin.trim());
      setNewPin('');
      setPinMessage('Teacher PIN saved locally as a salted hash.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save teacher PIN.');
    }
  };

  const startEdit = (entry: LibraryEntry) => {
    setEditing(entry);
    setDraftTitle(entry.lesson.title);
    setDraftNarrations(entry.lesson.scenes.map((s) => s.narration));
  };

  const saveEdit = async () => {
    if (!editing) return;
    if (!teacherPin.trim()) {
      setError('Enter your teacher PIN in the Teacher access card before saving edits.');
      return;
    }
    setBusyId(editing.id);
    setError(null);
    try {
      const updatedLesson = {
        ...editing.lesson,
        title: draftTitle.trim() || editing.lesson.title,
        scenes: editing.lesson.scenes.map((s, idx) => ({
          ...s,
          narration: draftNarrations[idx] ?? s.narration,
        })),
      };
      await api.editLibrary(editing.id, updatedLesson, teacherPin.trim());
      setEditing(null);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save edits.');
    } finally {
      setBusyId(null);
    }
  };

  const approve = async (id: string) => {
    if (!reviewerName.trim()) {
      setError('Enter the human teacher or owner name before approving.');
      return;
    }
    if (!teacherPin.trim()) {
      setError('Enter your teacher PIN before approving a lesson.');
      return;
    }
    setBusyId(id);
    setError(null);
    try {
      await api.approveLibrary(id, reviewerName.trim(), teacherPin.trim());
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Approval failed.');
    } finally {
      setBusyId(null);
    }
  };

  const revoke = async (id: string) => {
    setBusyId(id);
    setError(null);
    try {
      await api.revokeLibrary(id);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not revoke approval.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">Reviewed lesson library</h1>
          <p className="page-sub">
            Save, edit, and explicitly approve lessons for instant classroom reuse. Any edit automatically removes approval.
          </p>
        </div>
      </header>

      {/* Teacher Access Card */}
      <section className="card" aria-label="Teacher access">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <Lock size={18} color="var(--navy)" aria-hidden="true" />
            <h2 className="card-title">Teacher access</h2>
          </div>
          <span className={`badge ${pinLocked ? 'badge-err' : pinConfigured ? 'badge-ok' : 'badge-warn'}`}>
            {pinLocked ? 'Temporarily locked' : pinConfigured ? 'PIN configured' : 'PIN not set yet'}
          </span>
        </div>

        {!pinConfigured && (
          <div className="teacher-steps">
            <div className="teacher-step">
              <span className="teacher-step-num">1</span>
              <span>Set a local teacher PIN (stored only as a salted PBKDF2-SHA256 hash — never committed).</span>
            </div>
            <div className="teacher-step">
              <span className="teacher-step-num">2</span>
              <span>Enter your reviewer name and PIN below to edit or approve saved lessons.</span>
            </div>
            <div className="teacher-step">
              <span className="teacher-step-num">3</span>
              <span>5 wrong attempts trigger a 5-minute lockout. Any edit resets approval to draft.</span>
            </div>
          </div>
        )}

        <div className="teacher-controls" style={{ marginTop: pinConfigured ? 16 : 0 }}>
          <div className="field">
            <label htmlFor="reviewer-name">Reviewer name</label>
            <input
              id="reviewer-name"
              type="text"
              className="field-input"
              placeholder="e.g. Ms. Patel"
              value={reviewerName}
              onChange={(e) => setReviewerName(e.target.value)}
            />
          </div>

          {pinConfigured ? (
            <div className="field">
              <label htmlFor="teacher-pin">Teacher PIN</label>
              <input
                id="teacher-pin"
                type="password"
                autoComplete="off"
                className="field-input"
                placeholder="Required to edit or approve"
                value={teacherPin}
                onChange={(e) => setTeacherPin(e.target.value)}
              />
            </div>
          ) : (
            <div className="field">
              <label htmlFor="setup-pin">Create local teacher PIN</label>
              <input
                id="setup-pin"
                type="password"
                autoComplete="new-password"
                className="field-input"
                placeholder="At least 4 characters"
                value={newPin}
                onChange={(e) => setNewPin(e.target.value)}
              />
            </div>
          )}

          {!pinConfigured && (
            <button type="button" className="btn-primary" onClick={handleSetPin} disabled={newPin.trim().length < 4}>
              Save PIN
            </button>
          )}
        </div>

        {pinMessage && (
          <div className={`notice ${pinLocked ? 'notice-err' : 'notice-ok'}`} style={{ marginTop: 12 }}>
            <span>{pinMessage}</span>
          </div>
        )}
      </section>

      {error && (
        <div className="notice notice-err" role="alert">
          <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 1 }} />
          <span>{error}</span>
        </div>
      )}

      {editing && (
        <section className="card" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div>
            <h2 className="section-heading" style={{ marginBottom: 4 }}>Editing: {editing.title}</h2>
            <p className="helper-text">
              Saving edits resets this lesson to <strong>Unapproved draft</strong> until a human reviewer approves it again.
            </p>
          </div>
          <div className="field">
            <label htmlFor="edit-lib-title">Lesson title</label>
            <input
              id="edit-lib-title"
              type="text"
              className="field-input"
              value={draftTitle}
              onChange={(e) => setDraftTitle(e.target.value)}
            />
          </div>
          {editing.lesson.scenes.map((sc, idx) => (
            <div key={sc.scene_number} className="field">
              <label htmlFor={`edit-sc-${idx}`}>
                Scene {sc.scene_number}: {sc.title}
              </label>
              <textarea
                id={`edit-sc-${idx}`}
                className="topic-textarea"
                rows={2}
                style={{ minHeight: 72 }}
                value={draftNarrations[idx] ?? ''}
                onChange={(e) =>
                  setDraftNarrations((prev) => prev.map((v, i) => (i === idx ? e.target.value : v)))
                }
              />
            </div>
          ))}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
            <button
              type="button"
              className="btn-primary"
              onClick={saveEdit}
              disabled={busyId === editing.id || !teacherPin.trim()}
            >
              Save changes (removes approval)
            </button>
            <button type="button" className="btn-secondary" onClick={() => setEditing(null)}>
              Cancel
            </button>
            {!teacherPin.trim() && (
              <span className="helper-text" style={{ alignSelf: 'center' }}>
                Enter your teacher PIN above to save.
              </span>
            )}
          </div>
        </section>
      )}

      {loading ? (
        <p className="helper-text">Loading reviewed library…</p>
      ) : items.length === 0 ? (
        <div className="empty-state">
          <BookOpenCheck size={34} color="var(--teal)" aria-hidden="true" />
          <h2 className="card-title">No saved lessons yet</h2>
          <p className="helper-text" style={{ maxWidth: 440 }}>
            Open any finished video in <strong>My Videos</strong> and click <strong>Save to library</strong>. Once reviewed and approved with your teacher PIN, future lessons on the same topic reuse it instantly.
          </p>
        </div>
      ) : (
        <div className="library-rows">
          {items.map((item) => (
            <div key={item.id} className="lib-row">
              <div style={{ minWidth: 0, flex: 1 }}>
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
                  <h3 className="card-title">{item.title}</h3>
                  <span className={`badge ${item.approved ? 'badge-ok' : 'badge-warn'}`}>
                    {item.approved ? `Approved by ${item.reviewer}` : 'Unapproved draft'}
                  </span>
                </div>
                <p className="helper-text" style={{ marginTop: 4 }}>
                  Age {item.age_group} · {item.language.toUpperCase()}
                  {item.language !== 'en' ? ' (pending native speaker review)' : ''}
                  {item.approved_at ? ` · Approved ${formatDate(item.approved_at)}` : ` · Updated ${formatDate(item.updated_at)}`}
                </p>
              </div>
              <div className="lib-actions">
                <button type="button" className="btn-secondary btn-sm" onClick={() => onUseLesson(item)}>
                  <Play size={14} />
                  <span>Use lesson</span>
                </button>
                <button type="button" className="btn-secondary btn-sm" onClick={() => startEdit(item)}>
                  <Edit3 size={14} />
                  <span>Edit</span>
                </button>
                {item.approved ? (
                  <button
                    type="button"
                    className="btn-danger btn-sm"
                    onClick={() => revoke(item.id)}
                    disabled={busyId === item.id}
                  >
                    <ShieldOff size={14} />
                    <span>Revoke</span>
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn-primary btn-sm"
                    onClick={() => approve(item.id)}
                    disabled={busyId === item.id || !reviewerName.trim() || !teacherPin.trim()}
                    title={!reviewerName.trim() || !teacherPin.trim() ? 'Enter reviewer name and teacher PIN above' : undefined}
                  >
                    <Check size={14} />
                    <span>Approve</span>
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
