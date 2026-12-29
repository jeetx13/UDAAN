import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import { CreateView } from './components/CreateView';
import { HowItWorksView } from './components/HowItWorksView';
import { JobWorkspace } from './components/JobWorkspace';
import { SettingsView } from './components/SettingsView';
import { Sidebar } from './components/Sidebar';
import { VideosView } from './components/VideosView';
import type { HealthResponse, NavTab, UserPreferences, VideoJob } from './types';

const PREFS_KEY = 'edumotion_prefs_v2';
const ACTIVE_JOB_KEY = 'edumotion_active_job_v2';

const DEFAULT_PREFS: UserPreferences = {
  defaultAge: 14,
  defaultDuration: 1,
  enableTts: true,
  voice: 'lessac',
};

function loadPrefs(): UserPreferences {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    if (!raw) return DEFAULT_PREFS;
    const parsed = JSON.parse(raw) as Partial<UserPreferences>;
    return {
      defaultAge: Number(parsed.defaultAge) || DEFAULT_PREFS.defaultAge,
      defaultDuration: Number(parsed.defaultDuration) || DEFAULT_PREFS.defaultDuration,
      enableTts: typeof parsed.enableTts === 'boolean' ? parsed.enableTts : DEFAULT_PREFS.enableTts,
      voice: typeof parsed.voice === 'string' && parsed.voice ? parsed.voice : DEFAULT_PREFS.voice,
    };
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

  const refreshHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth(h);
      // If stored default voice isn't installed, quietly select first available local voice
      if (h.tts.voices.length > 0) {
        setPrefs((prev) => {
          if (h.tts.voices.some((v) => v.key === prev.voice)) return prev;
          const next = { ...prev, voice: h.tts.voices[0].key };
          try {
            localStorage.setItem(PREFS_KEY, JSON.stringify(next));
          } catch {
            // ignore
          }
          return next;
        });
      }
    } catch {
      setHealth({
        status: 'offline',
        app: 'EduMotion AI',
        offline_ready: false,
        ollama: {
          online: false,
          url: 'http://localhost:11434/api/chat',
          models: [],
          selected_model: 'gemma4:e2b-it-qat',
          model_available: false,
          error: 'Local backend at 127.0.0.1:8000 is not reachable.',
        },
        ffmpeg: { available: false, version: 'Unavailable' },
        tts: { available: false, engine: 'Unavailable', voices: [] },
        output_dir: 'generated/videos',
        total_videos: 0,
      });
    }
  }, []);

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
    // Recover an in-flight job after tab reload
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

  // Persist active running job id for reload recovery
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

  // Poll active running job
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
    setPrefs(next);
    try {
      localStorage.setItem(PREFS_KEY, JSON.stringify(next));
    } catch {
      // ignore
    }
  };

  const handleGenerate = async (params: {
    topic: string;
    age: number;
    duration_minutes: number;
    enable_tts: boolean;
    voice: string;
  }) => {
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

  const handleRegenerate = async (job: VideoJob) => {
    try {
      const next = await api.regenerateJob(job.id);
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
    <div className="studio-shell">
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
        ) : activeTab === 'how-it-works' ? (
          <HowItWorksView />
        ) : (
          <SettingsView
            prefs={prefs}
            onUpdatePrefs={handleUpdatePrefs}
            health={health}
            onRefreshHealth={refreshHealth}
          />
        )}
      </main>
    </div>
  );
}
