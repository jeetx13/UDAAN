import { useCallback, useEffect, useState } from 'react';
import { api, type CreateJobPayload } from './api';
import { CreateView } from './components/CreateView';
import { HowItWorksView } from './components/HowItWorksView';
import { JobWorkspace } from './components/JobWorkspace';
import { LibraryView } from './components/LibraryView';
import { SettingsView } from './components/SettingsView';
import { Sidebar } from './components/Sidebar';
import { VideosView } from './components/VideosView';
import type { HealthResponse, LibraryEntry, NavTab, UserPreferences, VideoJob } from './types';

const PREFS_KEY = 'edumotion_prefs_v3';
const ACTIVE_JOB_KEY = 'edumotion_active_job_v2';

const DEFAULT_PREFS: UserPreferences = {
  defaultAge: 14,
  defaultAgeGroup: '11-15',
  defaultDuration: 1,
  enableTts: true,
  voice: 'kokoro_heart',
  speed: 1.0,
  model: 'qwen3.5:4b',
  characterId: 'captain_spark',
  calmMotion: false,
  colorBlindSafe: false,
  language: 'en',
};

function loadPrefs(): UserPreferences {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (!raw) return DEFAULT_PREFS;
    const parsed = JSON.parse(raw) as Partial<UserPreferences>;
    return { ...DEFAULT_PREFS, ...parsed };
  } catch {
    return DEFAULT_PREFS;
  }
}

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('create');
  const [prefs, setPrefs] = useState<UserPreferences>(loadPrefs);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [videos, setVideos] = useState<VideoJob[]>([]);
  const [activeJob, setActiveJob] = useState<VideoJob | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  const refreshHealth = useCallback(async (modelOverride?: string) => {
    try {
      const h = await api.health(modelOverride ?? prefs.model);
      setHealth(h);
      setPrefs((prev) => {
        let changed = false;
        let next = prev;
        if (h.tts.voices.length > 0 && !h.tts.voices.some((v) => v.key === prev.voice)) {
          next = { ...next, voice: h.tts.voices[0].key };
          changed = true;
        }
        // Keep Settings model in sync with an actually installed backend model
        if (h.ollama.models.length > 0 && !h.ollama.models.includes(prev.model)) {
          const fallbackModel = h.ollama.models.includes('qwen3.5:4b') ? 'qwen3.5:4b' : h.ollama.models[0];
          next = { ...next, model: fallbackModel };
          changed = true;
        }
        if (changed) {
          try {
            localStorage.setItem(PREFS_KEY, JSON.stringify(next));
          } catch {
            // ignore
          }
        }
        return next;
      });
    } catch {
      setHealth({
        status: 'offline',
        app: 'EduMotion AI',
        offline_ready: false,
        ollama: {
          online: false,
          url: 'http://localhost:11434/api/chat',
          models: [],
          selected_model: prefs.model,
          model_available: false,
          error: 'Local backend at 127.0.0.1:8000 is not reachable.',
        },
        ffmpeg: { available: false, version: 'Unavailable' },
        tts: { available: false, engine: 'Unavailable', voices: [] },
        output_dir: 'generated/videos',
        total_videos: 0,
      });
    }
  }, [prefs.model]);

  const refreshVideos = useCallback(async () => {
    try {
      const data = await api.listVideos();
      setVideos(data.videos);
    } catch {
      // ignore transient error
    }
  }, []);

  useEffect(() => {
    refreshHealth();
    refreshVideos();
    try {
      const savedId = sessionStorage.getItem(ACTIVE_JOB_KEY);
      if (savedId) {
        api
          .getJob(savedId)
          .then((job) => {
            if (job.status === 'running') setActiveJob(job);
            else sessionStorage.removeItem(ACTIVE_JOB_KEY);
          })
          .catch(() => sessionStorage.removeItem(ACTIVE_JOB_KEY));
      }
    } catch {
      // ignore
    }
  }, [refreshHealth, refreshVideos]);

  useEffect(() => {
    try {
      if (activeJob && activeJob.status === 'running') {
        sessionStorage.setItem(ACTIVE_JOB_KEY, activeJob.id);
      } else {
        sessionStorage.removeItem(ACTIVE_JOB_KEY);
      }
    } catch {
      // ignore
    }
  }, [activeJob]);

  useEffect(() => {
    if (!activeJob || activeJob.status !== 'running') return;
    const timer = window.setInterval(async () => {
      try {
        const updated = await api.getJob(activeJob.id);
        setActiveJob(updated);
        if (updated.status !== 'running') {
          refreshVideos();
          refreshHealth();
        }
      } catch {
        // transient poll error
      }
    }, 1200);
    return () => window.clearInterval(timer);
  }, [activeJob, refreshVideos, refreshHealth]);

  const handleUpdatePrefs = (next: UserPreferences) => {
    const modelChanged = next.model !== prefs.model;
    setPrefs(next);
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
    if (modelChanged) refreshHealth(next.model);
  };

  const handleGenerate = async (params: CreateJobPayload) => {
    setSubmitting(true);
    setCreateError(null);
    try {
      const job = await api.createJob(params);
      setActiveJob(job);
      refreshVideos();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : 'Failed to start generation.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleUseLibraryLesson = async (entry: LibraryEntry) => {
    await handleGenerate({
      topic: entry.topic,
      age: entry.lesson.target_age || prefs.defaultAge,
      age_group: entry.age_group,
      duration_minutes: prefs.defaultDuration,
      enable_tts: prefs.enableTts,
      voice: prefs.voice,
      speed: prefs.speed,
      model: prefs.model,
      character_id: prefs.characterId,
      calm_motion: prefs.calmMotion,
      color_blind_safe: prefs.colorBlindSafe,
      language: entry.language,
      lesson: entry.lesson,
    });
  };

  const handleRegenerate = async (job: VideoJob) => {
    try {
      const next = await api.regenerateJob(job.id, { model: prefs.model });
      setActiveJob(next);
      refreshVideos();
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : 'Failed to regenerate video.');
    }
  };

  const handleDelete = async (jobId: string) => {
    try {
      await api.deleteJob(jobId);
      setVideos((prev) => prev.filter((v) => v.id !== jobId));
      if (activeJob?.id === jobId) setActiveJob(null);
    } catch {
      // ignore
    }
  };

  const handleSelectTab = (tab: NavTab) => {
    setActiveTab(tab);
    setActiveJob(null);
    if (tab === 'videos') refreshVideos();
    if (tab === 'settings') refreshHealth();
  };

  return (
    <div className="app-shell">
      <Sidebar
        activeTab={activeTab}
        onSelect={handleSelectTab}
        videoCount={videos.filter((v) => v.status === 'completed').length}
        health={health}
      />

      <main className="main-content">
        {activeJob ? (
          <JobWorkspace
            job={activeJob}
            onBack={() => {
              setActiveJob(null);
              refreshVideos();
            }}
            onRegenerate={handleRegenerate}
          />
        ) : activeTab === 'create' ? (
          <CreateView
            prefs={prefs}
            health={health}
            submitting={submitting}
            error={createError}
            onGenerate={handleGenerate}
          />
        ) : activeTab === 'videos' ? (
          <VideosView
            videos={videos}
            onOpen={(job) => setActiveJob(job)}
            onDelete={handleDelete}
            onCreateNew={() => handleSelectTab('create')}
          />
        ) : activeTab === 'library' ? (
          <LibraryView onUseLesson={handleUseLibraryLesson} />
        ) : activeTab === 'how-it-works' ? (
          <HowItWorksView />
        ) : (
          <SettingsView
            prefs={prefs}
            onUpdatePrefs={handleUpdatePrefs}
            health={health}
            onRefreshHealth={() => refreshHealth()}
          />
        )}
      </main>
    </div>
  );
}
