import { useState, useEffect, useRef } from "react";
import DensityGrid from "./components/DensityGrid";
import AlertFeed from "./components/AlertFeed";
import VideoFeed from "./components/VideoFeed";

const inputStyle = {
  background: "#222", border: "1px solid #444", color: "#eee",
  padding: "4px 8px", fontSize: 13, fontFamily: "monospace",
};
const btnStyle = {
  background: "#1a3a1a", border: "1px solid #4f4", color: "#4f4",
  padding: "4px 12px", fontSize: 12, fontFamily: "monospace",
  cursor: "pointer", letterSpacing: 1,
};

// Rolling average over last N values to smooth crowd count
function useSmoothedCount(raw, n = 5) {
  const buf = useRef([]);
  if (raw != null) {
    buf.current.push(raw);
    if (buf.current.length > n) buf.current.shift();
  }
  if (!buf.current.length) return null;
  return Math.round(buf.current.reduce((a, b) => a + b, 0) / buf.current.length);
}

export default function App() {
  const [crowdData, setCrowdData] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [connected, setConnected] = useState(false);
  const [lastUpdate, setLastUpdate] = useState(null);

  const [deviceIp, setDeviceIp] = useState("");
  const [devicePort, setDevicePort] = useState("8080");
  const [streamSource, setStreamSource] = useState("");
  const [connecting, setConnecting] = useState(false);

  const [fallPopup, setFallPopup] = useState(null);
  const [fallQueue, setFallQueue] = useState([]);
  const seenAlerts = useRef(new Set());

  const smoothCount = useSmoothedCount(crowdData?.crowd_count ?? null);

  useEffect(() => {
    fetch("/api/stream-source")
      .then(r => r.json())
      .then(d => {
        const src = d.source || "";
        setStreamSource(src);
        const m = src.match(/http:\/\/([^:]+):(\d+)/);
        if (m) { setDeviceIp(m[1]); setDevicePort(m[2]); }
      })
      .catch(() => {});
  }, []);

  const handleConnect = async () => {
    if (!deviceIp) return;
    const source = `http://${deviceIp}:${devicePort}/stream`;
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
        const [cdRes, alRes, anRes] = await Promise.all([
          fetch("/api/crowd-data/latest"),
          fetch("/api/alerts"),
          fetch("/api/analytics"),
        ]);
        if (cdRes.ok) {
          setCrowdData(await cdRes.json());
          setConnected(true);
          setLastUpdate(new Date().toLocaleTimeString());
        } else if (cdRes.status === 404) {
          setConnected(true);
        }
        if (anRes.ok) setAnalytics(await anRes.json());
        if (alRes.ok) {
          const incoming = [...await alRes.json()].reverse();
          setAlerts(incoming);
          for (const a of incoming) {
            const key = `${a.person_id}-${a.timestamp}`;
            if (!seenAlerts.current.has(key)) {
              seenAlerts.current.add(key);
              setFallQueue(prev => [...prev, a]);
              break;
            }
          }
        }
      } catch {
        setConnected(false);
      }
    };
    poll();
    const id = setInterval(poll, 2000);
    return () => clearInterval(id);
  }, []);

  // When the current popup clears (dismissed or timed out), show the next queued alert.
  useEffect(() => {
    if (!fallPopup && fallQueue.length > 0) {
      setFallPopup(fallQueue[0]);
      setFallQueue(prev => prev.slice(1));
    }
  }, [fallPopup, fallQueue]);

  useEffect(() => {
    if (!fallPopup) return;
    const t = setTimeout(() => setFallPopup(null), 8000);
    return () => clearTimeout(t);
  }, [fallPopup]);

  const countColor = smoothCount == null ? "#333"
    : smoothCount > 20 ? "#f84"
    : smoothCount > 10 ? "#ff4"
    : "#fff";

  return (
    <div style={{ padding: 24, minHeight: "100vh", maxWidth: 1200, margin: "0 auto" }}>

      {/* Fall detected popup */}
      {fallPopup && (
        <div
          onClick={() => setFallPopup(null)}
          style={{
            position: "fixed", inset: 0, background: "rgba(0,0,0,0.8)",
            zIndex: 1000, display: "flex", alignItems: "center", justifyContent: "center",
          }}
        >
          <div
            onClick={e => e.stopPropagation()}
            style={{
              background: "#1a0000", border: "2px solid #f44",
              padding: "40px 56px", textAlign: "center", minWidth: 360,
            }}
          >
            <div style={{ fontSize: 52, marginBottom: 8 }}>⚠</div>
            <div style={{ fontSize: 30, fontWeight: "bold", color: "#f44", letterSpacing: 3, marginBottom: 20 }}>
              FALL DETECTED
            </div>
            <div style={{ fontSize: 14, color: "#aaa", marginBottom: 6 }}>
              Person: <code style={{ color: "#ff9" }}>{fallPopup.person_id}</code>
            </div>
            <div style={{ fontSize: 14, color: "#aaa", marginBottom: 6 }}>
              Confidence: <span style={{ color: "#fff" }}>{fallPopup.confidence?.toFixed(2)}</span>
            </div>
            <div style={{ fontSize: 12, color: "#555", marginBottom: 28 }}>
              {fallPopup.timestamp ? new Date(fallPopup.timestamp).toLocaleString() : ""}
            </div>
            <button
              onClick={() => setFallPopup(null)}
              style={{ ...btnStyle, background: "#3a0000", border: "1px solid #f44", color: "#f44", padding: "8px 28px", fontSize: 13 }}
            >
              DISMISS
            </button>
            <div style={{ fontSize: 11, color: "#333", marginTop: 10 }}>click outside to dismiss</div>
          </div>
        </div>
      )}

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
        {lastUpdate && <span style={{ fontSize: 11, color: "#555" }}>updated {lastUpdate}</span>}
      </div>

      {/* Stream source config */}
      <div style={{ marginBottom: 24, padding: "12px 16px", background: "#161616", border: "1px solid #2a2a2a" }}>
        <div style={{ fontSize: 11, color: "#555", letterSpacing: 2, marginBottom: 8 }}>STREAM SOURCE</div>
        <div style={{ display: "flex", alignItems: "center", gap: 6, flexWrap: "wrap" }}>
          <span style={{ fontSize: 12, color: "#555" }}>http://</span>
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
          {streamSource && <span style={{ fontSize: 11, color: "#444", marginLeft: 4 }}>{streamSource}</span>}
        </div>
      </div>

      {/* Video + stats row */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 320px", gap: 24, marginBottom: 32, alignItems: "start" }}>
        <div>
          <div style={{ fontSize: 11, color: "#666", letterSpacing: 2, marginBottom: 8 }}>CAMERA FEED</div>
          <VideoFeed streamSource={streamSource} />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 28 }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
              <div style={{ fontSize: 11, color: "#666", letterSpacing: 2 }}>CROWD COUNT</div>
              {crowdData?.detection_source === "hog" && (
                <span style={{
                  fontSize: 9, padding: "2px 5px", letterSpacing: 1,
                  background: "#1a1a00", border: "1px solid #aa0",
                  color: "#aa0", fontFamily: "monospace",
                }}>IDP</span>
              )}
            </div>
            <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
              <span style={{ fontSize: 88, fontWeight: "bold", lineHeight: 1, color: countColor }}>
                {smoothCount ?? "—"}
              </span>
              <span style={{ fontSize: 15, color: "#555" }}>persons</span>
            </div>
            {smoothCount != null && (
              <div style={{ fontSize: 11, color: "#555", marginTop: 4, letterSpacing: 1 }}>
                {smoothCount > 20 ? "▲ HIGH DENSITY" : smoothCount > 10 ? "◆ MODERATE" : "▼ LOW DENSITY"}
              </div>
            )}
          </div>

          <div>
            <div style={{ fontSize: 11, color: "#666", letterSpacing: 2, marginBottom: 8 }}>DENSITY GRID</div>
            <DensityGrid grid={crowdData?.density_grid ?? null} />
          </div>
        </div>
      </div>

      {/* Analytics row */}
      {analytics && (
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 16, marginBottom: 32 }}>

          {/* Expected count */}
          <div style={{ padding: "16px 20px", background: "#161616", border: "1px solid #2a2a2a" }}>
            <div style={{ fontSize: 10, color: "#555", letterSpacing: 2, marginBottom: 8 }}>EXPECTED COUNT</div>
            <div style={{ fontSize: 48, fontWeight: "bold", color: "#8af", lineHeight: 1 }}>
              {analytics.expected_count}
            </div>
            <div style={{ fontSize: 11, color: "#444", marginTop: 6 }}>
              trend {analytics.trend > 0 ? "▲" : analytics.trend < 0 ? "▼" : "—"}{" "}
              {Math.abs(analytics.trend).toFixed(1)} /sample
            </div>
          </div>

          {/* Congestion */}
          <div style={{ padding: "16px 20px", background: "#161616", border: "1px solid #2a2a2a" }}>
            <div style={{ fontSize: 10, color: "#555", letterSpacing: 2, marginBottom: 8 }}>CONGESTION</div>
            <div style={{ fontSize: 48, fontWeight: "bold", lineHeight: 1, color: analytics.congestion_score > 60 ? "#f84" : analytics.congestion_score > 30 ? "#ff4" : "#4f4" }}>
              {analytics.congestion_score}
              <span style={{ fontSize: 18, color: "#555" }}>/100</span>
            </div>
            <div style={{ marginTop: 8, height: 4, background: "#222", borderRadius: 2 }}>
              <div style={{ height: "100%", width: `${analytics.congestion_score}%`, background: analytics.congestion_score > 60 ? "#f84" : analytics.congestion_score > 30 ? "#ff4" : "#4f4", borderRadius: 2, transition: "width 0.5s" }} />
            </div>
          </div>

          {/* Crush risk */}
          <div style={{ padding: "16px 20px", background: "#161616", border: `1px solid ${analytics.risk_level === "CRITICAL" ? "#f44" : analytics.risk_level === "HIGH" ? "#f84" : "#2a2a2a"}` }}>
            <div style={{ fontSize: 10, color: "#555", letterSpacing: 2, marginBottom: 8 }}>CRUSH RISK INDEX</div>
            <div style={{ fontSize: 48, fontWeight: "bold", lineHeight: 1, color: analytics.risk_level === "CRITICAL" ? "#f44" : analytics.risk_level === "HIGH" ? "#f84" : analytics.risk_level === "MODERATE" ? "#ff4" : "#4f4" }}>
              {analytics.crush_risk_index}
              <span style={{ fontSize: 18, color: "#555" }}>/100</span>
            </div>
            <div style={{ fontSize: 11, letterSpacing: 2, marginTop: 6, color: analytics.risk_level === "CRITICAL" ? "#f44" : analytics.risk_level === "HIGH" ? "#f84" : analytics.risk_level === "MODERATE" ? "#ff4" : "#4f4" }}>
              {analytics.risk_level}
            </div>
          </div>
        </div>
      )}

      {/* Alert feed */}
      <div>
        <div style={{ fontSize: 11, color: "#666", letterSpacing: 2, marginBottom: 12 }}>
          FALL ALERTS ({alerts.length})
          {alerts.length === 0 && <span style={{ color: "#333" }}> — monitoring active</span>}
        </div>
        <AlertFeed alerts={alerts} />
      </div>
    </div>
  );
}
