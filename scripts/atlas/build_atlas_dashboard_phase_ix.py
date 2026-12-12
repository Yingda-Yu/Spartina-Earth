#!/usr/bin/env python3
"""Build ATLAS_DASHBOARD_PHASE_IX.html from REAL Phase IX artifacts.

Self-contained, CPU-only, no inference.  Embeds compressed copies of the
Phase VIII geographic map panels (unchanged predictions) plus Phase IX
result graphics/tables for evidence availability, routing/abstention and
geographic failure analysis.  Explicitly separates:
  * confirmed species evidence layer (EMPTY: GOLD=0),
  * SILVER reference products,
  * model predictions (not confirmed area),
  * QA routing / abstention.
"""

from __future__ import annotations

import base64
import csv
import html
import io
import json
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
P2 = ROOT / "benchmarks/spartinashift/v1_benchmark/phase2"
ATLAS8 = P2 / "atlas_phase_viii"
OUT = ROOT / "docs/atlas/ATLAS_DASHBOARD_PHASE_IX.html"
CASEBOOK = P2 / "SPARTINA_ATLAS_CASEBOOK_V2"


def esc(x): return html.escape(str(x))


def img_b64(path: Path, max_w=720, colors=96) -> str:
    im = Image.open(path)
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    im = im.convert("RGB").quantize(colors=colors, dither=Image.FLOYDSTEINBERG)
    buf = io.BytesIO(); im.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def table(headers, rows, cls="data"):
    h = "".join(f"<th>{esc(x)}</th>" for x in headers)
    body = []
    for r in rows:
        body.append("<tr>" + "".join(f"<td>{esc(x)}</td>" for x in r) + "</tr>")
    return f'<table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{"".join(body)}</tbody></table>'


def read_csv(name):
    p = P2 / name
    return list(csv.DictReader(open(p, newline=""))) if p.exists() else []


def main():
    gold = json.load(open(P2 / "GOLD_PHASE_IX_SUMMARY.json")) \
        if (P2 / "GOLD_PHASE_IX_SUMMARY.json").exists() else {}
    v8rows = read_csv("V8_ROUTING_RESULTS.csv")
    # Aggregate ALL-region rows across seeds for the conditions in the report.
    agg = {}
    for r in v8rows:
        if r.get("region") != "ALL" or r.get("temporal_stratum") not in ("ALL", "", None):
            continue
        try:
            v = float(r.get("iou"))
        except (TypeError, ValueError):
            continue
        agg.setdefault((r["condition"], r["policy"]), []).append(v)
    key_rows = []
    for cond in ("FULL", "SAR_MISSING", "SAR_PARTIAL_25", "SAR_PARTIAL_50",
                 "SAR_PARTIAL_75", "SAR_REG_SHIFT_2PX", "OPTICAL_BLOCK50"):
        for pol in ("FUSION_ALWAYS", "OPTICAL_ALWAYS", "QA_GATE"):
            vals = agg.get((cond, pol))
            if vals:
                key_rows.append([cond, pol, len(vals), f"{sum(vals)/len(vals):.4f}"])

    panels = sorted(ATLAS8.glob("ATLAS_VIII_REGION_*.png")) + \
             sorted(ATLAS8.glob("ATLAS_VIII_CASE_*.png")) + \
             sorted(ATLAS8.glob("ATLAS_VIII_*.png"))
    # de-duplicate while preserving order
    seen = set(); panels = [p for p in panels if not (p.name in seen or seen.add(p.name))]
    panel_html = []
    for p in panels[:12]:
        try:
            b = img_b64(p)
        except Exception:
            continue
        panel_html.append(
            f'<figure><img src="data:image/png;base64,{b}" alt="{esc(p.name)}">'
            f'<figcaption>{esc(p.name)} — existing Phase VIII prediction/'
            f'coverage panel; MODEL PREDICTION ≠ confirmed area.</figcaption></figure>')

    limitations = (P2 / "ATLAS_PHASE_IX_SCIENTIFIC_LIMITATIONS.md").read_text()
    limit_items = [ln.strip("- ").strip() for ln in limitations.splitlines()
                   if ln.startswith("- ") and len(ln) > 40][:10]

    evidence_rows = read_csv("INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY.csv")
    cn_n = sum(1 for r in evidence_rows if r.get("region_scope") == "CHINA")
    intl_n = sum(1 for r in evidence_rows if r.get("region_scope") == "INTERNATIONAL")

    html_doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Spartina Atlas IX — evidence, predictions and abstention</title>
