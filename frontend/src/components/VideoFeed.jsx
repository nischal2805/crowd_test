import { useEffect, useRef, useState } from "react";
import Hls from "hls.js";

function hlsFromRtsp(rtspUrl) {
  // rtsp://IP:PORT/stream -> http://IP:8888/stream/index.m3u8
  const m = rtspUrl.match(/^rtsp:\/\/([^:]+):\d+\/(.+)$/);
  if (!m) return null;
  return `http://${m[1]}:8888/${m[2]}/index.m3u8`;
}

export default function VideoFeed({ rtspSource }) {
  const videoRef = useRef(null);
  const hlsRef = useRef(null);
  const [status, setStatus] = useState("idle"); // idle | loading | ok | error

  const hlsUrl = rtspSource ? hlsFromRtsp(rtspSource) : null;

  useEffect(() => {
    if (!hlsUrl || !videoRef.current) { setStatus("idle"); return; }
    const video = videoRef.current;
    setStatus("loading");

    if (Hls.isSupported()) {
      const hls = new Hls({ lowLatencyMode: true, backBufferLength: 2 });
      hlsRef.current = hls;
      hls.loadSource(hlsUrl);
      hls.attachMedia(video);
      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        video.play().catch(() => {});
        setStatus("ok");
      });
      hls.on(Hls.Events.ERROR, (_, d) => {
        if (d.fatal) { setStatus("error"); hls.destroy(); }
      });
      return () => { hls.destroy(); hlsRef.current = null; };
    } else if (video.canPlayType("application/vnd.apple.mpegurl")) {
      video.src = hlsUrl;
      video.onloadedmetadata = () => { video.play().catch(() => {}); setStatus("ok"); };
      video.onerror = () => setStatus("error");
    }
  }, [hlsUrl]);

  return (
    <div style={{
      background: "#050505", border: "1px solid #2a2a2a",
      position: "relative", minHeight: 320,
      display: "flex", alignItems: "center", justifyContent: "center",
    }}>
      <video
        ref={videoRef}
        autoPlay muted playsInline
        style={{ width: "100%", maxHeight: 480, display: status === "ok" ? "block" : "none" }}
      />
      {status !== "ok" && (
        <div style={{ color: "#444", fontSize: 13, textAlign: "center" }}>
          {!hlsUrl && "Enter RPi IP above to connect stream"}
          {hlsUrl && status === "loading" && <span style={{ color: "#666" }}>● Connecting to stream...</span>}
          {hlsUrl && status === "error" && <span style={{ color: "#f44" }}>● Stream unavailable — is RPi streaming?</span>}
        </div>
      )}
      {status === "ok" && (
        <div style={{
          position: "absolute", top: 8, right: 8,
          background: "rgba(0,0,0,0.7)", border: "1px solid #4f4",
          color: "#4f4", fontSize: 10, padding: "2px 6px", letterSpacing: 1,
        }}>● LIVE</div>
      )}
    </div>
  );
}
