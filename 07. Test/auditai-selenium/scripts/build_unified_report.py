from __future__ import annotations

import html
import json
from collections import Counter
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
RESULTS = REPORTS / "results.json"
OUTPUT = REPORTS / "reporte_unificado.html"

COLORS = {
    "passed": "#16a34a",
    "failed": "#dc2626",
    "skipped": "#64748b",
    "error": "#7c3aed",
    "xfailed": "#64748b",
    "xpassed": "#0ea5e9",
}

GLOBAL_RESULT_COLORS = {
    "PASADAS": "#16a34a",
    "FALLADAS": "#dc2626",
    "SALTADAS": "#64748b",
}

REQUIREMENT_COLORS = {
    "RF01": "#1f77b4",
    "RF02": "#ff7f0e",
    "RF03": "#2ca02c",
    "RF04": "#d62728",
    "RF05": "#9467bd",
    "RF06": "#8c564b",
    "RF07": "#e377c2",
    "RF08": "#7f7f7f",
    "RF09": "#17becf",
}

TRACEABILITY = {
    "CP01": {
        "requirements": "RF04, RF08",
        "use_cases": ["CU02", "CU06"],
        "description": "Validar el inicio de sesion y restricciones de control de acceso por roles.",
    },
    "CP02": {
        "requirements": "RF01, RF02, RF03",
        "use_cases": ["CU01"],
        "description": "Comprobar la visualizacion de las seis muestras procesadas y los resultados de la evaluacion de las nueve bandejas de ingredientes.",
    },
    "CP03": {
        "requirements": "RF03, RF05",
        "use_cases": ["CU01", "CU03"],
        "description": "Comprobar la visualizacion del reporte con estado INCIDENTE y la bandeja de ingrediente afectada.",
    },
    "CP04": {
        "requirements": "RF01, RF03, RF05",
        "use_cases": ["CU01.2", "CU03"],
        "description": "Comprobar la visualizacion de la auditoria con estado NO VIDEO.",
    },
    "CP05": {
        "requirements": "RF05",
        "use_cases": ["CU03", "CU03.1"],
        "description": "Comprobar la visualizacion del dashboard y la aplicacion de filtros de busqueda.",
    },
    "CP06": {
        "requirements": "RF09",
        "use_cases": ["CU04.1"],
        "description": "Comprobar la carga y reproduccion de video por muestra y el funcionamiento de los controles.",
    },
    "CP07": {
        "requirements": "RF07",
        "use_cases": ["CU04"],
        "description": "Verificar la revision manual del reporte sin modificar los resultados.",
    },
    "CP08": {
        "requirements": "RF07, RF09",
        "use_cases": ["CU04", "CU04.1"],
        "description": "Verificar la correccion manual de un reporte y la actualizacion del dashboard.",
    },
    "CP09": {
        "requirements": "RF06",
        "use_cases": ["CU05"],
        "description": "Validar la generacion y descarga de un reporte de acuerdo a los filtros aplicados.",
    },
    "CP10": {
        "requirements": "RF01",
        "use_cases": ["CU01"],
        "description": "Comprueba la ejecucion manual de una auditoria como medida de contingencia cuando el procesamiento automatico del video no se completa correctamente.",
    },
}


def pct(value: int, total: int) -> float:
    return 0 if total == 0 else round(value * 100 / total, 1)


def conic(counter: Counter, keys: list[str]) -> str:
    total = sum(counter.values()) or 1
    start = 0.0
    parts = []
    for key in keys:
        value = counter.get(key, 0)
        if not value:
            continue
        end = start + (value / total * 100)
        parts.append(f"{COLORS.get(key, '#94a3b8')} {start:.2f}% {end:.2f}%")
        start = end
    return ", ".join(parts) or "#e2e8f0 0% 100%"


def conic_entries(entries: list[tuple[str, int]]) -> str:
    total = sum(value for _, value in entries) or 1
    start = 0.0
    parts = []
    for key, value in entries:
        if not value:
            continue
        end = start + (value / total * 100)
        parts.append(f"{GLOBAL_RESULT_COLORS[key]} {start:.2f}% {end:.2f}%")
        start = end
    return ", ".join(parts) or "#e2e8f0 0% 100%"


