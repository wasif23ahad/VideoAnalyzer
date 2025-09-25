// src/App.jsx (or Index.js if that's your entry)
import React, { useState, useEffect } from "react";
import axios from "axios";
import "./App.css";

const API = process.env.REACT_APP_API_URL || "http://localhost:8000";

export default function App() {
  const [streams, setStreams] = useState([]);
  const [newStreamUrl, setNewStreamUrl] = useState("");
  const [newStreamName, setNewStreamName] = useState("");
  const [selectedStream, setSelectedStream] = useState(null);
  const [chatQuery, setChatQuery] = useState("");
  const [chatResponse, setChatResponse] = useState("");

  useEffect(() => {
    fetchStreams();
    const id = setInterval(fetchStreams, 4000);
    return () => clearInterval(id);
  }, []);

  const fetchStreams = async () => {
    try {
      const { data } = await axios.get(`${API}/streams`);
      setStreams(Array.isArray(data) ? data : []);
    } catch (e) {
      setStreams([]);
    }
  };

  const addStream = async () => {
    if (!newStreamUrl.trim()) return alert("Enter a stream URL/path.");
    try {
      const { data: created } = await axios.post(`${API}/add_stream`, {
        url: newStreamUrl,
        name: newStreamName || "Unnamed",
      });
      // created -> { id, name, analysis, url, frame_url? }
      setStreams((prev) => {
        const others = prev.filter((s) => s.id !== created.id);
        return [...others, created];
      });
      setSelectedStream(created.id);
      setNewStreamUrl("");
      setNewStreamName("");
    } catch (e) {
      alert(
        "Failed to add stream: " +
          (e?.response?.data?.detail || e.message || "Unknown error")
      );
    }
  };

  const resetAll = async () => {
    const ok = window.confirm("Clear all streams and frames?");
    if (!ok) return;
    try {
      await axios.post(`${API}/reset`);
      setStreams([]);
      setSelectedStream(null);
      setChatQuery("");
      setChatResponse("");
    } catch (e) {
      alert(
        "Reset failed: " +
          (e?.response?.data?.detail || e.message || "Unknown error")
      );
    }
  };

  const sendChat = async () => {
    if (!selectedStream) return alert("Select a stream first.");
    try {
      const { data } = await axios.post(`${API}/chat`, {
        query: chatQuery,
        stream_id: selectedStream,
      });
      setChatResponse(
        data?.response ??
          (typeof data === "string" ? data : JSON.stringify(data))
      );
    } catch (e) {
      setChatResponse(
        "Error: " +
          (e?.response?.data?.detail || e.message || "Unknown error")
      );
    }
  };

  const onEnterAdd = (e) => e.key === "Enter" && addStream();

  return (
    <div className="App">
      <h1>Video Analyzer</h1>

      <div style={{ marginBottom: 16 }}>
        <input
          type="text"
          placeholder="Stream URL or 0/camera/file path"
          value={newStreamUrl}
          onChange={(e) => setNewStreamUrl(e.target.value)}
          onKeyDown={onEnterAdd}
        />
        <input
          type="text"
          placeholder="Stream Name"
          value={newStreamName}
          onChange={(e) => setNewStreamName(e.target.value)}
          onKeyDown={onEnterAdd}
        />
        <button onClick={addStream}>Add Stream</button>
        <button onClick={resetAll}>Reset</button>
      </div>

      <div style={{ display: "grid", gap: 16 }}>
        {streams.length ? (
          streams
            .sort((a, b) => a.id - b.id)
            .map((s) => (
              <div key={s.id} style={{ border: "1px solid #ddd", padding: 12 }}>
                <h3>
                  {s.name} (#{s.id})
                </h3>
                {selectedStream === s.id ? (
                  <img
                    width="480"
                    alt="Live"
                    src={`${API}/mjpeg?stream_id=${s.id}`}
                    onError={(e) => {
                      e.currentTarget.onerror = null;
                      if (s.frame_url) e.currentTarget.src = `${API}${s.frame_url}`;
                    }}
                  />
                ) : s.frame_url ? (
                  <img
                    width="480"
                    alt="Preview"
                    src={`${API}${s.frame_url}`}
                  />
                ) : (
                  <div
                    style={{
                      width: 480,
                      height: 300,
                      background: "#f2f2f2",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center",
                    }}
                  >
                    No preview
                  </div>
                )}
                <p>Analysis: {s.analysis}</p>
                <button onClick={() => setSelectedStream(s.id)}>
                  Select for Chat
                </button>
              </div>
            ))
        ) : (
          <div>No streams</div>
        )}
      </div>

      <div style={{ marginTop: 24 }}>
        <h3>Chat (selected: {selectedStream ?? "none"})</h3>
        <input
          type="text"
          placeholder="Ask about the scene"
          value={chatQuery}
          onChange={(e) => setChatQuery(e.target.value)}
        />
        <button onClick={sendChat}>Send</button>
        <p>Response: {chatResponse}</p>
      </div>
    </div>
  );
}
