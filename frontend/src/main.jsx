import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import Progress from "./Progress.jsx";
import "./style.css";

function App() {
  const [status, setStatus] = useState("Checking");

  async function checkHealth() {
    setStatus("Checking");
    try {
      const response = await fetch("/api/health", {
        cache: "no-store",
        signal: AbortSignal.timeout(5000),
      });
      const healthy = response.ok && (await response.json()).status === "ok";
      setStatus(healthy ? "Connected" : "Unavailable");
    } catch {
      setStatus("Unavailable");
    }
  }

  useEffect(() => { void checkHealth(); }, []);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/">
          <span className="brand-mark" aria-hidden="true">✳</span>
          <span>TheResearcher</span>
        </a>

        <nav aria-label="Workspace">
          <a className="workspace-link" href="#workspace">
            <span aria-hidden="true">▤</span> Research workspace
          </a>
        </nav>

        <section className="connection" aria-label="Connection status">
          <div className="connection-label">
            <span className="status-dot" data-status={status} aria-hidden="true" />
            <span>Local API</span>
            <span role="status">{status}</span>
          </div>
          <button className="connection-button" disabled={status === "Checking"} onClick={checkHealth}>
            Check connection <span aria-hidden="true">↻</span>
          </button>
        </section>
      </aside>

      <main id="workspace" className="workspace">
        <header className="workspace-heading">
          <h1>Research workspace</h1>
          <p>Follow a question from the research plan to the passages behind each finding.</p>
        </header>
        <Progress />
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