<style>
body{{margin:0;background:#0b1f2c;color:#e8eef1;font:14px/1.5 system-ui,sans-serif}}
header{{padding:28px 34px;background:#102f3d;border-bottom:2px solid #24404a}}
h1{{margin:0 0 6px;font-size:25px}} h2{{margin-top:34px;color:#8fd0df}}
main{{max-width:1180px;margin:auto;padding:20px 30px 60px}}
.badge{{display:inline-block;padding:3px 9px;border-radius:4px;margin:2px;
background:#3a2c12;color:#e8c469;border:1px solid #7a5c22;font-size:12px}}
.warn{{background:#3a1719;color:#f0b4b4;border-color:#7d3036}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}}
.card{{background:#102f3d;border:1px solid #24404a;border-radius:8px;padding:15px}}
.kpi{{font-size:26px;color:#8fd0df;font-weight:600}}
table{{border-collapse:collapse;width:100%;font-size:12px;background:#0e2834}}
th,td{{border:1px solid #24404a;padding:5px 7px;text-align:left}}
th{{background:#173d4d}} tr:nth-child(even){{background:#123240}}
figure{{margin:18px 0;background:#0e2834;border:1px solid #24404a;padding:10px}}
figure img{{width:100%;height:auto}} figcaption{{color:#a9c2cc;font-size:12px;margin-top:6px}}
a{{color:#8fd0df}} .small{{color:#a9c2cc;font-size:12px}}
</style></head><body><header>
<h1>Spartina Atlas IX</h1>
<div>Independent ecological evidence · geographic transfer · quality-aware routing · abstention</div>
<div class="small">Generated {datetime.now(timezone.utc):%Y-%m-%d %H:%MZ} from committed artifacts;
no new model inference in this dashboard build. PR #22 remains OPEN/unmerged.</div>
</header><main>
<div>
<span class="badge warn">CONFIRMED SPECIES EVIDENCE LAYER: EMPTY — GOLD = 0</span>
<span class="badge">MODEL PREDICTION — NOT CONFIRMED AREA</span>
<span class="badge">SILVER REFERENCE ≠ SPECIES TRUTH</span>
<span class="badge">NO OBSERVATION ≠ ECOLOGICAL ABSENCE</span>
</div>

<h2>1. Evidence and cohort reality</h2>
<div class="grid">
 <div class="card"><div class="kpi">0</div>GOLD verified sites<br>
 <span class="small">15 packages document-precheck ready; 0 spatial-annotation ready;
 0 independent reviews/adjudications.</span></div>
 <div class="card"><div class="kpi">{cn_n}</div>China source-lineage rows<br>
 <span class="small">81 coordinate rows but only 5 original source families; no direct
 demonstrated link to the 15 candidate cells; no independent full validation area.</span></div>
 <div class="card"><div class="kpi">{intl_n}</div>International Phase IX rows<br>
 <span class="small">S1=0; presence/soil/specimen/management evidence kept separate from
 species-segmentation truth; taxa not merged.</span></div>
 <div class="card"><div class="kpi">0</div>eligible NEW confirmation units<br>
 <span class="small">3-unit residual rejected as a national cohort. Power planning:
 ~70–90 evaluable clusters minimum, 110–150 robust start; new geography required.</span></div>
</div>

<h2>2. V8 routing under modality stress (5 paired seeds, exploratory holdout)</h2>
<p class="small">Mean pooled IoU over available seeds. Partial SAR masks are SYNTHETIC
(240 m blocks), not observed outages. Operational IoU counts abstentions as errors;
n=5 cannot beat the exact p=0.0625 floor. Full tables: V8_ROUTING_RESULTS.csv /
V8_SELECTIVE_PREDICTION_REPORT.md.</p>
{table(['condition','policy','seeds','mean IoU'], key_rows)}

<h2>3. Geographic transfer context</h2>
<div class="card"><p>Fold-mean transfer IoU ≈ <b>0.068</b> vs confirmatory pooled
<b>0.0819</b> CI [0.0097, 0.1347]. LOPO positive-item rank correlation 0.85 within
provinces but 0.286 across all fold types; label-source family is collinear with
region. These are associations, not causes. Threshold sweeps recover little
(median +0.0041).</p>
<p class="small">See SOUTH_CHINA_FAILURE_ANALYSIS.md and
GEOGRAPHIC_GENERALIZATION_PHASE_IX_RESULTS.csv. The consumed 26-unit cohort was not
reused; its historical result and UNKNOWN_BOUNDED execution exposure are preserved.</p></div>

<h2>4. Existing regional map panels (prediction / coverage / reference layers)</h2>
<p class="small">These are the Phase VIII Atlas VIII panels, included unchanged.
They contain real coastlines/admin boundaries, coverage masks, source attribution
and layer ledgers. They do NOT acquire a new Phase IX accuracy status.</p>
{''.join(panel_html) if panel_html else '<p>No panel images found.</p>'}

<h2>5. Standing interpretation limits</h2>
<ul>{''.join(f'<li>{esc(x)}</li>' for x in limit_items)}</ul>

<h2>6. Artifact map</h2>
<ul class="small">
<li>Evidence: INDEPENDENT_ECOLOGICAL_EVIDENCE_REGISTRY.csv, CHINA_SPECIES_EVIDENCE_REPORT.md,
INTERNATIONAL_SPECIES_EVIDENCE_UPDATE.md, GOLD_PHASE_IX_HUMAN_REVIEW_HANDOFF.md</li>
<li>Cohort: V8_CONFIRMATION_COHORT_DESIGN.md, V8_CONFIRMATION_POWER_ANALYSIS.md,
V8_CONFIRMATION_COHORT_INDEPENDENCE_AUDIT.json</li>
<li>Routing: SPARTINAFM_V8_IMPLEMENTATION.md, V8_PARTIAL_SAR_REPORT.md,
V8_SELECTIVE_PREDICTION_REPORT.md, V8_ROUTING_RESULTS.csv</li>
<li>Temporal/geography: SPARTINA_PHENOLOGY_ANALYSIS.md, TEMPORAL_SUPPORT_REGISTRY_V2.csv,
SOUTH_CHINA_FAILURE_ANALYSIS.md, REGIONAL_ADAPTATION_DECISION.md</li>
<li>Manifest: ATLAS_PHASE_IX_PREDICTION_MANIFEST.json</li>
</ul>
</main></body></html>"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html_doc)
    print("wrote", OUT, OUT.stat().st_size, "bytes; panels", len(panel_html),
          "evidence", len(evidence_rows), "routing rows", len(v8rows))


if __name__ == "__main__":
    main()
