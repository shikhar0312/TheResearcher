import React, { useEffect, useState } from "react";

import Report from "./Report.jsx";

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
      if (result.status === 429) {
        setError((await result.json()).detail);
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

  return <section>
    <h2>Cited research sample</h2>
    <p>Explore a fictional library’s evening-hours pilot using three local source passages.</p>
    <button disabled={busy} onClick={() => start("/api/runs/sample")}>Run library sample</button>
    <h2>Scripted research run</h2>
    <form onSubmit={e => {
      e.preventDefault();
      const question = new FormData(e.currentTarget).get("question").trim();
      if (question) start("/api/runs/scripted", question);
    }}>
      <label htmlFor="question">Research question</label>
      <textarea id="question" name="question" rows="2" required />
      <button disabled={busy}>Start scripted run</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {run && <div>
      <h3>{run.question}</h3>
      <p role="status">{connection}</p>
      <ol>{events.map(event => <li key={event.id}>{event.payload.message}</li>)}</ol>
      {events.at(-1)?.payload.report && <Report report={events.at(-1).payload.report} />}
      {busy && <button type="button" onClick={toggleStream}>{paused ? "Reconnect" : "Disconnect"}</button>}
    </div>}
  </section>;
}
