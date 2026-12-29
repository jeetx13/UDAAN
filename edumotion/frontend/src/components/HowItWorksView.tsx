export function HowItWorksView() {
  const steps = [
    {
      num: '1',
      title: 'Enter a topic',
      desc: 'Type any subject, choose the learner age and target length, and optionally pick a local narrator voice.',
    },
    {
      num: '2',
      title: 'Plan the lesson and check accuracy',
      desc: 'Ollama runs Gemma locally to draft the explanation, scene plan, recap, and quiz. A deterministic Python validator checks simple equations, probabilities, and quiz answer keys.',
    },
    {
      num: '3',
      title: 'Generate narration',
      desc: 'Mathematical symbols and units are converted into spoken language before Piper neural voices (or Windows SAPI5 as a fallback) synthesize audio for each scene.',
    },
    {
      num: '4',
      title: 'Animate visuals and assemble MP4',
      desc: 'Python draws subject-appropriate 2D/2.5D diagrams with camera motion and captions, then FFmpeg encodes a 1280×720 H.264/AAC video in generated/videos/.',
    },
    {
      num: '5',
      title: 'Verify and watch',
      desc: 'Automated checks confirm valid streams, volume levels, and no blank frames before saving a contact sheet and opening the video player.',
    },
  ];

  return (
    <div>
      <header className="page-header">
        <div>
          <h1 className="page-title">How it works</h1>
          <p className="page-sub">
            Every step runs on your computer after initial setup. No cloud services are required.
          </p>
        </div>
      </header>

      <div className="pipeline-strip" aria-hidden="true">
        {['Topic', 'Script & check', 'Voice', 'Frames & MP4', 'Verify'].map((label, i, arr) => (
          <span key={label} style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            <span className="pipeline-node">
              <b>{i + 1}</b>
              <span>{label}</span>
            </span>
            {i < arr.length - 1 && <span className="pipeline-sep">›</span>}
          </span>
        ))}
      </div>

      <div className="steps-list">
        {steps.map((s) => (
          <div key={s.num} className="step-item">
            <span className="step-num">{s.num}</span>
            <div>
              <h2 className="step-title">{s.title}</h2>
              <p className="step-desc">{s.desc}</p>
            </div>
          </div>
        ))}
      </div>

      <section className="host-note">
        <img
          src="/captain_spark/point.png"
          alt="Captain Spark"
          width={58}
          height={90}
          style={{ objectFit: 'contain', flexShrink: 0 }}
        />
        <div>
          <h2 className="section-heading" style={{ marginBottom: 4 }}>About Captain Spark</h2>
          <p className="step-desc">
            Captain Spark is the recurring guide from the original EduMotion pizza-fractions lesson.
            He introduces topics, pauses for predictions, recaps key points, and presents the quiz,
            while stepping aside for full-frame diagrams such as heart cutaways or circuits.
          </p>
        </div>
      </section>
    </div>
  );
}
