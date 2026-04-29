import { useState, useEffect } from "react";
import DensityGrid from "./components/DensityGrid";
import AlertFeed from "./components/AlertFeed";

const inputStyle = {
  background: "#222", border: "1px solid #444", color: "#eee",
  padding: "4px 8px", fontSize: 13, fontFamily: "monospace",
};
const btnStyle = {
  background: "#1a3a1a", border: "1px solid #4f4", color: "#4f4",
  padding: "4px 12px", fontSize: 12, fontFamily: "monospace",
  cursor: "pointer", letterSpacing: 1,
};

export default function App() {
  const [crowdData, setCrowdData] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [connected, setConnected] = useState(false);
  const [lastUpdate, setLastUpdate] = useState(null);

  const [deviceIp, setDeviceIp] = useState("");
  const [devicePort, setDevicePort] = useState("8554");
  const [streamSource, setStreamSource] = useState("");
  const [connecting, setConnecting] = useState(false);

  // Load current stream source once on mount
  useEffect(() => {
    fetch("/api/stream-source")
      .then(r => r.json())
      .then(d => {
        const src = d.source || "";
        setStreamSource(src);
        const m = src.match(/rtsp:\/\/([^:]+):(\d+)/);
        if (m) { setDeviceIp(m[1]); setDevicePort(m[2]); }
      })
      .catch(() => {});
  }, []);

  const handleConnect = async () => {
    if (!deviceIp) return;
    const source = `rtsp://${deviceIp}:${devicePort}/stream`;
    setConnecting(true);
    try {
      await fetch("/api/stream-source", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ source }),
      });
      setStreamSource(source);
    } finally {
      setConnecting(false);
    }
  };

  useEffect(() => {
    const poll = async () => {
      try {
        const [cdRes, alRes] = await Promise.all([
          fetch("/api/crowd-data/latest"),
          fetch("/api/alerts"),
        ]);
        if (cdRes.ok) {
          setCrowdData(await cdRes.json());
          setConnected(true);
          setLastUpdate(new Date().toLocaleTimeString());
        } else if (cdRes.status === 404) {
          setConnected(true);
        }
        if (alRes.ok) {
          setAlerts([...await alRes.json()].reverse());
        }
      } catch {
        setConnected(false);
      }
    };
    poll();
    const id = setInterval(poll, 2000);
    return () => clearInterval(id);
  }, []);

  return (
    <div style={{ padding: 24, minHeight: "100vh" }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 20 }}>
        <h1 style={{ fontSize: 24, letterSpacing: 2 }}>CROWD MONITOR</h1>
        <span style={{
          fontSize: 11, padding: "3px 8px",
          background: connected ? "#0a2a0a" : "#2a0a0a",
          color: connected ? "#4f4" : "#f44",
          border: `1px solid ${connected ? "#4f4" : "#f44"}`,
        }}>
          {connected ? "● LIVE" : "● OFFLINE"}
        </span>
        {lastUpdate && (
          <span style={{ fontSize: 11, color: "#555" }}>updated {lastUpdate}</span>
        )}
      </div>

      {/* Stream source config */}
      <div style={{
        marginBottom: 32, padding: "12px 16px",
        background: "#161616", border: "1px solid #2a2a2a",
      }}>
        <div style={{ fontSize: 11, color: "#555", letterSpacing: 2, marginBottom: 8 }}>
          STREAM SOURCE
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
          <span style={{ fontSize: 12, color: "#555" }}>rtsp://</span>
          <input
            value={deviceIp}
            onChange={e => setDeviceIp(e.target.value)}
            onKeyDown={e => e.key === "Enter" && handleConnect()}
            placeholder="192.168.1.100"
            style={{ ...inputStyle, width: 148 }}
          />
          <span style={{ fontSize: 12, color: "#555" }}>:</span>
          <input
            value={devicePort}
            onChange={e => setDevicePort(e.target.value)}
            style={{ ...inputStyle, width: 52 }}
          />
          <span style={{ fontSize: 12, color: "#555" }}>/stream</span>
          <button
            onClick={handleConnect}
            disabled={!deviceIp || connecting}
            style={{ ...btnStyle, opacity: (!deviceIp || connecting) ? 0.4 : 1 }}
          >
            {connecting ? "..." : "CONNECT"}
          </button>
          {streamSource && (
            <span style={{ fontSize: 11, color: "#444", marginLeft: 4 }}>{streamSource}</span>
          )}
        </div>
      </div>

      {/* Crowd count */}
      <div style={{ marginBottom: 40 }}>
        <div style={{ fontSize: 11, color: "#666", letterSpacing: 2, marginBottom: 8 }}>
          CROWD COUNT
        </div>
        <div style={{ display: "flex", alignItems: "baseline", gap: 12 }}>
          <span style={{
            fontSize: 96, fontWeight: "bold", lineHeight: 1,
            color: crowdData ? (crowdData.crowd_count > 20 ? "#f84" : "#fff") : "#333",
          }}>
            {crowdData ? crowdData.crowd_count : "—"}
          </span>
          <span style={{ fontSize: 16, color: "#555" }}>persons</span>
        </div>
      </div>

      {/* Density grid */}
      <div style={{ marginBottom: 40 }}>
        <div style={{ fontSize: 11, color: "#666", letterSpacing: 2, marginBottom: 12 }}>
          DENSITY GRID
        </div>
        <DensityGrid grid={crowdData?.density_grid ?? null} />
      </div>

      {/* Alert feed */}
      <div>
        <div style={{ fontSize: 11, color: "#666", letterSpacing: 2, marginBottom: 12 }}>
          FALL ALERTS ({alerts.length})
        </div>
        <AlertFeed alerts={alerts} />
      </div>
    </div>
  );
}
