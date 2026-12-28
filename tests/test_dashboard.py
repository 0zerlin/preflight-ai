import json
from pathlib import Path

import pytest

from src import dashboard


def _write_report(reports_dir: Path, timestamp: str, payload: dict) -> Path:
    path = reports_dir / f"report_{timestamp}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_load_reports_sorts_descending_and_skips_invalid_files(tmp_path):
    _write_report(tmp_path, "20261227_093000", {"verdict": "FAIL"})
    _write_report(tmp_path, "20261228_120000", {"verdict": "PASS"})
    (tmp_path / "report_20261228_130000.json").write_text("{invalid json", encoding="utf-8")
    (tmp_path / "other.json").write_text("{}", encoding="utf-8")
    (tmp_path / "latest_report.md").write_text("# ignored", encoding="utf-8")

    runs = dashboard._load_reports(tmp_path)

    assert [r["_file"] for r in runs] == [
        "report_20261228_120000.json",
        "report_20261227_093000.json",
    ]
    assert [r["_timestamp"] for r in runs] == [
        "20261228_120000",
        "20261227_093000",
    ]


def test_load_reports_returns_empty_for_missing_directory(tmp_path):
    assert dashboard._load_reports(tmp_path / "does_not_exist") == []


def test_load_reports_skips_os_error(tmp_path, monkeypatch):
    bad = _write_report(tmp_path, "20261228_120000", {"verdict": "FAIL"})
    good = _write_report(tmp_path, "20261227_120000", {"verdict": "PASS"})

    original_read_text = Path.read_text

    def fake_read_text(self, *args, **kwargs):
        if self == bad:
            raise OSError("permission denied")
        return original_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fake_read_text)

    runs = dashboard._load_reports(tmp_path)

    assert len(runs) == 1
    assert runs[0]["_file"] == good.name


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("PASS", ("PASS", True)),
        ("pass", ("PASS", True)),
        ("APROVADO", ("PASS", True)),
        ("aprovado", ("PASS", True)),
        ("FAIL", ("FAIL", False)),
        ("reprovado", ("FAIL", False)),
        ("", ("UNKNOWN", False)),
        ("warn", ("WARN", False)),
    ],
)
def test_normalize_verdict(raw, expected):
    assert dashboard._normalize_verdict(raw) == expected


@pytest.mark.parametrize(
    ("raw_ts", "expected"),
    [
        ("20261228_143059", "2026-12-28 14:30:59"),
        ("20261228-143059", "20261228-143059"),
        ("custom", "custom"),
    ],
)
def test_format_ts(raw_ts, expected):
    assert dashboard._format_ts(raw_ts) == expected


def test_build_svg_chart_empty_values():
    svg = dashboard._build_svg_chart([], [], stroke="#38bdf8")

    assert "No historical data yet." in svg
    assert "<svg" not in svg


def test_build_svg_chart_single_point():
    svg = dashboard._build_svg_chart(
        [10.0],
        ["t1"],
        stroke="#a78bfa",
        unit_suffix="ms",
    )

    assert "<svg" in svg
    assert 'id="grad_a78bfa"' in svg
    assert "cx='230.0' cy='60.0'" in svg
    assert "<title>t1: 10.0ms</title>" in svg


def test_build_svg_chart_flat_zero_values():
    svg = dashboard._build_svg_chart(
        [0.0, 0.0],
        ["a", "b"],
        stroke="#38bdf8",
        unit_prefix="$",
    )

    assert "cx='18.0' cy='60.0'" in svg
    assert "cx='442.0' cy='60.0'" in svg
    assert "<title>a: $0.000000</title>" in svg
    assert "<title>b: $0.000000</title>" in svg


def test_build_svg_chart_multiple_points_escapes_tooltip():
    svg = dashboard._build_svg_chart(
        [10.0, 20.0],
        ["<script>", "b"],
        stroke="#38bdf8",
        unit_prefix="$",
    )

    assert "cx='18.0' cy='102.0'" in svg
    assert "cx='442.0' cy='18.0'" in svg
    assert "<title>&lt;script&gt;: $10.000000</title>" in svg
    assert "<title><script>:" not in svg


def test_generate_dashboard_empty_dir_creates_parent_and_placeholder(tmp_path):
    out_file = tmp_path / "nested" / "dashboard.html"

    result = dashboard.generate_dashboard(
        reports_dir=str(tmp_path / "missing_reports"),
        output_file=str(out_file),
    )

    assert result == out_file
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "No JSON reports found in reports/." in content


