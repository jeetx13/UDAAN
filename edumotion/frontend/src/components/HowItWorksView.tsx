export function HowItWorksView() {
  const steps = [
    {
      num: '1',
      title: 'Choose age group, guide, and topic',
      desc: 'Select an age band (4–7, 8–10, 11–15, or 16+), pick Captain Spark, Pip Lantern, a custom guide, or plain mode, and enter any topic — optionally attaching textbook or class notes as the primary source.',
    },
    {
      num: '2',
      title: 'Staged planning & exact math checking',
      desc: 'Ollama runs qwen3.5:4b locally by default (selectable with gemma4:e2b-it-qat in Settings) to draft objectives, facts, script, storyboard, and quiz. A deterministic Python Fraction validator checks equations, word/digit fraction comparisons, sums, equivalences, and probability quizzes — rewriting once on errors and blocking export if an error remains.',
    },
    {
      num: '3',
      title: 'Offline neural narration with prosody',
      desc: 'Narration is tagged sentence by sentence and normalized for math/units before synthesis with Kokoro ONNX (primary English neural TTS), Piper ONNX (English fallback plus offline Hindi & Gujarati), or Windows SAPI5 via pyttsx3 as a final fallback.',
    },
    {
      num: '4',
      title: '30 FPS animation, Indic shaping & FFmpeg export',
      desc: 'Pillow renders subject-aware 2D/2.5D scenes at 30 FPS with sentence-timed captions, calm-motion and colour-blind-safe options, optional data-only Manim templates for maths/physics, and HarfBuzz shaping (Nirmala.ttc) for Hindi and Gujarati. FFmpeg exports a 1280×720 H.264/AAC MP4.',
    },
    {
      num: '5',
      title: 'Automated QA & teacher-PIN review',
      desc: 'FFprobe and audio checks confirm valid streams, loudness, and no blank frames before saving a contact sheet. Teachers can save any lesson into the Reviewed Library and approve or edit it behind a local salted-hash teacher PIN.',
    },
  ];

  return (
    <div className="page-container">
      <header className="page-header">
        <div>
          <h1 className="page-title">How it works</h1>
          <p className="page-sub">
            Every step runs locally on your computer after initial setup — zero cloud APIs or online rendering required.
          </p>
        </div>
      </header>

      <div className="timeline" aria-label="Five-step video generation pipeline">
        {steps.map((s) => (
          <article key={s.num} className="timeline-step card">
            <span className="timeline-node" aria-hidden="true">{s.num}</span>
            <h2 className="card-title">{s.title}</h2>
            <p style={{ margin: 0 }}>{s.desc}</p>
          </article>
        ))}
      </div>

      <section className="card host-banner">
        <img
          src="/captain_spark/point.png"
          alt="Captain Spark"
          width={68}
          height={102}
          style={{ objectFit: 'contain', flexShrink: 0 }}
        />
        <div>
          <h2 className="section-heading" style={{ marginBottom: 6 }}>About Captain Spark</h2>
          <p style={{ margin: 0 }}>
            Captain Spark is the recurring classroom guide from the original EduMotion pizza-fractions lesson.
            He introduces topics, asks prediction prompts, recaps key points, and presents quizzes — while automatically stepping aside during full-frame diagrams such as heart cutaways or circuits.
          </p>
        </div>
      </section>
    </div>
  );
}
