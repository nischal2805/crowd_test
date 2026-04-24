import { useState, useEffect } from "react";
import DensityGrid from "./components/DensityGrid";
import AlertFeed from "./components/AlertFeed";

// Empty string = relative URLs → Vite proxies /api/* to Jetson backend
const API = "";

export default function App() {
  const [crowdData, setCrowdData] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [connected, setConnected] = useState(false);
  const [lastUpdate, setLastUpdate] = useState(null);

  useEffect(() => {
    const poll = async () => {
      try {
        const [cdRes, alRes] = await Promise.all([
          fetch(`${API}/api/crowd-data/latest`),
          fetch(`${API}/api/alerts`),
        ]);
        if (cdRes.ok) {
          setCrowdData(await cdRes.json());
          setConnected(true);
          setLastUpdate(new Date().toLocaleTimeString());
        } else if (cdRes.status === 404) {
          setConnected(true); // backend up, just no data yet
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
      <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 32 }}>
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
