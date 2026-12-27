import html
import json
from pathlib import Path


def _load_reports(reports_dir: Path) -> list[dict]:
    files = sorted(reports_dir.glob("report_*.json"), reverse=True)
    runs = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            data["_file"] = f.name
            data["_timestamp"] = f.stem.replace("report_", "")
            runs.append(data)
        except (json.JSONDecodeError, OSError):
            continue
    return runs


def generate_dashboard(reports_dir: str = "reports", output_file: str = "reports/dashboard.html") -> Path:
    rdir = Path(reports_dir)
    runs = _load_reports(rdir)
    out_path = Path(output_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not runs:
        out_path.write_text(
            "<!doctype html><html><body style='background:#0b1020;color:#e5e7eb;font-family:sans-serif;padding:40px;'>"
            "<h1>Preflight-AI Dashboard</h1><p>Nenhum relatório JSON encontrado em reports/.</p></body></html>",
            encoding="utf-8",
        )
        return out_path

    latest = runs[0]
    verdict = latest.get("verdict", "DESCONHECIDO")
    is_ok = verdict == "APROVADO"
    badge_color = "#10b981" if is_ok else "#ef4444"
    project = latest.get("project", {})
    cost = latest.get("cost", {})
    latency = latest.get("latency", {})
    checks = latest.get("checks", [])

    check_rows = []
    for c in checks:
        status_ok = c.get("passed", False)
        status_label = "PASSOU" if status_ok else "FALHOU"
        status_color = "#10b981" if status_ok else "#ef4444"
        details = "; ".join(c.get("errors", [])) or "OK"
        check_rows.append(
            f"""
            <tr>
              <td><span class="pill">{html.escape(str(c.get('category', '')))}</span></td>
              <td><code>{html.escape(str(c.get('id', '')))}</code></td>
              <td style="color:{status_color};font-weight:600;">{status_label}</td>
              <td><code>{c.get('latency_ms', 0)}ms</code></td>
              <td>{html.escape(details)}</td>
            </tr>
            """
        )

    history_rows = []
    for r in runs[:15]:
        r_ok = r.get("verdict") == "APROVADO"
        r_color = "#10b981" if r_ok else "#ef4444"
        r_cost = r.get("cost", {}).get("estimated_cost_usd", 0.0)
        r_lat = r.get("latency", {}).get("avg_latency_ms")
        lat_label = f"{r_lat}ms" if r_lat is not None else "-"
        history_rows.append(
            f"""
            <tr>
              <td><code>{html.escape(r['_timestamp'])}</code></td>
              <td style="color:{r_color};font-weight:600;">{html.escape(str(r.get('verdict', '')))}</td>
              <td><code>${r_cost:.6f}</code></td>
              <td><code>{lat_label}</code></td>
              <td><code>{html.escape(r['_file'])}</code></td>
            </tr>
            """
        )

    page = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Preflight-AI — Cockpit</title>
  <style>
    :root {{
      --bg: #0b1020;
      --card: #121a30;
      --border: #233055;
      --text: #e5e7eb;
      --muted: #94a3b8;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      padding: 32px 20px;
    }}
    .wrap {{ max-width: 1040px; margin: 0 auto; }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 24px;
    }}
    h1 {{ margin: 0; font-size: 1.6rem; letter-spacing: 0.3px; }}
    .sub {{ color: var(--muted); font-size: 0.92rem; margin-top: 4px; }}
    .badge {{
      padding: 8px 16px;
      border-radius: 999px;
      font-weight: 700;
      font-size: 0.9rem;
      background: {badge_color}22;
      color: {badge_color};
      border: 1px solid {badge_color}66;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
      margin-bottom: 24px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
    }}
    .label {{ color: var(--muted); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.06em; }}
    .value {{ font-size: 1.5rem; font-weight: 700; margin-top: 8px; }}
    .meta {{ color: var(--muted); font-size: 0.85rem; margin-top: 6px; }}
    section {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
      margin-bottom: 20px;
      overflow-x: auto;
    }}
    h2 {{ margin: 0 0 14px; font-size: 1.05rem; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
    th, td {{ text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--border); }}
    th {{ color: var(--muted); font-weight: 600; }}
    code {{ background: #0f172a; padding: 2px 6px; border-radius: 6px; font-size: 0.85em; }}
    .pill {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      background: #1e293b;
      color: #cbd5e1;
      font-size: 0.78rem;
      font-weight: 600;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>✈️ Preflight-AI — Cockpit</h1>
        <div class="sub">
          Projeto: <strong>{html.escape(str(project.get('name', '-')))}</strong>
          ({html.escape(str(project.get('version', '-')))}) · Última run: <code>{html.escape(latest['_timestamp'])}</code>
        </div>
      </div>
      <div class="badge">{html.escape(verdict)}</div>
    </header>

    <div class="grid">
      <div class="card">
        <div class="label">Checks Executados</div>
        <div class="value">{sum(1 for c in checks if c.get('passed'))}/{len(checks)}</div>
        <div class="meta">QA &amp; Segurança</div>
      </div>
      <div class="card">
        <div class="label">Custo Estimado</div>
        <div class="value">${cost.get('estimated_cost_usd', 0.0):.6f}</div>
        <div class="meta">Teto: ${cost.get('max_cost_usd', 0.0):.6f}</div>
      </div>
      <div class="card">
        <div class="label">Latência Média</div>
        <div class="value">{latency.get('avg_latency_ms', 0)}ms</div>
        <div class="meta">Máx: {latency.get('max_observed_ms', 0)}ms / Teto: {latency.get('max_latency_ms', 0)}ms</div>
      </div>
      <div class="card">
        <div class="label">Execuções Salvas</div>
        <div class="value">{len(runs)}</div>
        <div class="meta">Em <code>reports/</code></div>
      </div>
    </div>

    <section>
      <h2>Checklist da Última Execução</h2>
      <table>
        <thead>
          <tr><th>Categoria</th><th>ID</th><th>Status</th><th>Latência</th><th>Detalhes</th></tr>
        </thead>
        <tbody>
          {''.join(check_rows)}
        </tbody>
      </table>
    </section>

    <section>
      <h2>Histórico Recente</h2>
      <table>
        <thead>
          <tr><th>Timestamp</th><th>Veredito</th><th>Custo</th><th>Latência Média</th><th>Arquivo</th></tr>
        </thead>
        <tbody>
          {''.join(history_rows)}
        </tbody>
      </table>
    </section>
  </div>
</body>
</html>
"""
    out_path.write_text(page, encoding="utf-8")
    return out_path


if __name__ == "__main__":
    path = generate_dashboard()
    print(f"Dashboard gerado em: {path}")