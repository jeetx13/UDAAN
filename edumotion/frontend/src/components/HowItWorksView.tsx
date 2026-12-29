export function HowItWorksView() {
  const steps = [
    {
      index: '01',
      name: 'Topic brief',
      desc: 'You supply a topic, age, and target length. No script, JSON, or scene prompts required.',
    },
    {
      index: '02',
      name: 'Lesson and accuracy review',
      desc: 'Local Gemma through Ollama plans the story arc, objectives, misconception check, scene list, and spoken script. A validation pass checks structure, math/LaTeX cleanup, and caveats.',
    },
    {
      index: '03',
      name: 'Offline voiceover',
      desc: 'Equations and symbols are rewritten into natural spoken phrasing before local neural TTS (Piper, with Windows SAPI5 fallback) renders WAV audio per scene. Loudness is normalized and trimmed with FFmpeg.',
    },
    {
      index: '04',
      name: 'Procedural animation',
      desc: 'A topic-aware visual director selects subject palettes, framing, layered depth, camera drift, and custom diagrams (physics fields, heart/cell cutaways, continuous vs. discrete graphs, equations, timelines, code execution). All frames are drawn procedurally on your machine.',
    },
    {
      index: '05',
      name: 'MP4 export and QA',
      desc: 'FFmpeg encodes 1280×720 H.264/AAC MP4 files in generated/videos/, writes a scene contact sheet, and verifies streams, volume levels, and blank-frame checks before marking a film complete.',
    },
  ];

  return (
    <div>
      <header className="view-header">
        <div>
          <h1 className="view-title">How It Works</h1>
          <p className="view-sub">
            The entire topic-to-video pipeline runs locally after setup. No cloud LLM, online TTS, or remote font CDN is used.
          </p>
        </div>
      </header>

      <div className="workflow-list">
        {steps.map((s) => (
          <div key={s.index} className="workflow-step">
            <span className="workflow-index">{s.index}</span>
            <span className="workflow-name">{s.name}</span>
            <p className="workflow-desc">{s.desc}</p>
          </div>
        ))}
      </div>

      <section style={{ marginTop: 40 }}>
        <h2 className="kicker">Visual transparency</h2>
        <p style={{ fontSize: 'var(--t-sm)', lineHeight: 1.6, color: 'var(--ink-secondary)', maxWidth: '66ch', margin: 0 }}>
          EduMotion AI does not run heavy diffusion video models on a 6 GB laptop GPU. Scene visuals
          are drawn deterministically in Python with layered shading, lighting, and camera motion so
          renders stay fast, readable, and offline. Automated QA catches technical defects (streams,
          clipping, black frames); scientific accuracy and pronunciation nuance still benefit from
          human review.
        </p>
      </section>
    </div>
  );
}
