import { useState, useEffect, useRef } from "react";

/**
 * Displays an MJPEG stream from the RPi in a plain <img> tag.
 *
 * MJPEG-over-HTTP is the same protocol used by IP-camera apps: the browser
 * keeps the connection open and the server pushes JPEG frames continuously.
 * An <img> tag handles this natively with ~100-300 ms latency — no HLS
 * converter, no mediamtx, no special library required.
 *
 * streamSource should be the full URL, e.g.:
 *   "http://192.168.1.100:8080/stream"   ← direct to RPi (preferred)
 *   "/api/video_feed"                     ← backend proxy (fallback)
 */
export default function VideoFeed({ streamSource }) {
  const [status, setStatus] = useState("idle"); // idle | loading | ok | error
  const imgRef = useRef(null);

  // Reset status whenever the source URL changes
  useEffect(() => {
    setStatus(streamSource ? "loading" : "idle");
  }, [streamSource]);

  return (
    <div
      style={{
        background: "#050505",
        border: "1px solid #2a2a2a",
        position: "relative",
        minHeight: 320,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        overflow: "hidden",
      }}
    >
      {streamSource && (
        <img
          ref={imgRef}
          src={streamSource}
          alt="Camera feed"
          onLoad={() => setStatus("ok")}
          onError={() => setStatus("error")}
          style={{
            width: "100%",
            maxHeight: 480,
            display: "block",
            objectFit: "contain",
          }}
        />
      )}

      {/* Overlays for non-ok states */}
      {status === "idle" && (
        <div style={{ color: "#444", fontSize: 13, textAlign: "center", position: "absolute" }}>
          Enter RPi IP above to connect stream
        </div>
      )}
      {status === "loading" && (
        <div
          style={{
            position: "absolute",
            color: "#666",
            fontSize: 13,
            background: "rgba(0,0,0,0.6)",
            padding: "6px 12px",
          }}
        >
          ● Connecting to stream…
        </div>
      )}
      {status === "error" && (
        <div
          style={{
            position: "absolute",
            color: "#f44",
            fontSize: 13,
            background: "rgba(0,0,0,0.6)",
            padding: "6px 12px",
            textAlign: "center",
          }}
        >
          ● Stream unavailable — is RPi streaming?
          <div style={{ fontSize: 11, color: "#666", marginTop: 4 }}>
            Run: python3 stream_rpi.py on the RPi
          </div>
        </div>
      )}

      {/* LIVE badge */}
      {status === "ok" && (
        <div
          style={{
            position: "absolute",
            top: 8,
            right: 8,
            background: "rgba(0,0,0,0.7)",
            border: "1px solid #4f4",
            color: "#4f4",
            fontSize: 10,
            padding: "2px 6px",
            letterSpacing: 1,
          }}
        >
          ● LIVE
        </div>
      )}
    </div>
  );
}
