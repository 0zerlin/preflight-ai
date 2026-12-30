import html
import json
from pathlib import Path


def _load_reports(reports_dir: Path) -> list[dict]:
    files = sorted(reports_dir.glob("report_*.json"), reverse=True)
    runs = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
            data["_file"] = f.name
            data["_timestamp"] = f.stem.replace("report_", "")
            runs.append(data)
        except (json.JSONDecodeError, OSError, UnicodeDecodeError):
            continue
    return runs


def _normalize_verdict(verdict: str) -> tuple[str, bool]:
    v = str(verdict).upper()
    if v in ("PASS", "APROVADO"):
        return "PASS", True
    if v in ("FAIL", "REPROVADO"):
        return "FAIL", False
    return v or "UNKNOWN", False


def _format_ts(raw_ts: str) -> str:
    if len(raw_ts) == 15 and raw_ts[8] == "_":
        return f"{raw_ts[0:4]}-{raw_ts[4:6]}-{raw_ts[6:8]} {raw_ts[9:11]}:{raw_ts[11:13]}:{raw_ts[13:15]}"
    return raw_ts


def _build_svg_chart(values: list[float], labels: list[str], stroke: str, unit_prefix: str = "", unit_suffix: str = "") -> str:
    width = 460
    height = 120
    pad_x = 18
    pad_y = 18

    if not values:
        return "<div class='chart-empty'>No historical data yet.</div>"

    max_val = max(values)
    min_val = min(values)
    span = (max_val - min_val) if max_val != min_val else (max_val or 1.0)
    usable_w = width - (pad_x * 2)
    usable_h = height - (pad_y * 2)

    points = []
    circles = []
    count = len(values)
    for i, val in enumerate(values):
        x = pad_x + (usable_w * i / (count - 1)) if count > 1 else width / 2
        y = pad_y + usable_h - ((val - min_val) / span) * usable_h if max_val != min_val else height / 2
        points.append(f"{x:.1f},{y:.1f}")
        tip = f"{labels[i]}: {unit_prefix}{val:.6f}{unit_suffix}" if unit_prefix == "$" else f"{labels[i]}: {unit_prefix}{val:.1f}{unit_suffix}"
        circles.append(
            f"<circle cx='{x:.1f}' cy='{y:.1f}' r='4' fill='{stroke}' stroke='#0b1020' stroke-width='2'>"
            f"<title>{html.escape(tip)}</title></circle>"
        )

    first_x = points[0].split(",")[0]
    last_x = points[-1].split(",")[0]
    polyline_pts = " ".join(points)
    area_pts = f"{first_x},{height - pad_y} {polyline_pts} {last_x},{height - pad_y}"

    grad_id = f"grad_{stroke.replace('#', '')}"
    return f"""
    <svg viewBox="0 0 {width} {height}" class="chart-svg" preserveAspectRatio="none" role="img">
      <defs>
        <linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="{stroke}" stop-opacity="0.32" />
          <stop offset="100%" stop-color="{stroke}" stop-opacity="0.02" />
        </linearGradient>
      </defs>
      <line x1="{pad_x}" y1="{pad_y}" x2="{width - pad_x}" y2="{pad_y}" stroke="#1e293b" stroke-dasharray="4 4" />
      <line x1="{pad_x}" y1="{height - pad_y}" x2="{width - pad_x}" y2="{height - pad_y}" stroke="#1e293b" />
      <polygon points="{area_pts}" fill="url(#{grad_id})" />
      <polyline points="{polyline_pts}" fill="none" stroke="{stroke}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" />
      {''.join(circles)}
    </svg>
    """


