#!/usr/bin/env python3
"""Build the Phase VIII Atlas Dashboard
(docs/atlas/ATLAS_DASHBOARD_PHASE_VIII.html).

Extends the Phase VI dashboard generator style
(scripts/atlas/build_atlas_dashboard_phase_vi.py). The Phase VIII dashboard
embeds the Phase VIII cartographic-honesty panels (region panels with layer
ledger + geographic confidence qualification, M3/M4 management-case panels
with the uncontrolled before-after annotation, the SF Bay DATA_BOUND panel
with the L8/9 patch plan, and the NEW native US Atlantic presence panel),
the ATLAS_PANEL_INDEX.csv table, the confirmatory result context (pooled IoU
0.0819 CI[0.0097, 0.1347]; Jiangsu-only at exploratory level) and the
REGIONAL_PREDICTION_MANIFEST_VIII.json provenance.

Reads only real on-disk artifacts; no fabrication; CPU-only; self-contained
HTML (base64-embedded, downscaled + palette-quantized copies of the real
300/150 dpi outputs). Re-runnable whenever the Phase VIII atlas outputs
change.
"""
from __future__ import annotations

import base64
import csv
import html
import io
import json
import os
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / ("benchmarks/spartinashift/v1_benchmark/phase2/"
                   "atlas_phase_viii/REGIONAL_PREDICTION_MANIFEST_VIII.json")
ATLAS_DIR = MANIFEST.parent
PANEL_INDEX = ATLAS_DIR / "ATLAS_PANEL_INDEX.csv"
OUT_HTML = ROOT / "docs" / "atlas" / "ATLAS_DASHBOARD_PHASE_VIII.html"
PHASE_VI_DASH = "ATLAS_DASHBOARD_PHASE_VI.html"

C_OCEAN = "#0b1f2c"
C_BORDER = "#24404a"
RED = "#e07a7a"
GOLD = "#e8c469"


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def img_b64(path: Path, max_w: int = 1100, colors: int = 256) -> str:
    img = Image.open(path)
    if img.width > max_w:
        img = img.resize((max_w, round(img.height * max_w / img.width)),
                         Image.LANCZOS)
    img = img.convert("RGB").quantize(colors=colors,
                                      dither=Image.FLOYDSTEINBERG)
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def esc(s) -> str:
    return html.escape(str(s))


def fnum(v, nd=2):
    return f"{v:.{nd}f}" if isinstance(v, (int, float)) else "—"


def build(profile: tuple[int, int] = (1100, 256)) -> None:
    """profile = (max_embed_width, quantize_colors). Iteratively coarser
    profiles keep the self-contained HTML under the repo's 1 MiB hook limit
    (the individual atlas PNGs on disk are untouched)."""
    max_w, colors = profile
    _b64.cache = {"w": max_w, "c": colors}
    _render()
    size = OUT_HTML.stat().st_size
    for smaller in ((880, 128), (800, 96), (720, 64)):
        if size <= 1_000_000:
            break
        print(f"dashboard {size:,} B > 1 MiB — re-embedding at {smaller}")
        _b64.cache = {"w": smaller[0], "c": smaller[1]}
        _render()
        size = OUT_HTML.stat().st_size
    print(f"wrote {OUT_HTML} ({size:,} bytes, embed profile "
          f"{_b64.cache['w']}px/{_b64.cache['c']} colors)")


class _b64:
    """Indirection so section_img() picks up the active embed profile."""
    cache = {"w": 1100, "c": 256}

    def __call__(self, path: Path) -> str:
        return img_b64(path, self.cache["w"], self.cache["c"])


_b64 = _b64()


