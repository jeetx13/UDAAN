import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import { CreateView } from './components/CreateView';
import { HowItWorksView } from './components/HowItWorksView';
import { JobWorkspace } from './components/JobWorkspace';
import { SettingsView } from './components/SettingsView';
import { Sidebar } from './components/Sidebar';
import { VideosView } from './components/VideosView';
import type { HealthResponse, NavTab, UserPreferences, VideoJob } from './types';

const PREFS_KEY = 'edumotion_prefs_v1';

const DEFAULT_PREFS: UserPreferences = {
  defaultAge: 14,
  defaultDuration: 1,
  enableTts: true,
  voice: 'zira',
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
      voice: parsed.voice === 'david' ? 'david' : 'zira',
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
    } catch {
      setHealth({
        status: 'offline',
        app: 'EduMotion AI',
        ollama: {
          online: false,
          url: 'http://localhost:11434/api/chat',
          models: [],
          selected_model: 'gemma4:e2b-it-qat',
          model_available: false,
          error: 'Backend server at 127.0.0.1:8000 is not reachable.',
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
  }, [refreshHealth, refreshVideos]);

  // Poll active running job every 1.2s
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
        // transient poll hiccup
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
    voice: 'zira' | 'david';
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
      if (activeJob?.id === jobId) {
        setActiveJob(null);
      }
    } catch {
      // ignore
    }
  };

  const handleSelectTab = (tab: NavTab) => {
    setActiveTab(tab);
    if (tab === 'create') {
      setActiveJob(null);
    }
    if (tab === 'videos') {
      setActiveJob(null);
      refreshVideos();
    }
    if (tab === 'settings') {
      refreshHealth();
    }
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