def generate_dashboard(reports_dir: str = "reports", output_file: str = "reports/dashboard.html") -> Path:
    rdir = Path(reports_dir)
    runs = _load_reports(rdir)
    out_path = Path(output_file)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not runs:
        out_path.write_text(
            "<!doctype html><html><body style='background:#0b1020;color:#e5e7eb;font-family:sans-serif;padding:40px;'>"
            "<h1>PreflightAI Dashboard</h1><p>No JSON reports found in reports/.</p></body></html>",
            encoding="utf-8",
        )
        return out_path

    latest = runs[0]
    verdict_label, is_ok = _normalize_verdict(latest.get("verdict", "UNKNOWN"))
    badge_color = "#10b981" if is_ok else "#ef4444"
    project = latest.get("project") or {}
    cost = latest.get("cost") or {}
    latency = latest.get("latency") or {}
    checks = latest.get("checks") or []
    latest_cost = float(cost.get("estimated_cost_usd") or 0.0)
    latest_max_cost = float(cost.get("max_cost_usd") or 0.0)
    avg_lat = latency.get("avg_latency_ms", 0)
    avg_lat_label = f"{avg_lat}ms" if avg_lat is not None else "-"
    max_obs = latency.get("max_observed_ms", 0)
    max_obs_label = f"{max_obs}ms" if max_obs is not None else "-"
    max_lim = latency.get("max_latency_ms", 0)
    max_lim_label = f"{max_lim}ms" if max_lim is not None else "-"

    passed_count = sum(1 for c in checks if c.get("passed"))
    total_checks = len(checks)
    pass_pct = int((passed_count / total_checks) * 100) if total_checks else 0

    recent_chronological = list(reversed(runs[:15]))
    chart_labels = [_format_ts(r["_timestamp"]) for r in recent_chronological]
    cost_values = [float((r.get("cost") or {}).get("estimated_cost_usd") or 0.0) for r in recent_chronological]
    latency_values = [float((r.get("latency") or {}).get("avg_latency_ms") or 0.0) for r in recent_chronological]

    cost_chart_svg = _build_svg_chart(cost_values, chart_labels, stroke="#38bdf8", unit_prefix="$")
    latency_chart_svg = _build_svg_chart(latency_values, chart_labels, stroke="#a78bfa", unit_suffix="ms")

    check_rows = []
    for c in checks:
        status_ok = c.get("passed", False)
        status_label = "PASS" if status_ok else "FAIL"
        status_color = "#10b981" if status_ok else "#ef4444"
        category = str(c.get("category", "")).upper()
        check_id = str(c.get("id", ""))
        details = "; ".join(c.get("errors") or []) or "OK"
        check_lat = c.get("latency_ms", 0)
        check_lat_label = f"{check_lat}ms" if check_lat is not None else "-"
        check_rows.append(
            f"""
            <tr class="check-row" data-category="{html.escape(category)}" data-status="{status_label}">
              <td><span class="pill">{html.escape(category)}</span></td>
              <td><code>{html.escape(check_id)}</code></td>
              <td><span class="status-tag" style="color:{status_color};border-color:{status_color}44;background:{status_color}18;">{status_label}</span></td>
              <td><code>{check_lat_label}</code></td>
              <td class="details-cell">{html.escape(details)}</td>
            </tr>
            """
        )

    history_rows = []
    for r in runs[:15]:
        r_label, r_ok = _normalize_verdict(r.get("verdict", ""))
        r_color = "#10b981" if r_ok else "#ef4444"
        r_cost = float((r.get("cost") or {}).get("estimated_cost_usd") or 0.0)
        r_lat = (r.get("latency") or {}).get("avg_latency_ms")
        lat_label = f"{r_lat}ms" if r_lat is not None else "-"
        history_rows.append(
            f"""
            <tr>
              <td><code>{html.escape(_format_ts(r['_timestamp']))}</code></td>
              <td><span class="status-tag" style="color:{r_color};border-color:{r_color}44;background:{r_color}18;">{html.escape(r_label)}</span></td>
              <td><code>${r_cost:.6f}</code></td>
              <td><code>{lat_label}</code></td>
              <td class="muted-cell"><code>{html.escape(r['_file'])}</code></td>
            </tr>
            """
        )

    page = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>PreflightAI — Cockpit</title>
  <style>
    :root {{
      --bg: #0b1020;
      --card: #121a30;
      --card-hover: #16203a;
      --border: #233055;
      --text: #e5e7eb;
      --muted: #94a3b8;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Inter, system-ui, -apple-system, sans-serif;
      background: radial-gradient(circle at top right, #162244 0%, var(--bg) 42%);
      color: var(--text);
      padding: 32px 20px 56px;
      min-height: 100vh;
    }}
    .wrap {{ max-width: 1080px; margin: 0 auto; }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 14px;
      margin-bottom: 24px;
    }}
    h1 {{ margin: 0; font-size: 1.65rem; letter-spacing: 0.2px; }}
    .sub {{ color: var(--muted); font-size: 0.9rem; margin-top: 6px; }}
    .badge {{
      padding: 8px 18px;
      border-radius: 999px;
      font-weight: 700;
      font-size: 0.88rem;
      letter-spacing: 0.04em;
      background: {badge_color}22;
      color: {badge_color};
      border: 1px solid {badge_color}66;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
      margin-bottom: 20px;
    }}
    .charts-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
      gap: 16px;
      margin-bottom: 20px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px;
      transition: background 0.15s ease, border-color 0.15s ease;
    }}
    .card:hover {{ background: var(--card-hover); border-color: #33487d; }}
    .label {{ color: var(--muted); font-size: 0.76rem; text-transform: uppercase; letter-spacing: 0.07em; }}
    .value {{ font-size: 1.55rem; font-weight: 700; margin-top: 8px; }}
    .meta {{ color: var(--muted); font-size: 0.83rem; margin-top: 6px; }}
    .progress {{
      margin-top: 10px;
      width: 100%;
      height: 6px;
      background: #1e293b;
      border-radius: 999px;
      overflow: hidden;
    }}
    .progress-bar {{
      height: 100%;
      width: {pass_pct}%;
      background: {badge_color};
      border-radius: 999px;
    }}
    .chart-header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      margin-bottom: 10px;
    }}
    .chart-title {{ font-size: 0.95rem; font-weight: 600; }}
    .chart-range {{ font-size: 0.78rem; color: var(--muted); }}
    .chart-svg {{ width: 100%; height: 120px; display: block; }}
    .chart-empty {{ color: var(--muted); font-size: 0.88rem; padding: 36px 0; text-align: center; }}
    section {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px;
      margin-bottom: 20px;
      overflow-x: auto;
    }}
    .section-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 14px;
    }}
    h2 {{ margin: 0; font-size: 1.05rem; }}
    .controls {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }}
    .filter-btn {{
      background: #0f172a;
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 5px 10px;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    .filter-btn:hover {{ color: var(--text); border-color: #3b5391; }}
    .filter-btn.active {{
      background: #1d4ed82e;
      color: #93c5fd;
      border-color: #3b82f688;
    }}
    .search-input {{
      background: #0f172a;
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 10px;
      font-size: 0.82rem;
      min-width: 170px;
      outline: none;
    }}
    .search-input:focus {{ border-color: #3b82f6; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 0.89rem; }}
    th, td {{ text-align: left; padding: 11px 8px; border-bottom: 1px solid var(--border); }}
    th {{ color: var(--muted); font-weight: 600; font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.04em; }}
    tbody tr:hover {{ background: #16203a; }}
    code {{ background: #0f172a; padding: 2px 6px; border-radius: 6px; font-size: 0.84em; }}
    .pill {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      background: #1e293b;
      color: #cbd5e1;
      font-size: 0.74rem;
      font-weight: 600;
      letter-spacing: 0.03em;
    }}
    .status-tag {{
      display: inline-block;
      padding: 2px 9px;
      border-radius: 999px;
      border: 1px solid transparent;
      font-size: 0.76rem;
      font-weight: 700;
    }}
    .details-cell {{ color: #cbd5e1; }}
    .muted-cell {{ color: var(--muted); }}
    .empty-filter {{
      display: none;
      text-align: center;
      color: var(--muted);
      padding: 18px 0 6px;
      font-size: 0.88rem;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div>
        <h1>✈️ PreflightAI — Cockpit</h1>
        <div class="sub">
          Project: <strong>{html.escape(str(project.get('name', '-')))}</strong>
          ({html.escape(str(project.get('version', '-')))}) · Latest run: <code>{html.escape(_format_ts(latest['_timestamp']))}</code>
        </div>
      </div>
      <div class="badge">{html.escape(verdict_label)}</div>
    </header>

    <div class="grid">
      <div class="card">
        <div class="label">Checks Passed</div>
        <div class="value">{passed_count}/{total_checks}</div>
        <div class="meta">{pass_pct}% pass rate (QA &amp; Security)</div>
        <div class="progress"><div class="progress-bar"></div></div>
      </div>
      <div class="card">
        <div class="label">Estimated Cost</div>
        <div class="value">${latest_cost:.6f}</div>
        <div class="meta">Limit: ${latest_max_cost:.6f}</div>
      </div>
      <div class="card">
        <div class="label">Avg Latency</div>
        <div class="value">{avg_lat_label}</div>
        <div class="meta">Max: {max_obs_label} / Limit: {max_lim_label}</div>
      </div>
      <div class="card">
        <div class="label">Saved Runs</div>
        <div class="value">{len(runs)}</div>
        <div class="meta">Tracked in <code>reports/</code></div>
      </div>
    </div>

    <div class="charts-grid">
      <div class="card">
        <div class="chart-header">
          <div class="chart-title">Cost Trend (USD)</div>
          <div class="chart-range">Last {len(recent_chronological)} runs · peak ${max(cost_values):.6f}</div>
        </div>
        {cost_chart_svg}
      </div>
      <div class="card">
        <div class="chart-header">
          <div class="chart-title">Avg Latency Trend (ms)</div>
          <div class="chart-range">Last {len(recent_chronological)} runs · peak {max(latency_values):.1f}ms</div>
        </div>
        {latency_chart_svg}
      </div>
    </div>

    <section>
      <div class="section-top">
        <h2>Latest Run Checklist</h2>
        <div class="controls">
          <button class="filter-btn active" data-group="status" data-val="ALL">All Status</button>
          <button class="filter-btn" data-group="status" data-val="PASS">PASS</button>
          <button class="filter-btn" data-group="status" data-val="FAIL">FAIL</button>
          <button class="filter-btn active" data-group="category" data-val="ALL">All Types</button>
          <button class="filter-btn" data-group="category" data-val="QA">QA</button>
          <button class="filter-btn" data-group="category" data-val="SECURITY">SECURITY</button>
          <input id="searchInput" class="search-input" type="text" placeholder="Search id or details..." />
        </div>
      </div>
      <table>
        <thead>
          <tr><th>Category</th><th>ID</th><th>Status</th><th>Latency</th><th>Details</th></tr>
        </thead>
        <tbody id="checksBody">
          {''.join(check_rows)}
        </tbody>
      </table>
      <div id="emptyFilter" class="empty-filter">No checks match the selected filters.</div>
    </section>

    <section>
      <div class="section-top">
        <h2>Recent History</h2>
      </div>
      <table>
        <thead>
          <tr><th>Timestamp</th><th>Verdict</th><th>Cost</th><th>Avg Latency</th><th>File</th></tr>
        </thead>
        <tbody>
          {''.join(history_rows)}
        </tbody>
      </table>
    </section>
  </div>

  <script>
    const state = {{ status: "ALL", category: "ALL", query: "" }};
    const rows = Array.from(document.querySelectorAll(".check-row"));
    const emptyMsg = document.getElementById("emptyFilter");
    const searchInput = document.getElementById("searchInput");

    function applyFilters() {{
      let visible = 0;
      const q = state.query.trim().toLowerCase();
      rows.forEach((row) => {{
        const matchStatus = state.status === "ALL" || row.dataset.status === state.status;
        const matchCategory = state.category === "ALL" || row.dataset.category === state.category;
        const matchQuery = !q || row.textContent.toLowerCase().includes(q);
        const show = matchStatus && matchCategory && matchQuery;
        row.style.display = show ? "" : "none";
        if (show) visible += 1;
      }});
      emptyMsg.style.display = visible === 0 ? "block" : "none";
    }}

    document.querySelectorAll(".filter-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        const group = btn.dataset.group;
        state[group] = btn.dataset.val;
        document.querySelectorAll(`.filter-btn[data-group="${{group}}"]`).forEach((b) => {{
          b.classList.toggle("active", b === btn);
        }});
        applyFilters();
      }});
    }});

    searchInput.addEventListener("input", (e) => {{
      state.query = e.target.value;
      applyFilters();
    }});
  </script>
</body>
</html>
"""
    out_path.write_text(page, encoding="utf-8")
    return out_path


if __name__ == "__main__":
    path = generate_dashboard()
    print(f"Dashboard generated at: {path}")