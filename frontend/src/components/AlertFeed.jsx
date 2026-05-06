export default function AlertFeed({ alerts }) {
  if (!alerts.length) {
    return <p style={{ color: "#444", fontSize: 13 }}>No alerts</p>;
  }

  return (
    <ul
      style={{
        listStyle: "none",
        padding: 0,
        margin: 0,
        maxHeight: 320,
        overflowY: "auto",
        display: "flex",
        flexDirection: "column",
        gap: 4,
      }}
    >
      {alerts.map((a) => (
        <li
          key={`${a.person_id}-${a.timestamp}`}
          style={{
            padding: "10px 14px",
            background: "#1a0808",
            borderLeft: "3px solid #f44",
            display: "flex",
            alignItems: "center",
            gap: 16,
            fontSize: 12,
          }}
        >
          <span
            style={{
              background: "#f44",
              color: "#fff",
              fontWeight: "bold",
              padding: "2px 6px",
              fontSize: 10,
              letterSpacing: 1,
            }}
          >
            FALL
          </span>
          <span>
            <span style={{ color: "#aaa" }}>ID </span>
            <code style={{ color: "#ff9" }}>{a.person_id}</code>
          </span>
          <span>
            <span style={{ color: "#aaa" }}>conf </span>
            <span style={{ color: "#fff" }}>{a.confidence?.toFixed(2)}</span>
          </span>
          <span style={{ color: "#555", marginLeft: "auto", fontSize: 11 }}>
            {a.timestamp ? new Date(a.timestamp).toLocaleTimeString() : "—"}
          </span>
        </li>
      ))}
    </ul>
  );
}
