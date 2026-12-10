import React, { useEffect, useState } from "react";

import Report from "./Report.jsx";

const stages = [
  { id: "planner", name: "Plan", detail: "Break the question into smaller ones." },
  { id: "researcher", name: "Research", detail: "Collect relevant passages." },
  { id: "critic", name: "Review", detail: "Check claims against the evidence." },
  { id: "writer", name: "Write", detail: "Assemble the cited findings." },
];

export default function Progress() {
  const [run, setRun] = useState(null);
  const [events, setEvents] = useState([]);
  const [connection, setConnection] = useState("");
  const [busy, setBusy] = useState(false);
  const [paused, setPaused] = useState(false);
  const [error, setError] = useState("");
  const [cursor, setCursor] = useState(0);

  useEffect(() => {
    if (!run || paused) return;
    const source = new EventSource(`/api/runs/${run.id}/events?after=${cursor}`);
    source.onopen = () => setConnection("Receiving progress");
    source.onerror = () => setConnection("Reconnecting…");
    source.onmessage = ({ data }) => {
      const event = JSON.parse(data);
      setEvents(prior => prior.some(item => item.id === event.id) ? prior : [...prior, event]);
      if (["run.completed", "run.partial", "run.failed"].includes(event.type)) {
        source.close();
        setConnection({"run.completed": "Complete", "run.partial": "Partial report", "run.failed": "Interrupted"}[event.type]);
        setBusy(false);
      }
    };
    return () => source.close();
  }, [run, paused, cursor]);

  async function start(endpoint, question) {
    setBusy(true);
    setError("");
    try {
      const result = await fetch(endpoint, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: question ? JSON.stringify({ question }) : undefined,
      });
      if (result.status === 429 || result.status === 503) {
        const { detail } = await result.json();
        setError(result.status === 503 && endpoint === "/api/runs/live"
          ? "Live research is unavailable. Check that RESEARCH_LIVE_ENABLED=true and the provider settings are filled in."
          : detail);
        setBusy(false);
        return;
      }
      if (!result.ok) throw new Error();
      const next = await result.json();
      setEvents([]);
      setCursor(0);
      setPaused(false);
      setConnection("Connecting…");
      setRun(next);
    } catch {
      setError("Could not start the run. Check the API connection and try again.");
      setBusy(false);
    }
  }

  function toggleStream() {
    setCursor(events.at(-1)?.id ?? 0);
    setConnection(paused ? "Connecting…" : "Disconnected");
    setPaused(!paused);
  }

  const finalEvent = events.at(-1);
  const scriptedComplete = run?.status === "scripted" && finalEvent?.type === "run.completed";
  const finishedStages = new Set(events.map(event => event.stage));
  const nextStage = stages.find(stage => !finishedStages.has(stage.id));

  return (
    <div className="research-grid">
      <div className="research-main">
        <section className="panel composer" aria-labelledby="question-title">
          <h2 id="question-title">Start a research run</h2>
          <form onSubmit={event => {
            event.preventDefault();
            const question = new FormData(event.currentTarget).get("question").trim();
            if (question) start(event.nativeEvent.submitter?.value === "scripted" ? "/api/runs/scripted" : "/api/runs/live", question);
          }}>
            <label htmlFor="question">Research question</label>
            <textarea id="question" name="question" rows="3" required
              placeholder="e.g. Why is Pluto classified as a dwarf planet?" />
            <div className="composer-actions">
              <button type="submit" className="button button-primary" disabled={busy}>
                Research question <span aria-hidden="true">→</span>
              </button>
              <button type="submit" value="scripted" className="button button-outline" disabled={busy}>
                Preview progress
              </button>
            </div>
          </form>
          {error && <p className="error-message" role="alert">{error}</p>}
        </section>

        <section className="panel sample" aria-labelledby="sample-title">
          <span className="sample-icon" aria-hidden="true">❖</span>
          <div>
            <h2 id="sample-title">Library research sample</h2>
            <p>See how a fictional library’s evening-hours pilot becomes a report with clickable citations.</p>
          </div>
          <button className="button button-outline" disabled={busy}
            onClick={() => start("/api/runs/sample")}>
            Run library sample <span aria-hidden="true">↗</span>
          </button>
        </section>

        {run && <section className="panel run-panel" aria-labelledby="run-title">
          <div className="run-heading">
            <h2 id="run-title">{run.question}</h2>
            <p className="run-status" data-status={connection} role="status">{connection}</p>
          </div>
          {events.length > 0 && <ol className="event-list">
            {events.map(event => <li key={event.id}>{event.payload.message}</li>)}
          </ol>}
          {scriptedComplete && <p className="preview-note">Preview complete. Use Research question to get a cited answer.</p>}
          {finalEvent?.payload.report && <Report report={finalEvent.payload.report} />}
          {busy && <button className="button button-outline" type="button" onClick={toggleStream}>
            {paused ? "Reconnect" : "Disconnect"}
          </button>}
        </section>}
      </div>

      <aside className="panel pipeline" aria-labelledby="pipeline-title">
        <h2 id="pipeline-title">Research stages</h2>
        <ol className="stages">
          {stages.map((stage, index) => {
            const done = finishedStages.has(stage.id);
            const current = busy && !paused && run && nextStage?.id === stage.id;
            return <li key={stage.id} data-state={done ? "complete" : current ? "active" : "pending"}
              aria-current={current ? "step" : undefined}>
              <span className="stage-marker" aria-hidden="true">{done ? "✓" : index + 1}</span>
              <div>
                <h3>{stage.name}{done && <span className="sr-only">, completed</span>}</h3>
                <p>{stage.detail}</p>
              </div>
            </li>;
          })}
        </ol>
      </aside>
    </div>
  );
}