def cp_marker(test: dict) -> str:
    keywords = test.get("keywords", []) or []
    for keyword in keywords:
        if keyword.startswith("cp") and len(keyword) == 4:
            return keyword.upper()
    nodeid = test.get("nodeid", "")
    for part in nodeid.split("/"):
        if "test_cp" in part:
            return part.split("test_")[-1].split("_")[0].upper()
    return "SIN CP"


def worst_outcome(outcomes: list[str]) -> str:
    priority = ["failed", "error", "xpassed", "skipped", "xfailed", "passed"]
    for outcome in priority:
        if outcome in outcomes:
            return outcome
    return outcomes[0] if outcomes else "error"


def cp_outcomes(tests: list[dict]) -> dict[str, str]:
    grouped: dict[str, list[str]] = {}
    for test in tests:
        grouped.setdefault(cp_marker(test), []).append(test.get("outcome", "error"))
    return {cp: worst_outcome(outcomes) for cp, outcomes in grouped.items()}


def requirements_for(cp: str) -> list[str]:
    return [item.strip() for item in TRACEABILITY[cp]["requirements"].split(",")]


def build_use_case_map() -> dict[str, list[str]]:
    items: dict[str, list[str]] = {}
    for cp, meta in TRACEABILITY.items():
        for use_case in meta["use_cases"]:
            items.setdefault(use_case, []).append(cp)
    return items


def build_requirement_map() -> dict[str, list[str]]:
    items: dict[str, list[str]] = {}
    for cp in TRACEABILITY:
        for requirement in requirements_for(cp):
            items.setdefault(requirement, []).append(cp)
    return items


def build_cp_chips(cps: list[str], cp_statuses: dict[str, str]) -> str:
    return "".join(
        f"<span class='cp-chip {html.escape(cp_statuses.get(cp, 'error'))}' title='{html.escape(TRACEABILITY[cp]['description'])}'>"
        f"{html.escape(cp)}</span>"
        for cp in cps
    )


def build_stacked_rows(groups: dict[str, list[str]], cp_statuses: dict[str, str]) -> str:
    order = ["passed", "failed", "skipped", "error", "xfailed", "xpassed"]
    rows = []
    for label, cps in sorted(groups.items()):
        total = len(cps)
        counts = Counter(cp_statuses.get(cp, "error") for cp in cps)
        passed = counts.get("passed", 0)
        segments = []
        for outcome in order:
            value = counts.get(outcome, 0)
            if not value:
                continue
            width = pct(value, total)
            segments.append(
                f"<div class='stack-segment {html.escape(outcome)}' style='width:{width}%;' "
                f"title='{html.escape(outcome.upper())}: {value}'>{value}</div>"
            )
        rows.append(
            "<div class='stack-row'>"
            f"<div class='stack-head'><strong>{html.escape(label)}</strong><span>{passed}/{total} CP aprobados</span></div>"
            f"<div class='stack-track'>{''.join(segments)}</div>"
            f"<div class='cp-chips'>{build_cp_chips(cps, cp_statuses)}</div>"
            "</div>"
        )
    return "".join(rows)


def build_rf_cu_matrix(cp_statuses: dict[str, str]) -> str:
    requirements = sorted(build_requirement_map())
    use_cases = sorted(build_use_case_map())
    header = "".join(f"<th>{html.escape(requirement)}</th>" for requirement in requirements)
    rows = []
    for use_case in use_cases:
        cells = []
        for requirement in requirements:
            cps = [
                cp
                for cp, meta in TRACEABILITY.items()
                if use_case in meta["use_cases"] and requirement in requirements_for(cp)
            ]
            intensity = min(len(cps), 3)
            content = build_cp_chips(cps, cp_statuses) if cps else "<span class='empty-cell'>-</span>"
            cells.append(f"<td class='heat heat-{intensity}'>{content}</td>")
        rows.append(f"<tr><th>{html.escape(use_case)}</th>{''.join(cells)}</tr>")
    return (
        "<table class='matrix-table'>"
        f"<thead><tr><th>CU / RF</th>{header}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody>"
        "</table>"
    )


