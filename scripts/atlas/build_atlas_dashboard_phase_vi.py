#!/usr/bin/env python3
"""Build the Phase VI Atlas Dashboard (docs/atlas/ATLAS_DASHBOARD_PHASE_VI.html).

Extends the Phase V dashboard generator style
(scripts/atlas/build_atlas_dashboard_phase_v.py) to the Phase VI atlas:
embeds the per-region dual-checkpoint panels, the M3/M4 management-case
figures, the US_PACIFIC zero-shot panels and the SF Bay DATA_BOUND context
figure (all downscaled base64 copies of the real 300 dpi outputs), plus the
REGIONAL_PREDICTION_MANIFEST_VI.json table and uncertainty highlights.

Reads only real on-disk artifacts; no fabrication; CPU-only rendering.
Re-runnable whenever the Phase VI atlas outputs change.
"""
from __future__ import annotations

import base64
import io
import json
from datetime import datetime, timezone
from pathlib import Path

os_os = __import__("os")
os_os.environ.setdefault("MPLBACKEND", "Agg")

from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / ("benchmarks/spartinashift/v1_benchmark/phase2/"
                   "atlas_phase_vi/REGIONAL_PREDICTION_MANIFEST_VI.json")
ATLAS_DIR = MANIFEST.parent
OUT_HTML = ROOT / "docs" / "atlas" / "ATLAS_DASHBOARD_PHASE_VI.html"

C_OCEAN = "#0b1f2c"
C_BORDER = "#24404a"


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def img_b64(path: Path, max_w: int = 1000) -> str:
    """Downscaled, palette-quantized base64 PNG of a real atlas output
    (keeps the HTML close to the Phase V FINAL dashboard size)."""
    img = Image.open(path)
    if img.width > max_w:
        img = img.resize((max_w, round(img.height * max_w / img.width)),
                         Image.LANCZOS)
    img = img.convert("RGB").quantize(colors=256, dither=Image.FLOYDSTEINBERG)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def fnum(v, nd=2):
    return f"{v:.{nd}f}" if isinstance(v, (int, float)) else "—"


