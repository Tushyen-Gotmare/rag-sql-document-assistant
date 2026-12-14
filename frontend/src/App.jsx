import React, { useEffect, useState } from "react";
import { api } from "./api.js";

export default function App() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [backendOk, setBackendOk] = useState(null);
  const [chunks, setChunks] = useState(0);
  const [indexing, setIndexing] = useState(false);
  const [indexMsg, setIndexMsg] = useState("");

  const refreshStatus = async () => {
    try {
      await api.health();
      setBackendOk(true);
    } catch {
      setBackendOk(false);
    }
    try {
      const c = await api.count();
      setChunks(c.chunks ?? 0);
    } catch {
      /* ignore */
    }
  };

  useEffect(() => {
    refreshStatus();
  }, []);

  const send = async () => {
    const q = input.trim();
    if (!q || loading) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: q }]);
    setLoading(true);
    try {
      const data = await api.query(q);
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          content: data.answer || data.error || "No response",
          sql: data.sql,
          result: data.sql_formatted,
          sources: data.sources || [],
          error: data.error,
        },
      ]);
    } catch (e) {
      setMessages((m) => [
        ...m,
        { role: "assistant", content: `Error: ${e.message}`, error: true },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const reindex = async () => {
    setIndexing(true);
    setIndexMsg("Starting...");
    try {
      await api.startIndex();
      for (let i = 0; i < 120; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        const s = await api.indexStatus();
        if (!s.running) {
          if (s.error) setIndexMsg(`Error: ${s.error}`);
          else {
            const r = s.result || {};
            setIndexMsg(`Indexed ${r.files ?? 0} files / ${r.chunks ?? 0} chunks`);
            await refreshStatus();
          }
          break;
        }
        setIndexMsg("Indexing...");
      }
    } catch (e) {
      setIndexMsg(`Failed: ${e.message}`);
    } finally {
      setIndexing(false);
    }
  };

  return (
    <div className="layout">
      <aside className="sidebar">
        <h2>DataPilot-AI</h2>
        <div className="status">
          Backend:{" "}
          {backendOk === null ? "checking…" : backendOk ? "🟢 online" : "🔴 offline"}
        </div>
        <div>Indexed chunks: {chunks}</div>
        <button onClick={reindex} disabled={indexing}>
          {indexing ? "Indexing…" : "🔄 Reindex documents"}
        </button>
        {indexMsg && <div className="msg">{indexMsg}</div>}
        <button
          className="clear"
          onClick={() => setMessages([])}
          disabled={messages.length === 0}
        >
          🧹 Clear chat
        </button>
        <p className="hint">
          Backend: {import.meta.env.VITE_BACKEND_URL || "/api (proxied)"}
        </p>
      </aside>

      <main className="chat">
        <div className="messages">
          {messages.length === 0 && (
            <div className="empty">
              Ask a question about your SQL data or documents.
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`bubble ${m.role}`}>
              <div className="role">{m.role === "user" ? "You" : "Assistant"}</div>
              <div className="content">{m.content}</div>
              {m.sql && (
                <details>
                  <summary>SQL query</summary>
                  <pre>{m.sql}</pre>
                </details>
              )}
              {m.result && (
                <details>
                  <summary>Data result</summary>
                  <pre>{m.result}</pre>
                </details>
              )}
              {m.sources && m.sources.length > 0 && (
                <details>
                  <summary>Document sources</summary>
                  <ul>
                    {m.sources.map((s, j) => (
                      <li key={j}>{s}</li>
                    ))}
                  </ul>
                </details>
              )}
            </div>
          ))}
          {loading && <div className="bubble assistant">Thinking…</div>}
        </div>

        <div className="inputbar">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && send()}
            placeholder="Ask a question..."
            disabled={loading}
          />
          <button onClick={send} disabled={loading || !input.trim()}>
            Send
          </button>
        </div>
      </main>
    </div>
  );
}