def build_cp_scope_chart() -> str:
    rows = []
    max_value = max(
        max(len(requirements_for(cp)), len(TRACEABILITY[cp]["use_cases"]))
        for cp in TRACEABILITY
    )
    for cp, meta in sorted(TRACEABILITY.items()):
        rf_count = len(requirements_for(cp))
        cu_count = len(meta["use_cases"])
        rf_width = pct(rf_count, max_value)
        cu_width = pct(cu_count, max_value)
        rows.append(
            "<div class='scope-row'>"
            f"<strong>{html.escape(cp)}</strong>"
            "<div class='scope-bars'>"
            f"<div><span>RF</span><div class='scope-track'><div class='scope-fill rf-fill' style='width:{rf_width}%;'>{rf_count}</div></div></div>"
            f"<div><span>CU</span><div class='scope-track'><div class='scope-fill cu-fill' style='width:{cu_width}%;'>{cu_count}</div></div></div>"
            "</div>"
            "</div>"
        )
    return "".join(rows)


def build_requirement_pie() -> tuple[str, str]:
    counts = Counter()
    for cp in TRACEABILITY:
        for requirement in requirements_for(cp):
            counts[requirement] += 1

    total = sum(counts.values()) or 1
    start = 0.0
    parts = []
    legend = []
    for requirement, value in sorted(counts.items()):
        color = REQUIREMENT_COLORS[requirement]
        end = start + (value / total * 100)
        parts.append(f"{color} {start:.2f}% {end:.2f}%")
        start = end
        legend.append(
            f"<li><span style='background:{color}'></span>{html.escape(requirement)}: "
            f"{value} vinculos CP-RF ({pct(value, total)}%)</li>"
        )
    return ", ".join(parts), "".join(legend)