def _render():
    M = json.load(open(MANIFEST))
    gen_ts = now_utc()
    conf = M["confirmatory_context"]
    atl = M["native_us_atlantic"]

    # ---- panel index table
    idx_rows = ""
    with open(PANEL_INDEX, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            idx_rows += (
                f"<tr><td><b>{esc(r['region'])}</b></td>"
                f"<td><code>{esc(r['file'])}</code></td>"
                f"<td>{esc(r['layers_included'])}</td>"
                f"<td>{esc(r['obs_dates'])}</td>"
                f"<td>{esc(r['uncertainty_source'])}</td>"
                f"<td>{esc(r['confidence_qualification'])}</td></tr>")

    # ---- region table
    reg_rows = ""
    for r in M["regions"]:
        reg_rows += (
            f"<tr><td><b>{esc(r['province'])}</b></td>"
            f"<td><code>{esc(r['cell_id'].replace('CNA10K-',''))}</code></td>"
            f"<td>{esc(r['coastal_segment'])}</td>"
            f"<td>{esc(r['obs_date'])}</td>"
            f"<td>{fnum(r['pred_km2_v5'])}</td>"
            f"<td>{fnum(r['pred_km2_pc_c5'])}</td>"
            f"<td>{fnum(r['cmsa_km2_eval'])}</td>"
            f"<td>{100*r['valid_frac']:.1f}</td>"
            f"<td>{fnum(r['dual_disagreement_mean'],3)}</td>"
            f"<td>{100*r['dual_disagreement_gt05_frac']:.1f}</td>"
            f"<td class='qual'>{esc(r['confidence_qualification'])}</td></tr>")

    # ---- management table
    mgmt_rows = ""
    for c in M["management_cases"]:
        r0 = c["series"][0]
        last = c["series"][-1]
        mgmt_rows += (
            f"<tr><td><b>{esc(c['event'])}</b> "
            f"<code>{esc(c['cell_id'].replace('CNA10K-',''))}</code></td>"
            f"<td>{fnum(c['reference_cmsa_2020_km2'], 4)}</td>"
            f"<td>{esc(r0['stage'])} {esc(r0['obs_date'])}: "
            f"{fnum(r0['pred_km2_v5_thr'], 4)} / "
            f"{fnum(r0['pred_km2_pc_c5_thr'], 4)}</td>"
            f"<td>{esc(last['stage'])} {esc(last['obs_date'])}: "
            f"{fnum(last['pred_km2_v5_thr'], 4)} / "
            f"{fnum(last['pred_km2_pc_c5_thr'], 4)}</td>"
            f"<td>{esc(c['causality_annotation'])}</td></tr>")

    # ---- embedded figures
    def section_img(fname, caption):
        p = ATLAS_DIR / fname
        if not p.exists():
            return f"<p class='sub'>MISSING: {esc(fname)}</p>"
        return (f"<img class='map' alt='{esc(caption)}' "
                f"src='data:image/png;base64,{_b64(p)}'>"
                f"<p class='sub'>{esc(caption)} · <code>{esc(fname)}</code></p>")

    region_sections = ""
    for r in M["regions"]:
        region_sections += (
            f"<h3>{esc(r['province'])} — cell "
            f"<code>{esc(r['cell_id'].replace('CNA10K-',''))}</code> · obs "
            f"{esc(r['obs_date'])} · pred V5 {fnum(r['pred_km2_v5'])} km² / "
            f"PC_C5 {fnum(r['pred_km2_pc_c5'])} km² vs CMSA_2020 "
            f"{fnum(r['cmsa_km2_eval'])} km² (evaluable)</h3>"
            + section_img(r["figure"],
                          f"Phase VIII region panel — {r['province']}: "
                          "satellite observation / coverage / reference / "
                          "model prediction (NOT CONFIRMED AREA badge) / "
                          "dual-checkpoint uncertainty / layer ledger + "
                          "geographic confidence qualification"))

    case_sections = ""
    for c in M["management_cases"]:
        case_sections += section_img(
            c["figure"], f"Management case {c['event']} — "
            f"{c['cell_id'].replace('CNA10K-', '')}: per-stage satellite obs, "
            "dual-checkpoint predictions (badged), uncertainty, trajectory "
            "table, G1-VERIFIED evidence box, uncontrolled before-after "
            "annotation")

    sfbay_fig = section_img(
        "ATLAS_VIII_SFBAY_DATA_BOUND_PATCH_PLAN.png",
        "SF Bay — DATA_BOUND: ISP reporting regions coloured by program "
        "peak year (peakyear field, correctly matched in Phase VIII), "
        "Landsat 5/7 2004-2009 trajectory, L8/9 extension patch plan")

    atl_fig = section_img(
        "ATLAS_VIII_NATIVE_US_ATLANTIC_PRESENCE.png",
        f"NEW region — native US Atlantic/Gulf S. alterniflora occurrence "
        f"context: n={atl['n_native_atlantic']} presence-only records "
        f"({atl['year_min']}–{atl['year_max']}), era-coloured; NO model "
        "prediction layer")

    caveats = ""
    for k in ("prediction_semantics", "management_area_semantics",
              "management_cases_causality", "international",
              "sfbay", "native_us_atlantic"):
        if k in M.get("caveats", {}):
            caveats += f"<li><b>{esc(k)}</b>: {esc(M['caveats'][k])}</li>"

    what_changed = """
<div class="note">
<b>What changed vs the Phase VI atlas (delta, not a rebuild):</b>
<ul>
<li>Every prediction panel now carries the badge
<b>MODEL PREDICTION — NOT CONFIRMED AREA</b> and a <b>geographic confidence
qualification</b> derived from the Phase VIII one-shot confirmatory result
(pooled IoU @thr 0.40 = <b>0.0819</b>, CI95 [0.0097, 0.1347], vs exploratory
0.13282; Jiangsu 0.166 is the ONLY province at exploratory level;
SOUTH_CHINA_SEA ≈ 0).</li>
<li>Explicit <b>layer ledger</b> on every panel: satellite observation
coverage / reference product / model prediction / model uncertainty /
confirmed management evidence — never rendered as the same kind of object.
Generic salt-marsh habitat is never rendered as confirmed
<i>S. alterniflora</i>.</li>
<li>NEW region: <b>native US Atlantic/Gulf populations</b> (presence-only
occurrence context panel from the deduplicated species-evidence CSV;
n = {n_nat} records {ymin}–{ymax}; no model prediction exists for these
coasts).</li>
<li>SF Bay panel fixed + extended: ISP regions now coloured by the
<b>peakyear</b> field (the Phase VI renderer accidentally matched
<code>netareadeclinesincepeak</code> instead — a latent rendering bug now
documented and fixed); the <b>Landsat 8/9 extension patch plan</b> is
printed on the panel (documented, NOT executed — the existing GEE script
hardcodes LT05/LE07 2004-2009 and is not a ready extension script).</li>
<li>Management-case panels carry the Phase VII M3/M4 trajectory numbers with
the explicit annotation <b>“UNCONTROLLED BEFORE–AFTER — no management
causality inferable”</b>, and confirm the Phase VI dual-checkpoint numbers
(deterministic CPU re-inference, identical to atlas_phase_vi rows).</li>
</ul>
</div>""".replace("{n_nat}", str(atl["n_native_atlantic"])) \
        .replace("{ymin}", str(atl["year_min"])) \
        .replace("{ymax}", str(atl["year_max"]))

    html_doc = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>Spartina Earth — Phase VIII Atlas Dashboard</title>
<style>
body{{font-family:Georgia,serif;background:#0e1a20;color:#dce8ee;margin:0;padding:2rem;max-width:1500px}}
h1{{font-size:1.5rem;letter-spacing:.06em;margin:0 0 .2rem}} h2{{font-size:1.05rem;color:#7fc4c9;border-bottom:1px solid {C_BORDER};padding-bottom:.3rem;margin-top:2.4rem}}
h3{{font-size:.88rem;color:#9fb9c4;margin:1.4rem 0 .4rem}}
.sub{{color:#6f8f9c;font-size:.8rem}} .qual{{color:#e8d5a8;font-size:.72rem;max-width:340px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:1rem;margin-top:1rem}}
.card{{background:#132630;border:1px solid {C_BORDER};border-radius:8px;padding:1rem}}
.card .v{{font-size:1.5rem;color:#9fd86b}} .card .k{{font-size:.72rem;color:#6f8f9c;text-transform:uppercase;letter-spacing:.08em}}
b{{color:#cfe3ec}} td b{{color:#cfe3ec}}
table{{border-collapse:collapse;font-size:.72rem;margin-top:.6rem}} td,th{{border:1px solid {C_BORDER};padding:.35rem .5rem;vertical-align:top}}
th{{color:#7fc4c9;text-align:left}}
img.map{{width:100%;border:1px solid {C_BORDER};border-radius:8px;margin-top:.8rem;background:#0e1a20}}
.note{{background:#132630;border:1px solid {C_BORDER};border-left:4px solid {GOLD};border-radius:6px;padding:.8rem 1rem;font-size:.85rem;margin-top:.8rem;color:#cfe3ec}}
.pending{{border:2px dashed {GOLD};border-radius:8px;padding:1rem;margin-top:1rem;color:#e8d5a8;background:#141f2a;font-size:.86rem}}
.warn{{border-left:4px solid {RED};}}
ul{{margin:.4rem 0}} footer{{margin-top:3rem;color:#54707c;font-size:.75rem}}
code{{color:#9fd8c4}}
</style></head><body>
<h1>SPARTINA EARTH — PHASE VIII ATLAS DASHBOARD</h1>
<div class="sub">Generated {gen_ts} · branch {esc(M['git_branch'])} · commit
<code>{esc(M['git_commit'])}</code> · generator:
scripts/atlas/build_atlas_dashboard_phase_viii.py · extends the Phase VI
atlas (atlas_phase_vi), does not redo it · CPU-only re-inference on the
FROZEN Phase V/VI checkpoints through the existing Phase VI machinery
(deterministic, identical to atlas_phase_vi) · confirmatory ledger gate:
{esc(M['confirmatory_ledger_gate']['status_checked'])} asserted at startup
({M['confirmatory_ledger_gate']['n_forbidden_units']} stage_d_eval units
guarded — no label read, no inference)</div>

{what_changed}

<h2>Confirmatory context — why predicted-area confidence is now geographically qualified</h2>
<table><tr><th>pooled IoU @thr 0.40</th><th>CI95 (cluster bootstrap, 23 clusters)</th>
<th>exploratory holdout IoU</th><th>Jiangsu</th><th>Zhejiang</th><th>Fujian</th>
<th>Guangdong</th><th>Guangxi</th><th>SOUTH_CHINA_SEA segment</th></tr>
<tr><td>{conf['pooled_iou_thr040']:.4f}</td>
<td>[{conf['ci95'][0]:.4f}, {conf['ci95'][1]:.4f}]</td>
<td>{conf['exploratory_holdout_iou']:.5f}</td>
<td>{conf['province_iou']['Jiangsu']:.3f}</td>
<td>{conf['province_iou']['Zhejiang']:.3f}</td>
<td>{conf['province_iou']['Fujian']:.3f}</td>
<td>{conf['province_iou']['Guangdong']:.4f}</td>
<td>{conf['province_iou']['Guangxi']:.1f}</td>
<td>{conf['segment_iou']['SOUTH_CHINA_SEA']:.4f}</td></tr></table>
<p class="sub">Source: CONFIRMATORY_EVALUATION_RESULTS.json (published
evidence; the 26-unit cohort is CONSUMED_CONFIRMATORY and is never re-read).
Every Phase VIII panel states what this means for its own geography.</p>

<h2>Regional prediction manifest (Phase VIII panels; dual frozen checkpoints)</h2>
<table><tr><th>region</th><th>cell</th><th>segment</th><th>obs</th>
<th>pred km² V5</th><th>pred km² PC_C5</th><th>CMSA_2020 km² eval</th>
<th>valid %</th><th>dual disagree mean</th><th>&gt;0.5 %</th>
<th>confidence qualification</th></tr>
{reg_rows}</table>
<p class="sub">Predicted km² are model outputs at each checkpoint's frozen
threshold — <b>never confirmed Spartina area</b> (GOLD = 0 repo-wide).</p>

<h2>Phase VIII region panels</h2>
{region_sections}

<h2>Management cases (Chongming M3 / Jiuduansha M4) — confirmed evidence vs model signal</h2>
<table><tr><th>case</th><th>CMSA_2020 ref km² (2020 vintage)</th>
<th>2020 baseline (V5 / PC_C5 km²)</th><th>latest stage</th>
<th>causality annotation</th></tr>{mgmt_rows}</table>
{case_sections}

<h2>San Francisco Bay — DATA_BOUND + Landsat 8/9 extension patch plan</h2>
<div class="pending warn"><b>SF Bay remains DATA_BOUND_NO_10M_INFERENCE</b>
— no on-disk 10 m S2 product covers the bbox; NO model inference exists for
SF Bay. The Phase VII status is carried forward: the existing GEE script
(<code>scripts/benchmarks/spartinashift/run_phase6_intl_sfbay_gee.py</code>)
hardcodes <code>YEARS=[2004..2009]</code> and LT05/LE07 collections — it is
NOT a ready extension script, so no new GEE job was run. The exact L8/9
diff requirements are printed on the panel and recorded in
REGIONAL_PREDICTION_MANIFEST_VIII.json (<code>sfbay_l89_patch_plan</code>).</div>
{sfbay_fig}

<h2>NEW region — native US Atlantic populations (presence-only context)</h2>
<table><tr><th>kept_primary target records (global)</th><th>native US Atlantic/Gulf subset</th>
<th>US east of −100°</th><th>Canadian east coast</th><th>year range</th>
<th>basis (top)</th><th>establishment labels usable</th></tr>
<tr><td>{atl['n_kept_primary_target']}</td><td>{atl['n_native_atlantic']}</td>
<td>{atl['n_us_east']}</td><td>{atl['n_ca_east']}</td>
<td>{atl['year_min']}–{atl['year_max']}</td>
<td>{esc(', '.join(f'{k} {v}' for k, v in list(atl['basis'].items())[:2]))}</td>
<td>{sum(v for k, v in atl['establishment'].items() if k != 'unlabelled')} of {atl['n_native_atlantic']}</td></tr></table>
<p class="sub">Species-specific <i>S. alterniflora</i> records only (US east
of −100° + Canadian east coast), from
GLOBAL_SPECIES_EVIDENCE_DEDUPLICATED.csv — presence evidence, never pixel
labels; points ≠ mapped extent; no on-disk imagery → no prediction layer
exists or is implied.</p>
{atl_fig}

<h2>ATLAS_PANEL_INDEX.csv (machine-readable panel inventory)</h2>
<table><tr><th>region</th><th>file</th><th>layers included</th><th>obs dates</th>
<th>uncertainty source</th><th>confidence qualification</th></tr>{idx_rows}</table>

<h2>Phase VI panels that remain authoritative (unchanged)</h2>
<div class="sub">The US_PACIFIC zero-shot San Diego panels
(ATLAS_USPACIFIC_*_PANELS.png), the per-stage 10-panel region sets and the
Phase VI uncertainty report are NOT redone here — see
<code>benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_vi/</code> and
<a href="{PHASE_VI_DASH}">{PHASE_VI_DASH}</a>. The Phase VIII region
re-inference is deterministic and identical to those rows.</div>

<h2>Standing caveats</h2>
<ul class="sub">{caveats}</ul>

<footer>Anti-fabrication: every number on this page traces to
benchmarks/spartinashift/v1_benchmark/phase2/atlas_phase_viii/
REGIONAL_PREDICTION_MANIFEST_VIII.json, ATLAS_PANEL_INDEX.csv or the embedded
atlas outputs. NO_VALID_OBSERVATION grey ≠ absence. Predicted extent is never
species truth. Confirmed management facts are only G1-VERIFIED document
figures. Generated by scripts/atlas/build_atlas_dashboard_phase_viii.py at
{gen_ts}.</footer>
</body></html>
"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    print(f"wrote {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    build()