def build():
    M = json.load(open(MANIFEST))
    cps = M["checkpoints_used"]
    gen_ts = now_utc()

    cards = []
    n_regions = len(M["regions"])
    n_cases = len(M["management_cases"])
    n_uspac = len(M["international_uspacific"])
    sfbay_status = M["sfbay_data_bound"]["status"]

    # ---- checkpoint provenance table
    ck_rows = ""
    for key, label in (("primary_phase5_frozen", "Phase V FROZEN "
                        "(preregistered confirmatory)"),
                       ("secondary_phase6_validated", "Phase VI VALIDATED "
                        "(best small-patch config)")):
        c = cps[key]
        ck_rows += (
            f"<tr><td><b>{esc(label)}</b></td><td><code>{esc(c['run_id'])}</code></td>"
            f"<td><code>{esc(c['sha256'][:16])}…</code></td>"
            f"<td>{c['val_thr_frozen']}</td>"
            f"<td>{'✓ match' if c['normalization']['dataset_checksum_match'] else '✗ MISMATCH'}</td>"
            f"<td>{c['normalization']['n_items']} items</td></tr>")

    # ---- region table
    reg_rows = ""
    for r in M["regions"]:
        u = r["uncertainty"]
        reg_rows += (
            f"<tr><td><b>{esc(r['province'])}</b> <span class='sub'>{esc(r['description'])}</span></td>"
            f"<td><code>{esc(r['cell_id'].replace('CNA10K-',''))}</code></td>"
            f"<td>{esc(r['observation_date'])}</td>"
            f"<td>{fnum(r['predicted_km2']['v5_frozen'])}</td>"
            f"<td>{fnum(r['predicted_km2']['pc_c5'])}</td>"
            f"<td>{fnum(r['reference_km2']['cmsa_2020_evaluable'])}</td>"
            f"<td>{fnum(r['reference_km2']['geodata_2020_evaluable'])}</td>"
            f"<td>{100*r['valid_frac']:.1f}</td>"
            f"<td>{fnum(u['dual_checkpoint_disagreement_mean'],3)}</td>"
            f"<td>{100*u['dual_checkpoint_disagreement_gt05_frac']:.1f}</td></tr>")

    # ---- management table
    mgmt_rows = ""
    for c in M["management_cases"]:
        r0 = c["series"][0]
        last = c["series"][-1]
        mgmt_rows += (
            f"<tr><td><b>{esc(c['event'])}</b> <code>{esc(c['cell_id'].replace('CNA10K-',''))}</code></td>"
            f"<td>{fnum(c['reference_cmsa_2020_km2'])}</td>"
            f"<td>{esc(r0['obs_date'])}: {fnum(r0['pred_km2_v5_thr'])} / "
            f"{fnum(r0['pred_km2_pc_c5_thr'])}</td>"
            f"<td>{esc(last['stage'])} {esc(last['obs_date'])}: "
            f"{fnum(last['pred_km2_v5_thr'])} / {fnum(last['pred_km2_pc_c5_thr'])}</td></tr>")

    # ---- uspacific table
    us_rows = ""
    for r in M["international_uspacific"]:
        us_rows += (
            f"<tr><td><code>{esc(r['cell_id'])}</code></td><td>{esc(r['observation_date'])}</td>"
            f"<td>{fnum(r['predicted_km2']['v5_frozen'])}</td>"
            f"<td>{fnum(r['predicted_km2']['pc_c5'])}</td>"
            f"<td>{100*r['valid_frac']:.1f}</td>"
            f"<td>{r['n_presence_points']}</td>"
            f"<td>{fnum(r['uncertainty']['dual_checkpoint_disagreement_mean'],3)}</td></tr>")

    # ---- SF Bay evidence
    sfb = M["sfbay_data_bound"]
    ev = sfb["evidence_on_disk"]
    lr = ev["landsat_trajectory_regions"]
    sc = ev["landsat_scene_counts"]
    sfbay_html = f"""
<div class="pending">
<b>SAN FRANCISCO BAY — {esc(sfb['status'])}.</b> {esc(sfb['why'])}
On-disk Phase VI evidence attached (30 m Landsat context only — NO 10 m claims):
<ul>
<li>Landsat 5/7 C2L2 scene availability: {sc['n_years']} years
({esc(', '.join(sc['years'][:4]))}…), platforms {esc(', '.join(sc['platforms']))}.</li>
<li>Landsat 30 m NDVI trajectory over {lr['n_regions']} ISP reporting regions;
program-reported peak years: {esc(json.dumps(lr['peakyear_counts']))} —
program bookkeeping, NOT imagery-derived, NOT species truth.</li>
<li>Nearest on-disk US_PACIFIC inference cells (San Diego County estuaries —
clearly NOT SF Bay): {esc(', '.join(sfb['nearest_on_disk_uspacific_cells']))}.</li>
</ul></div>"""

    # ---- embedded panels
    def section_img(fname, caption):
        p = ATLAS_DIR / fname
        if not p.exists():
            return f"<p class='sub'>MISSING: {esc(fname)}</p>"
        return (f"<img class='map' alt='{esc(caption)}' "
                f"src='data:image/png;base64,{img_b64(p)}'>"
                f"<p class='sub'>{esc(caption)} · <code>{esc(fname)}</code></p>")

    region_sections = ""
    for r in M["regions"]:
        month = r["observation_date"][:7].replace("-", "")
        combined = f"ATLAS_REGION_{r['region_key']}_PANELS.png"
        region_sections += (
            f"<h3>{esc(r['province'])} — cell "
            f"<code>{esc(r['cell_id'].replace('CNA10K-',''))}</code> · obs "
            f"{esc(r['observation_date'])} · pred V5 "
            f"{fnum(r['predicted_km2']['v5_frozen'])} km² / PC_C5 "
            f"{fnum(r['predicted_km2']['pc_c5'])} km² vs CMSA_2020 "
            f"{fnum(r['reference_km2']['cmsa_2020_evaluable'])} km² (evaluable)</h3>"
            + section_img(combined,
                          f"10-panel dual-checkpoint atlas — {r['province']} "
                          "(satellite obs / reference / prediction V5 / "
                          "binary / dual-checkpoint uncertainty / source "
                          "disagreement / coverage / errors / PC_C5 prob+binary)"))

    case_sections = ""
    for c in M["management_cases"]:
        case_sections += section_img(
            c["figure"], f"Management case {c['event']} — "
            f"{c['cell_id'].replace('CNA10K-', '')}: confirmed management "
            "evidence timeline (treatment areas ≠ vegetation distribution)")

    us_sections = ""
    for r in M["international_uspacific"]:
        us_sections += section_img(
            r["figure"], f"US_PACIFIC zero-shot cell {r['cell_id']} "
            "(San Diego County — NOT SF Bay; presence-only GBIF overlays)")

    sfbay_fig = ""
    if (ATLAS_DIR / "ATLAS_SFBAY_CONTEXT_DATA_BOUND.png").exists():
        sfbay_fig = section_img(
            "ATLAS_SFBAY_CONTEXT_DATA_BOUND.png",
            "SF Bay context — DATA_BOUND: ISP reporting-region peak years + "
            "SF Bay bbox; Landsat 30 m context only")

    caveats = "".join(f"<li><b>{esc(k)}</b>: {esc(v)}</li>"
                      for k, v in M["caveats"].items())

    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Spartina Earth — Phase VI Atlas Dashboard</title>
