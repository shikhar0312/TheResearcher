import React, { useEffect, useState } from "react";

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
      if (event.type === "run.completed" || event.type === "run.failed") {
        source.close();
        setConnection(event.type === "run.completed" ? "Complete" : "Interrupted");
        setBusy(false);
      }
    };
    return () => source.close();
  }, [run, paused, cursor]);

  async function start(e) {
    e.preventDefault();
    const question = new FormData(e.currentTarget).get("question").trim();
    if (!question) return;
    setBusy(true);
    setError("");
    try {
      const result = await fetch("/api/runs/scripted", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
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
    <h2>Scripted research run</h2>
    <form onSubmit={start}>
      <label htmlFor="question">Research question</label>
      <textarea id="question" name="question" rows="2" required />
      <button disabled={busy}>Start scripted run</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {run && <div>
      <h3>{run.question}</h3>
      <p role="status">{connection}</p>
      <ol>{events.map(event => <li key={event.id}>{event.payload.message}</li>)}</ol>
      {busy && <button type="button" onClick={toggleStream}>{paused ? "Reconnect" : "Disconnect"}</button>}
    </div>}
  </section>;
}
