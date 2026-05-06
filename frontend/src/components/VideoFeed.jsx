import { useState, useEffect } from "react";

/**
 * Displays an MJPEG stream from the RPi in a plain <img> tag.
 *
 * Status is driven by a periodic fetch of the companion /snapshot endpoint
 * rather than relying on onLoad/onError from the streaming <img>.  A streaming
 * MJPEG connection does NOT reliably fire onError if it drops mid-stream
 * (the browser just shows a frozen frame), so we probe every 5 s instead.
 *
 * streamSource: full stream URL, e.g. "http://192.168.1.100:8080/stream"
 * Snapshot URL is derived by replacing the last path segment with /snapshot.
 */

const HEARTBEAT_MS = 5000;

function deriveSnapshotUrl(streamUrl) {
  // http://IP:PORT/stream  →  http://IP:PORT/snapshot
  return streamUrl.replace(/\/(stream|video|mjpeg)(\?.*)?$/, "/snapshot");
}

export default function VideoFeed({ streamSource }) {
  const [status, setStatus] = useState("idle"); // idle | loading | ok | error

  useEffect(() => {
    if (!streamSource) {
      setStatus("idle");
      return;
    }
    setStatus("loading");

    const snapshotUrl = deriveSnapshotUrl(streamSource);

    const checkHealth = () => {
      // Use a plain Image probe — not subject to CORS restrictions, no fetch needed.
      const probe = new window.Image();
      probe.onload = () => setStatus("ok");
      probe.onerror = () => setStatus("error");
      // Cache-bust so the browser doesn't return a stale 200 from disk cache.
      probe.src = `${snapshotUrl}?_t=${Date.now()}`;
    };

    checkHealth(); // immediate first check
    const id = setInterval(checkHealth, HEARTBEAT_MS);
    return () => clearInterval(id);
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
      {/* The <img> tag displays the MJPEG stream.  Status is managed separately
          by the heartbeat above so we always know if the stream is truly alive. */}
      {streamSource && (
        <img
          src={streamSource}
          alt="Camera feed"
          style={{
            width: "100%",
            maxHeight: 480,
            display: "block",
            objectFit: "contain",
          }}
        />
      )}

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
            background: "rgba(0,0,0,0.75)",
            padding: "8px 14px",
            textAlign: "center",
          }}
        >
          ● Stream unavailable — is RPi streaming?
          <div style={{ fontSize: 11, color: "#666", marginTop: 4 }}>
            Run: python3 stream_rpi.py on the RPi
          </div>
        </div>
      )}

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