def evenly_spaced(items: list[str], top: int, bottom: int) -> dict[str, int]:
    if len(items) == 1:
        return {items[0]: (top + bottom) // 2}
    step = (bottom - top) / (len(items) - 1)
    return {item: round(top + index * step) for index, item in enumerate(items)}


def build_traceability_graph(cp_statuses: dict[str, str]) -> str:
    requirements = sorted(build_requirement_map())
    use_cases = sorted(build_use_case_map())
    cps = sorted(TRACEABILITY)

    rf_y = evenly_spaced(requirements, 82, 638)
    cu_y = evenly_spaced(use_cases, 82, 638)
    cp_y = evenly_spaced(cps, 82, 638)
    x_rf, x_cu, x_cp = 78, 510, 942
    node_w, node_h = 104, 32

    rf_cu_edges: dict[tuple[str, str], set[str]] = {}
    cu_cp_edges: dict[tuple[str, str], set[str]] = {}
    for cp, meta in TRACEABILITY.items():
        for use_case in meta["use_cases"]:
            cu_cp_edges.setdefault((use_case, cp), set()).add(cp)
            for requirement in requirements_for(cp):
                rf_cu_edges.setdefault((requirement, use_case), set()).add(cp)

    lines = []
    for (requirement, use_case), linked_cps in sorted(rf_cu_edges.items()):
        color = REQUIREMENT_COLORS[requirement]
        lines.append(
            f"<path d='M {x_rf + node_w} {rf_y[requirement]} C 270 {rf_y[requirement]}, 318 {cu_y[use_case]}, {x_cu} {cu_y[use_case]}' "
            f"stroke='{color}' stroke-width='2' fill='none' opacity='.34'>"
            f"<title>{html.escape(requirement)} -> {html.escape(use_case)} via {html.escape(', '.join(sorted(linked_cps)))}</title>"
            "</path>"
        )
    for (use_case, cp), linked_cps in sorted(cu_cp_edges.items()):
        outcome = cp_statuses.get(cp, "error")
        color = COLORS.get(outcome, "#64748b")
        lines.append(
            f"<path d='M {x_cu + node_w} {cu_y[use_case]} C 704 {cu_y[use_case]}, 746 {cp_y[cp]}, {x_cp} {cp_y[cp]}' "
            f"stroke='{color}' stroke-width='2' fill='none' opacity='.45'>"
            f"<title>{html.escape(use_case)} -> {html.escape(cp)} via {html.escape(', '.join(sorted(linked_cps)))}</title>"
            "</path>"
        )

    nodes = []
    for requirement in requirements:
        y = rf_y[requirement] - node_h / 2
        color = REQUIREMENT_COLORS[requirement]
        nodes.append(
            f"<g><rect x='{x_rf}' y='{y}' width='{node_w}' height='{node_h}' rx='8' fill='{color}' />"
            f"<text x='{x_rf + node_w / 2}' y='{rf_y[requirement] + 5}' text-anchor='middle'>{html.escape(requirement)}</text></g>"
        )
    for use_case in use_cases:
        y = cu_y[use_case] - node_h / 2
        nodes.append(
            f"<g><rect x='{x_cu}' y='{y}' width='{node_w}' height='{node_h}' rx='8' fill='#0f766e' />"
            f"<text x='{x_cu + node_w / 2}' y='{cu_y[use_case] + 5}' text-anchor='middle'>{html.escape(use_case)}</text></g>"
        )
    for cp in cps:
        y = cp_y[cp] - node_h / 2
        outcome = cp_statuses.get(cp, "error")
        color = COLORS.get(outcome, "#64748b")
        nodes.append(
            f"<g><rect x='{x_cp}' y='{y}' width='{node_w}' height='{node_h}' rx='8' fill='{color}' />"
            f"<text x='{x_cp + node_w / 2}' y='{cp_y[cp] + 5}' text-anchor='middle'>{html.escape(cp)}</text>"
            f"<title>{html.escape(TRACEABILITY[cp]['description'])}</title></g>"
        )

    return (
        "<div class='graph-scroll'>"
        "<svg class='traceability-graph' viewBox='0 0 1120 720' role='img' aria-label='Trazabilidad entre requisitos funcionales, casos de uso y casos de prueba'>"
        "<text class='graph-title' x='130' y='36' text-anchor='middle'>Requisitos funcionales</text>"
        "<text class='graph-title' x='562' y='36' text-anchor='middle'>Casos de uso</text>"
        "<text class='graph-title' x='994' y='36' text-anchor='middle'>Casos de prueba</text>"
        f"<g class='graph-lines'>{''.join(lines)}</g>"
        f"<g class='graph-nodes'>{''.join(nodes)}</g>"
        "</svg>"
        "</div>"
    )


def main() -> None:
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    tests = data.get("tests", [])
    result_counts = Counter(test.get("outcome", "error") for test in tests)
    cp_statuses = cp_outcomes(tests)
    total = len(tests)
    passed_count = result_counts.get("passed", 0)
    failed_count = result_counts.get("failed", 0) + result_counts.get("error", 0) + result_counts.get("xpassed", 0)
    skipped_count = result_counts.get("skipped", 0) + result_counts.get("xfailed", 0)
    global_entries = [
        ("PASADAS", passed_count),
        ("FALLADAS", failed_count),
        ("SALTADAS", skipped_count),
    ]
    passed_percent = pct(passed_count, total)

    rows = []
    for test in tests:
        outcome = test.get("outcome", "error")
        nodeid = test.get("nodeid", "")
        cp = cp_marker(test)
        duration = test.get("duration", 0)
        call = test.get("call", {}) or {}
        message = call.get("longrepr") or test.get("setup", {}).get("longrepr") or ""
        rows.append(
            "<tr>"
            f"<td><span class='pill {outcome}'>{html.escape(outcome.upper())}</span></td>"
            f"<td>{html.escape(cp)}</td>"
            f"<td>{html.escape(nodeid)}</td>"
            f"<td>{duration:.2f}s</td>"
            f"<td><pre>{html.escape(str(message))}</pre></td>"
            "</tr>"
        )

    result_legend = "\n".join(
        f"<li><span style='background:{GLOBAL_RESULT_COLORS[label]}'></span>{label}: "
        f"{value} ({pct(value, total)}%)</li>"
        for label, value in global_entries
    )
    requirement_pie, requirement_pie_legend = build_requirement_pie()
    traceability_graph = build_traceability_graph(cp_statuses)

    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    html_doc = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Reporte E2E AuditAI</title>
  <style>
    body {{ margin: 0; font-family: Arial, sans-serif; background: #f8fafc; color: #0f172a; }}
    header {{ background: #0f172a; color: white; padding: 28px 36px; }}
    main {{ padding: 28px 36px 48px; }}
    h1 {{ margin: 0 0 8px; font-size: 28px; }}
    h2 {{ margin: 0 0 18px; font-size: 18px; }}
    .meta {{ color: #cbd5e1; font-size: 14px; }}
    .grid {{ display: grid; grid-template-columns: repeat(2, minmax(260px, 1fr)); gap: 18px; margin-bottom: 24px; }}
    .panel {{ background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px; box-shadow: 0 1px 2px rgba(15, 23, 42, .05); }}
    .pie {{ width: 190px; height: 190px; border-radius: 50%; margin: 4px auto 18px; }}
    .pie-wrap {{ position: relative; width: 190px; height: 190px; margin: 4px auto 18px; }}
    .pie-wrap .pie {{ margin: 0; }}
    .pie-center {{ position: absolute; inset: 43px; border-radius: 50%; background: white; display: flex; flex-direction: column; align-items: center; justify-content: center; box-shadow: inset 0 0 0 1px #e2e8f0; }}
    .pie-center strong {{ font-size: 28px; line-height: 1; }}
    .pie-center span {{ margin-top: 5px; color: #475569; font-size: 11px; font-weight: 700; }}
    .result-pie {{ background: conic-gradient({conic_entries(global_entries)}); }}
    .requirement-pie {{ background: conic-gradient({requirement_pie}); }}
    .legend {{ list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }}
    .legend li {{ display: flex; align-items: center; gap: 8px; font-size: 14px; }}
    .legend span {{ width: 12px; height: 12px; border-radius: 3px; display: inline-block; }}
    .stack-chart {{ display: grid; gap: 14px; }}
    .stack-row {{ display: grid; gap: 7px; }}
    .stack-head {{ display: flex; justify-content: space-between; gap: 12px; font-size: 13px; color: #475569; }}
    .stack-head strong {{ color: #0f172a; font-size: 14px; }}
    .stack-track {{ display: flex; height: 28px; border-radius: 6px; background: #e2e8f0; overflow: hidden; }}
    .stack-segment {{ display: flex; align-items: center; justify-content: center; min-width: 24px; color: white; font-size: 12px; font-weight: 700; }}
    .cp-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .cp-chip {{ display: inline-flex; border-radius: 999px; padding: 3px 8px; color: white; font-size: 11px; font-weight: 700; }}
    .cp-chip.passed {{ background: #16a34a; }}
    .cp-chip.failed {{ background: #dc2626; }}
    .cp-chip.skipped {{ background: #f59e0b; }}
    .cp-chip.error {{ background: #7c3aed; }}
    .trace-grid {{ display: grid; grid-template-columns: minmax(320px, 640px); gap: 18px; margin-bottom: 24px; }}
    .traceability-panel {{ margin-bottom: 24px; }}
    .graph-scroll {{ overflow-x: auto; padding-bottom: 4px; }}
    .traceability-graph {{ width: 100%; min-width: 1040px; height: auto; display: block; background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; }}
    .traceability-graph text {{ fill: white; font-size: 13px; font-weight: 700; font-family: Arial, sans-serif; }}
    .traceability-graph .graph-title {{ fill: #334155; font-size: 15px; }}
    .scope-chart {{ display: grid; gap: 11px; }}
    .scope-row {{ display: grid; grid-template-columns: 48px 1fr; align-items: center; gap: 10px; }}
    .scope-row strong {{ font-size: 13px; }}
    .scope-bars {{ display: grid; gap: 5px; }}
    .scope-bars > div {{ display: grid; grid-template-columns: 28px 1fr; align-items: center; gap: 7px; font-size: 11px; color: #475569; }}
    .scope-track {{ height: 18px; border-radius: 5px; background: #e2e8f0; overflow: hidden; }}
    .scope-fill {{ height: 100%; display: flex; align-items: center; justify-content: flex-end; padding-right: 6px; box-sizing: border-box; color: white; font-size: 11px; font-weight: 700; }}
    .rf-fill {{ background: #2563eb; }}
    .cu-fill {{ background: #0f766e; }}
    .matrix-table {{ table-layout: fixed; }}
    .matrix-table th, .matrix-table td {{ text-align: center; vertical-align: middle; }}
    .matrix-table td {{ height: 54px; }}
    .heat-0 {{ background: #f8fafc; }}
    .heat-1 {{ background: #ecfeff; }}
    .heat-2 {{ background: #cffafe; }}
    .heat-3 {{ background: #a5f3fc; }}
    .empty-cell {{ color: #94a3b8; }}
    .summary {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 18px; }}
    .metric {{ background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; }}
    .metric b {{ display: block; font-size: 24px; margin-bottom: 4px; }}
    table {{ width: 100%; border-collapse: collapse; background: white; border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden; }}
    th, td {{ padding: 12px; border-bottom: 1px solid #e2e8f0; text-align: left; vertical-align: top; font-size: 13px; }}
    th {{ background: #f1f5f9; color: #475569; text-transform: uppercase; font-size: 11px; }}
    pre {{ margin: 0; max-width: 520px; white-space: pre-wrap; font-family: Consolas, monospace; font-size: 11px; color: #475569; }}
    .pill {{ display: inline-block; color: white; border-radius: 999px; padding: 3px 9px; font-weight: 700; font-size: 11px; }}
    .passed {{ background: #16a34a; }}
    .failed {{ background: #dc2626; }}
    .skipped {{ background: #f59e0b; }}
    .error {{ background: #7c3aed; }}
  </style>
</head>
<body>
  <header>
    <h1>Reporte E2E AuditAI</h1>
    <div class="meta">Generado: {generated} | Total de pruebas: {total}</div>
  </header>
  <main>
    <section class="summary">
      <div class="metric"><b>{total}</b>Total</div>
      <div class="metric"><b>{passed_count}</b>Pasadas</div>
      <div class="metric"><b>{failed_count}</b>Falladas</div>
      <div class="metric"><b>{skipped_count}</b>Saltadas</div>
    </section>
    <section class="grid">
      <div class="panel">
        <h2>Resultado global</h2>
        <div class="pie-wrap">
          <div class="pie result-pie"></div>
          <div class="pie-center"><strong>{passed_percent}%</strong><span>PASADAS</span></div>
        </div>
        <ul class="legend">{result_legend}</ul>
      </div>
      <div class="panel">
        <h2>Pastel de cobertura por RF</h2>
        <div class="pie requirement-pie"></div>
        <ul class="legend">{requirement_pie_legend}</ul>
      </div>
    </section>
    <section class="panel traceability-panel">
      <h2>Trazabilidad RF, CU y CP</h2>
      {traceability_graph}
    </section>
    <section class="panel">
      <h2>Detalle de pruebas</h2>
      <table>
        <thead><tr><th>Resultado</th><th>CP</th><th>Prueba</th><th>Duracion</th><th>Error / Skip</th></tr></thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </section>
  </main>
</body>
</html>"""
    OUTPUT.write_text(html_doc, encoding="utf-8")
    print(f"Reporte unificado generado: {OUTPUT}")


if __name__ == "__main__":
    main()
