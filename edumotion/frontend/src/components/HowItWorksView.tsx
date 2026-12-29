import { CheckCircle2, Cpu, Film, Layers, Mic, Sparkles, Wand2 } from 'lucide-react';

const STEPS = [
  {
    icon: Sparkles,
    title: '1. Topic Prompt',
    desc: 'Enter any educational subject, learner age, and target duration. No hardcoded topic templates.',
    color: '#6366f1',
  },
  {
    icon: Cpu,
    title: '2. Local AI Planning',
    desc: 'Calls Ollama at localhost:11434 with gemma4:e2b-it-qat to generate validated JSON: objectives, concepts, scenes, narration, recap, and quiz.',
    color: '#22d3ee',
  },
  {
    icon: Mic,
    title: '3. Local Voiceover',
    desc: 'Optional Windows SAPI5 narration via pyttsx3 running in an isolated subprocess per scene (David or Zira voices), or honest Silent Mode.',
    color: '#10b981',
  },
  {
    icon: Layers,
    title: '4. Procedural 2D/2.5D Motion',
    desc: 'Generates subject-matched color palettes and 12 distinct animated visual motifs (orbits, waves, networks, cycles, timelines, prisms, code, cells, quiz cards) with Ken Burns camera drift.',
    color: '#a78bfa',
  },
  {
    icon: Film,
    title: '5. FFmpeg MP4 Export',
    desc: 'Pipes raw RGB frames straight into FFmpeg 9.1 to assemble H.264/AAC 1280×720 MP4 files stored safely in generated/videos/.',
    color: '#f59e0b',
  },
];

export function HowItWorksView() {
  return (
    <div className="view-fade">
      <div className="page-header">
        <div>
          <h1 className="page-title">How It Works</h1>
          <p className="page-subtitle">
            Every step runs locally on your laptop — zero cloud APIs, zero external uploads.
          </p>
        </div>
      </div>

      <div className="scenes-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))', marginTop: 0 }}>
        {STEPS.map((st) => {
          const Icon = st.icon;
          return (
            <div key={st.title} className="panel" style={{ padding: 22 }}>
              <div
                style={{
                  width: 44,
                  height: 44,
                  borderRadius: 13,
                  background: `${st.color}1e`,
                  border: `1px solid ${st.color}4d`,
                  display: 'grid',
                  placeItems: 'center',
                  color: st.color,
                  marginBottom: 14,
                }}
              >
                <Icon size={20} />
              </div>
              <h3 style={{ fontFamily: 'var(--font-display)', fontSize: '1.08rem', margin: '0 0 8px' }}>
                {st.title}
              </h3>
              <p style={{ fontSize: '0.88rem', lineHeight: 1.58, color: 'var(--text-secondary)', margin: 0 }}>
                {st.desc}
              </p>
            </div>
          );
        })}
      </div>

      <div className="panel" style={{ marginTop: 24 }}>
        <div className="section-label">
          <Wand2 size={13} /> Transparent MVP Capability Status
        </div>
        <div style={{ display: 'grid', gap: 10 }}>
          {[
            ['Real local LLM lesson & scene planning', 'Implemented (Ollama gemma4:e2b-it-qat)'],
            ['Strict JSON validation & error handling', 'Implemented (auto-defaults optional fields)'],
            ['Local voiceover narration', 'Implemented (pyttsx3 SAPI5: Zira & David, optional toggle)'],
            ['Scene animation & MP4 export', 'Implemented (Pillow procedural 2D/2.5D motion engine + FFmpeg 9.1 H.264/AAC)'],
            ['Diffusion/AI-generated raster artwork per scene', 'Not used in MVP — procedural animated motion graphics used so generation runs fast on 6GB VRAM'],
            ['Existing Captain Spark renderer & video', 'Preserved untouched in project root and videos/'],
          ].map(([feature, status]) => (
            <div
              key={feature}
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                justifyContent: 'space-between',
                gap: 8,
                padding: '10px 14px',
                borderRadius: 10,
                background: 'rgba(255,255,255,0.025)',
                border: '1px solid var(--border)',
                fontSize: '0.86rem',
              }}
            >
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, fontWeight: 500 }}>
                <CheckCircle2 size={14} color="#22d3ee" /> {feature}
              </span>
              <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--text-secondary)' }}>
                {status}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
