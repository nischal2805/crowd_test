export default function DensityGrid({ grid }) {
  if (!grid) {
    return (
      <div style={{ color: "#444", fontSize: 13 }}>No data yet</div>
    );
  }

  const cols = grid[0]?.length ?? 3;
  const max = Math.max(1, ...grid.flat());

  return (
    <div
      style={{
        display: "inline-grid",
        gridTemplateColumns: `repeat(${cols}, 72px)`,
        gap: 3,
      }}
    >
      {grid.map((row, r) =>
        row.map((count, c) => {
          const intensity = count / max;
          // Low → dark blue-grey; high → bright orange-red
          const r_ch = Math.round(40 + 215 * intensity);
          const g_ch = Math.round(40 + 80 * (1 - intensity));
          const b_ch = Math.round(60 * (1 - intensity));
          const bg = `rgb(${r_ch},${g_ch},${b_ch})`;
          return (
            <div
              key={`${r}-${c}`}
              style={{
                width: 72,
                height: 72,
                background: bg,
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                border: "1px solid #222",
              }}
            >
              <span style={{ fontSize: 22, fontWeight: "bold", color: "#fff" }}>
                {count}
              </span>
              <span style={{ fontSize: 9, color: "rgba(255,255,255,0.5)" }}>
                R{r}C{c}
              </span>
            </div>
          );
        })
      )}
    </div>
  );
}