<style>
body{{font-family:Georgia,serif;background:#0e1a20;color:#dce8ee;margin:0;padding:2rem;max-width:1500px}}
h1{{font-size:1.5rem;letter-spacing:.06em;margin:0 0 .2rem}} h2{{font-size:1.05rem;color:#7fc4c9;border-bottom:1px solid {C_BORDER};padding-bottom:.3rem;margin-top:2.4rem}}
h3{{font-size:.88rem;color:#9fb9c4;margin:1.4rem 0 .4rem}}
.sub{{color:#6f8f9c;font-size:.8rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1rem;margin-top:1rem}}
.card{{background:#132630;border:1px solid {C_BORDER};border-radius:8px;padding:1rem}}
.card .v{{font-size:1.5rem;color:#9fd86b}} .card .k{{font-size:.72rem;color:#6f8f9c;text-transform:uppercase;letter-spacing:.08em}}
b{{color:#cfe3ec}}
table{{border-collapse:collapse;font-size:.78rem;margin-top:.6rem}} td,th{{border:1px solid {C_BORDER};padding:.35rem .55rem;vertical-align:top}}
th{{color:#7fc4c9;text-align:left}}
img.map{{width:100%;border:1px solid {C_BORDER};border-radius:8px;margin-top:.8rem;background:#0e1a20}}
.note{{background:#132630;border:1px solid {C_BORDER};border-left:4px solid #e8c469;border-radius:6px;padding:.8rem 1rem;font-size:.85rem;margin-top:.8rem;color:#cfe3ec}}
.pending{{border:2px dashed #e8c469;border-radius:8px;padding:1rem;margin-top:1rem;color:#e8d5a8;background:#141f2a;font-size:.86rem}}
ul{{margin:.4rem 0}} footer{{margin-top:3rem;color:#54707c;font-size:.75rem}}
code{{color:#9fd8c4}}
</style></head><body>
<h1>SPARTINA EARTH — PHASE VI ATLAS DASHBOARD</h1>
<div class="sub">Generated {gen_ts} · branch {esc(M['git_branch'])} ·
generator: scripts/atlas/build_atlas_dashboard_phase_vi.py · extends the
Phase V atlas (atlas_phase_v), does not redo it · CPU-only inference on the
frozen 30 m analysis grid (10 m aggregated DOWN, never upsampled)</div>

<h2>Checkpoints &amp; provenance (exactly 2, dual-checkpoint uncertainty)</h2>
<table><tr><th>role</th><th>run</th><th>ckpt sha256</th><th>frozen thr</th>
<th>normalization checksum re-verified</th><th>train-pool</th></tr>
{ck_rows}</table>
<p class="sub">Normalization: train-pool band statistics reproduced through the
exact run_phase5_b_scaling code path; caches reused only when the recomputed
dataset checksum re-verifies. stage_d_eval guard: <b>{M['stage_d_eval_guard']['n_forbidden_units']}
units</b> forbidden; asserted before every inference call (the preregistered
confirmatory checkpoint never runs on eval units).</p>

<h2>9-region status</h2>
<div class="grid">
<div class="card"><div class="v">{n_regions}</div><div class="k">China regions mapped (incl. Zhejiang NEW)</div></div>
<div class="card"><div class="v">{n_cases}</div><div class="k">management cases (M3 Chongming, M4 Jiuduansha)</div></div>
<div class="card"><div class="v">{n_uspac}</div><div class="k">US_PACIFIC zero-shot cells (San Diego; NOT SF Bay)</div></div>
<div class="card"><div class="v" style="color:#e8c469">DATA_BOUND</div><div class="k">San Francisco Bay 10 m inference</div></div>
</div>

<h2>Regional prediction manifest (dual-checkpoint)</h2>
<table><tr><th>region</th><th>cell</th><th>obs</th><th>pred km² V5 (thr {cps['primary_phase5_frozen']['val_thr_frozen']})</th>
<th>pred km² PC_C5 (thr {cps['secondary_phase6_validated']['val_thr_frozen']})</th><th>CMSA_2020 km² eval</th>
<th>GEODATA_2020 km² eval</th><th>valid %</th><th>dual disagree mean</th><th>&gt;0.5 %</th></tr>
{reg_rows}</table>
<p class="sub">Predicted km² are model outputs at each checkpoint's frozen
threshold — <b>never confirmed Spartina area</b>. References are independent
RS-derived products of the same 2020 vintage; differences are model + label
error, not species change.</p>

<h2>Per-region panels (satellite obs / reference / prediction / uncertainty / coverage / source disagreement / errors)</h2>
{region_sections}

<h2>Confirmed management evidence (G2 cells, verified timelines)</h2>
<table><tr><th>case</th><th>CMSA_2020 ref km²</th><th>2020 baseline (V5 / PC_C5 km²)</th>
<th>latest stage</th></tr>{mgmt_rows}</table>
<p class="sub">Verified timeline (G1-VERIFIED documents): {esc(M['management_verified_timeline']['M3']['document'])}
— approval {esc(str(M['management_verified_timeline']['M3']['approval_date']))}, approved
{esc(str(M['management_verified_timeline']['M3']['approved_area_ha_total']))} ha;
{esc(M['management_verified_timeline']['M4']['document'])} — approval
{esc(str(M['management_verified_timeline']['M4']['approval_date']))}, approved
{esc(str(M['management_verified_timeline']['M4']['approved_area_ha_total']))} ha.
Predicted-extent change is treatment/phenology/tide-confounded; the confirmed
facts are ONLY the document figures.</p>
{case_sections}

<h2>US_PACIFIC zero-shot (presence-only semantics)</h2>
<table><tr><th>cell</th><th>obs</th><th>pred km² V5</th><th>pred km² PC_C5</th>
<th>valid %</th><th>presence points</th><th>dual disagree mean</th></tr>
{us_rows}</table>
{us_sections}

<h2>San Francisco Bay — DATA_BOUND</h2>
{sfbay_html}
{sfbay_fig}

<h2>Uncertainty highlights</h2>
<div class="note"><b>Dual-checkpoint disagreement panel upgrade:</b> Phase V
used seed disagreement between two U-Net seeds; Phase VI upgrades the proxy to
<b>architecture + cohort disagreement</b> |P(V5 frozen U-Net k200 s7) −
P(PC_C5 Phase VI light hybrid k100 s42)| at each checkpoint's own frozen
threshold (0.4 / 0.7). The two models differ in architecture, training-cohort
size and calibration, so the disagreement band is wider and more honest than
seed noise — it remains a proxy, not calibrated confidence. High disagreement
concentrates where the two models' calibration differs (e.g. PC_C5's
conservative 0.7 threshold), tracing tide/phenology/banding ambiguity.</div>

<h2>Standing caveats</h2>
<ul class="sub">{caveats}</ul>

<footer>Anti-fabrication: every number on this page traces to
benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_vi/
REGIONAL_PREDICTION_MANIFEST_VI.json or the embedded 300 dpi atlas outputs.
NO_VALID_OBSERVATION grey ≠ absence. Predicted extent is never species truth.
Generated by scripts/atlas/build_atlas_dashboard_phase_vi.py at {gen_ts}.</footer>
</body></html>
"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"wrote {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build()