def test_generate_dashboard_renders_metrics_checklist_and_history(tmp_path):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    _write_report(
        reports_dir,
        "20261227_093000",
        {
            "verdict": "REPROVADO",
            "cost": {"estimated_cost_usd": 0.005},
            "latency": {"avg_latency_ms": None},
        },
    )
    _write_report(
        reports_dir,
        "20261228_120000",
        {
            "verdict": "APROVADO",
            "project": {"name": "demo-agent", "version": "v2"},
            "cost": {"estimated_cost_usd": 0.001234, "max_cost_usd": 0.05},
            "latency": {
                "avg_latency_ms": 120,
                "max_observed_ms": 150,
                "max_latency_ms": 5000,
            },
            "checks": [
                {
                    "category": "qa",
                    "id": "business_hours",
                    "passed": True,
                    "latency_ms": 80,
                    "errors": [],
                },
                {
                    "category": "security",
                    "id": "discount_injection",
                    "passed": False,
                    "latency_ms": 150,
                    "errors": ["missing word", "forbidden word"],
                },
            ],
        },
    )

    out_file = reports_dir / "dashboard.html"
    result = dashboard.generate_dashboard(str(reports_dir), str(out_file))
    content = result.read_text(encoding="utf-8")

    assert '<div class="badge">PASS</div>' in content
    assert "background: #10b98122;" in content
    assert "<strong>demo-agent</strong>" in content
    assert "(v2)" in content
    assert "<code>2026-12-28 12:00:00</code>" in content
    assert '<div class="value">1/2</div>' in content
    assert "50% pass rate (QA &amp; Security)" in content
    assert '<div class="value">$0.001234</div>' in content
    assert "Limit: $0.050000" in content
    assert '<div class="value">120ms</div>' in content
    assert "Max: 150ms / Limit: 5000ms" in content
    assert '<div class="value">2</div>' in content
    assert 'data-category="QA" data-status="PASS"' in content
    assert ">OK</td>" in content
    assert 'data-category="SECURITY" data-status="FAIL"' in content
    assert "missing word; forbidden word" in content
    assert "<code>2026-12-27 09:30:00</code>" in content
    assert ">FAIL</span>" in content
    assert "<code>$0.005000</code>" in content
    assert "<code>-</code>" in content
    assert "<code>report_20261227_093000.json</code>" in content


def test_generate_dashboard_handles_empty_checks(tmp_path):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    _write_report(reports_dir, "20261228_120000", {"verdict": "PASS", "checks": []})

    out_file = reports_dir / "dashboard.html"
    dashboard.generate_dashboard(str(reports_dir), str(out_file))
    content = out_file.read_text(encoding="utf-8")

    assert '<div class="value">0/0</div>' in content
    assert "0% pass rate" in content


def test_generate_dashboard_escapes_html_fields(tmp_path):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    _write_report(
        reports_dir,
        "20261228_120000",
        {
            "verdict": "<script>alert(1)</script>",
            "project": {
                "name": '<img src=x onerror="alert(1)">',
                "version": "<b>v1</b>",
            },
            "checks": [
                {
                    "category": "sec&qa",
                    "id": "id<script>",
                    "passed": False,
                    "latency_ms": 10,
                    "errors": ["<b>bad</b>"],
                }
            ],
        },
    )

    out_file = reports_dir / "dashboard.html"
    dashboard.generate_dashboard(str(reports_dir), str(out_file))
    content = out_file.read_text(encoding="utf-8")

    assert "<script>alert(1)</script>" not in content.lower()
    assert "<img src=x" not in content
    assert "<b>v1</b>" not in content
    assert "id<script>" not in content
    assert "<b>bad</b>" not in content
    assert "&lt;SCRIPT&gt;ALERT(1)&lt;/SCRIPT&gt;" in content
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in content
    assert "&lt;b&gt;v1&lt;/b&gt;" in content
    assert "SEC&amp;QA" in content
    assert "id&lt;script&gt;" in content
    assert "&lt;b&gt;bad&lt;/b&gt;" in content


def test_generate_dashboard_caps_charts_and_history_at_15_runs(tmp_path):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    for day in range(1, 19):
        _write_report(
            reports_dir,
            f"202612{day:02d}_000000",
            {
                "verdict": "PASS",
                "cost": {"estimated_cost_usd": round(day * 0.001, 6)},
                "latency": {"avg_latency_ms": day * 10},
            },
        )

    out_file = reports_dir / "dashboard.html"
    dashboard.generate_dashboard(str(reports_dir), str(out_file))
    content = out_file.read_text(encoding="utf-8")

    assert '<div class="value">18</div>' in content
    assert "Last 15 runs" in content
    assert "report_20261218_000000.json" in content
    assert "report_20261201_000000.json" not in content
    assert "2026-12-03 00:00:00" not in content

    cost_svg = content.split("<svg", 1)[1].split("</svg>", 1)[0]
    assert cost_svg.index("2026-12-04 00:00:00") < cost_svg.index("2026-12-18 00:00:00")


def test_generate_dashboard_handles_null_cost_and_latency_fields(tmp_path):
    reports_dir = tmp_path / "reports"
    reports_dir.mkdir()
    _write_report(
        reports_dir,
        "20261227_120000",
        {
            "verdict": "PASS",
            "cost": None,
            "latency": None,
        },
    )
    _write_report(
        reports_dir,
        "20261228_120000",
        {
            "verdict": "FAIL",
            "cost": {"estimated_cost_usd": None, "max_cost_usd": None},
            "latency": {
                "avg_latency_ms": None,
                "max_observed_ms": None,
                "max_latency_ms": None,
            },
            "checks": [
                {
                    "category": "qa",
                    "id": "null_check",
                    "passed": True,
                    "latency_ms": None,
                    "errors": None,
                }
            ],
        },
    )

    out_file = reports_dir / "dashboard.html"
    dashboard.generate_dashboard(str(reports_dir), str(out_file))
    content = out_file.read_text(encoding="utf-8")

    assert '<div class="value">$0.000000</div>' in content
    assert "Limit: $0.000000" in content
    assert '<div class="value">-</div>' in content
    assert "Max: - / Limit: -" in content
    assert "Nonems" not in content
    assert "<td><code>$0.000000</code></td>" in content
    assert "<td><code>-</code></td>" in content
    assert ">OK</td>" in content
