import { useEffect, useState } from 'react';
import { AlertCircle, Check, Edit3, Play, ShieldOff } from 'lucide-react';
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
  const [pinConfigured, setPinConfigured] = useState<boolean>(false);
  const [pinMessage, setPinMessage] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const [res, pinSt] = await Promise.all([api.listLibrary(), api.getPinStatus()]);
      setItems(res.items);
      setPinConfigured(pinSt.pin_configured);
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

  const handleSetPin = async () => {
    if (newPin.trim().length < 4) {
      setError('Choose a teacher PIN of at least 4 characters (no spaces).');
      return;
    }
    setError(null);
    try {
      await api.setupTeacherPin(newPin.trim(), pinConfigured ? teacherPin.trim() : undefined);
      setPinConfigured(true);
      setTeacherPin(newPin.trim());
      setNewPin('');
      setPinMessage('Teacher PIN saved locally (salted hash only).');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save teacher PIN.');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const startEdit = (entry: LibraryEntry) => {
    setEditing(entry);
    setDraftTitle(entry.lesson.title);
    setDraftNarrations(entry.lesson.scenes.map((s) => s.narration));
  };

  const saveEdit = async () => {
    if (!editing) return;
    if (!teacherPin.trim()) {
      setError('Enter the teacher PIN before saving library edits.');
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
      setError('Enter the teacher PIN before approving a lesson.');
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
    <div>
      <header className="page-header">
        <div>
          <h1 className="page-title">Reviewed lesson library</h1>
          <p className="page-sub">
            Teachers or owners can edit and explicitly approve lessons for instant reuse. Any edit automatically removes approval.
          </p>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'flex-end' }}>
          <div className="field" style={{ minWidth: 190 }}>
            <label htmlFor="reviewer-name">Reviewer name (for approval)</label>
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
            <div className="field" style={{ minWidth: 150 }}>
              <label htmlFor="teacher-pin">Teacher PIN</label>
              <input
                id="teacher-pin"
                type="password"
                autoComplete="off"
                className="field-input"
                placeholder="Required to edit/approve"
                value={teacherPin}
                onChange={(e) => setTeacherPin(e.target.value)}
              />
            </div>
          ) : (
            <div style={{ display: 'flex', gap: 6, alignItems: 'flex-end' }}>
              <div className="field" style={{ minWidth: 150 }}>
                <label htmlFor="setup-pin">Set local teacher PIN</label>
                <input
                  id="setup-pin"
                  type="password"
                  autoComplete="new-password"
                  className="field-input"
                  placeholder="4+ characters"
                  value={newPin}
                  onChange={(e) => setNewPin(e.target.value)}
                />
              </div>
              <button type="button" className="btn-secondary" onClick={handleSetPin}>
                Save PIN
              </button>
            </div>
          )}
        </div>
      </header>
      {pinMessage && (
        <p className="setting-hint" style={{ marginBottom: 12 }}>
          {pinMessage}
        </p>
      )}

      {error && (
        <div className="notice notice-err" role="alert" style={{ marginBottom: 16 }}>
          <AlertCircle size={15} style={{ flexShrink: 0, marginTop: 2 }} />
          <span>{error}</span>
        </div>
      )}

      {editing && (
        <section className="progress-panel" style={{ marginBottom: 24 }}>
          <h2 className="section-heading">Editing: {editing.title}</h2>
          <p className="setting-hint" style={{ marginBottom: 12 }}>
            Saving edits resets this lesson to <strong>Unapproved draft</strong> until a human reviewer approves it again.
          </p>
          <div className="field" style={{ marginBottom: 12 }}>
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
            <div key={sc.scene_number} className="field" style={{ marginBottom: 10 }}>
              <label htmlFor={`edit-sc-${idx}`}>
                Scene {sc.scene_number}: {sc.title}
              </label>
              <textarea
                id={`edit-sc-${idx}`}
                className="topic-textarea"
                rows={2}
                style={{ minHeight: 68 }}
                value={draftNarrations[idx] ?? ''}
                onChange={(e) =>
                  setDraftNarrations((prev) => prev.map((v, i) => (i === idx ? e.target.value : v)))
                }
              />
            </div>
          ))}
          <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
            <button type="button" className="btn-primary" onClick={saveEdit} disabled={busyId === editing.id}>
              Save changes (removes approval)
            </button>
            <button type="button" className="btn-secondary" onClick={() => setEditing(null)}>
              Cancel
            </button>
          </div>
        </section>
      )}

      {loading ? (
        <p className="setting-hint">Loading reviewed library…</p>
      ) : items.length === 0 ? (
        <div className="empty-state">
          <p style={{ margin: '0 0 6px', fontWeight: 600 }}>No saved lessons yet</p>
          <p style={{ margin: 0, fontSize: 'var(--t-sm)', color: 'var(--ink-secondary)' }}>
            Open any finished video and click “Save to library” to review, edit, or approve it here.
          </p>
        </div>
      ) : (
        <div className="library-rows">
          {items.map((item) => (
            <div key={item.id} className="lib-row">
              <div style={{ minWidth: 0, flex: 1 }}>
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8 }}>
                  <h3 className="tile-title" style={{ margin: 0 }}>{item.title}</h3>
                  <span className={`lib-badge ${item.approved ? 'ok' : 'warn'}`}>
                    {item.approved ? `Approved by ${item.reviewer}` : 'Unapproved draft'}
                  </span>
                </div>
                <p className="tile-meta" style={{ marginTop: 4 }}>
                  Age {item.age_group}, {item.language.toUpperCase()}
                  {item.language !== 'en' ? ' (pending native speaker review)' : ''}
                  {item.approved_at ? `, approved ${formatDate(item.approved_at)}` : `, updated ${formatDate(item.updated_at)}`}
                </p>
              </div>
              <div className="lib-actions">
                <button type="button" className="btn-secondary" onClick={() => onUseLesson(item)}>
                  <Play size={14} />
                  <span>Use lesson</span>
                </button>
                <button type="button" className="btn-secondary" onClick={() => startEdit(item)}>
                  <Edit3 size={14} />
                  <span>Edit</span>
                </button>
                {item.approved ? (
                  <button
                    type="button"
                    className="btn-secondary"
                    onClick={() => revoke(item.id)}
                    disabled={busyId === item.id}
                  >
                    <ShieldOff size={14} />
                    <span>Revoke</span>
                  </button>
                ) : (
                  <button
                    type="button"
                    className="btn-primary"
                    onClick={() => approve(item.id)}
                    disabled={busyId === item.id}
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
