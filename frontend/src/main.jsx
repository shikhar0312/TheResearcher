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
    <main>
      <h1>TheResearcher</h1>
      <Progress />
      <section aria-label="Connection status">
        <h2>Local research API</h2>
        <p role="status">{status}</p>
        <button disabled={status === "Checking"} onClick={checkHealth}>Check connection</button>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")).render(<App />);
