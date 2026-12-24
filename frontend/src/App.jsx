import './index.css';

function App() {
  return (
    <main className="page-shell">
      <section className="welcome-card" aria-labelledby="page-title">
        <div className="eyebrow">Recruitment, thoughtfully connected</div>
        <h1 id="page-title">Recruitment Automation System</h1>
        <p className="intro">
          A shared workspace for the team building a clearer, more consistent hiring journey.
        </p>
        <div className="status-row">
          <span className="status-dot" aria-hidden="true" />
          <span>Backend connection status</span>
          <span className="status-placeholder">Not checked yet</span>
        </div>
        <p className="hint">The application foundation is ready. Team features will appear here as they are built.</p>
      </section>
    </main>
  );
}

export default App;
