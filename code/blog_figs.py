"""Build the technical blog post (~/bdyee/blog/kalshi-midterm-grant/index.html) with four inline SVG figures in the nyxius.io/blog figure format
(660x360 viewBox, #2a2a2a gridlines, #8c8c8c labels, data-s series recoloured by CSS, figcaption 'Figure N.'). Every plotted value is read from
data/derived files: aggregates only, no Kalshi price series."""
import math, os
import numpy as np, pandas as pd
D = os.path.expanduser("~/kalshi-election-night/data/derived"); OUT = os.path.expanduser("~/bdyee/blog/kalshi-midterm-grant/index.html")
W, H = 660, 360; L, R, T, B = 70, 640, 46, 300
FONT = 'font-family="Source Serif 4, Georgia, serif"'
def f(x): return f"{x:.1f}"
def axis_y(ticks, ymin, ymax, fmt):
    s = ""
    for v in ticks:
        y = B - (v - ymin) / (ymax - ymin) * (B - T)
        s += f'<line x1="{L}" x2="{R}" y1="{f(y)}" y2="{f(y)}" stroke="#2a2a2a" stroke-width="1"/><text x="{L-8}" y="{f(y+4)}" font-size="12" fill="#8c8c8c" text-anchor="end">{fmt(v)}</text>'
    return s
def legend(items):
    s, x = "", L
    for lab, kind, sn in items:
        if kind == "line": s += f'<line data-s="{sn}" x1="{x}" x2="{x+24}" y1="16" y2="16" stroke="#ffffff" stroke-width="2"/><circle data-s="{sn}" cx="{x+12}" cy="16" r="3.5" fill="#ffffff"/>'
        elif kind == "open": s += f'<line data-s="{sn}" x1="{x}" x2="{x+24}" y1="16" y2="16" stroke="#ffffff" stroke-width="2"/><circle data-s="{sn}" cx="{x+12}" cy="16" r="3.5" fill="#000000" stroke="#ffffff" stroke-width="2"/>'
        else: s += f'<rect data-band x="{x}" y="10" width="12" height="12" fill="#3a3a3a"/>'
        s += f'<text x="{x+30}" y="20" font-size="13" fill="#ffffff">{lab}</text>'; x += 30 + 7.2 * len(lab) + 22
    return s
def svg(label, inner): return f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{label}" {FONT}>{inner}</svg>'

# ---- Figure 1: lead by comparator (forest plot)
t1 = pd.read_csv(f"{D}/table1_civicapi.csv"); pe = pd.read_csv(f"{D}/table1_paper_export.csv"); fam = pd.read_csv(f"{D}/table_family.csv"); t2 = pd.read_csv(f"{D}/table2_civicapi.csv")
cmp_ = pd.read_csv(f"{D}/table_comparators.csv"); orc = pd.read_csv(f"{D}/oracle_min_c_sigma0.csv").set_index("stat")
r1 = pe[pe.row == "row 1"].iloc[0]
def t1row(key):
    m = t1[t1["sample"].str.contains(key, regex=False)]; return m.iloc[0]
r3 = t1row("without the five races with the largest")
fm = fam[(fam.argmin_version.notna())]; fm1 = fm[fm.stat == "row1"].iloc[-1]; fm3 = fm[fm.stat == "row3"].iloc[-1]
idc = [c for c in t2.columns if c.lower() in ("id", "row", "row_id", "rowid")][0]
lo1 = t2[t2[idc] == "T2.33"].iloc[0]; lo3 = t2[t2[idc] == "T2.35"].iloc[0]
gcol = [c for c in t2.columns if c in ("ll_gap", "gap")][0]; lcol = [c for c in t2.columns if c in ("ll_lo", "lo")][0]; hcol = [c for c in t2.columns if c in ("ll_hi", "hi")][0]
c1 = cmp_[cmp_.row == "C1"].iloc[0]; c2 = cmp_[cmp_.row == "C2"].iloc[0]
rows = [("Poll-close price held fixed", (c1.ll_gap, c1.ll_lo, c1.ll_hi), (c2.ll_gap, c2.ll_lo, c2.ll_hi)),
        ("Frozen count-only forecaster", (r1.ll_gap, r1.ll_lo, r1.ll_hi), (r3.ll_gap, r3.ll_lo, r3.ll_hi)),
        ("Weakest of 18 versions", (fm1.est, fm1.lo, fm1.hi), (fm3.est, fm3.lo, fm3.hi)),
        ("Tuned leave-one-state-out", (lo1[gcol], lo1[lcol], lo1[hcol]), (lo3[gcol], lo3[lcol], lo3[hcol])),
        ("Hardest found by search", (orc.loc["row1", "est"], orc.loc["row1", "lo_min_inside_resample"], orc.loc["row1", "hi_min_inside_resample"]),
                                    (orc.loc["row3", "est"], orc.loc["row3", "lo_min_inside_resample"], orc.loc["row3", "hi_min_inside_resample"]))]
xmin, xmax = -0.05, 0.35; X = lambda v: L + 170 + (v - xmin) / (xmax - xmin) * (R - L - 170)
inner = legend([("Average lead", "line", 1), ("Without the five biggest wins", "open", 2)])
for v in np.arange(0, 0.36, 0.1): inner += f'<line x1="{f(X(v))}" x2="{f(X(v))}" y1="{T}" y2="{B}" stroke="#2a2a2a"/><text x="{f(X(v))}" y="{B+20}" font-size="12" fill="#8c8c8c" text-anchor="middle">{v:.1f}</text>'
inner += f'<line x1="{f(X(0))}" x2="{f(X(0))}" y1="{T}" y2="{B}" stroke="#8c8c8c" stroke-dasharray="3 3"/>'
step = (B - T) / len(rows)
for i, (lab, a, b) in enumerate(rows):
    y = T + step * (i + 0.5); inner += f'<text x="{L+160}" y="{f(y+4)}" font-size="13" fill="#ffffff" text-anchor="end">{lab}</text>'
    for (est, lo, hi), dy, sn, fill in ((a, -9, 1, "#ffffff"), (b, 9, 2, "#000000")):
        inner += f'<line data-s="{sn}" x1="{f(X(lo))}" x2="{f(X(hi))}" y1="{f(y+dy)}" y2="{f(y+dy)}" stroke="#ffffff" stroke-width="2"/><circle data-s="{sn}" cx="{f(X(est))}" cy="{f(y+dy)}" r="4" fill="{fill}" stroke="#ffffff" stroke-width="2"/>'
inner += f'<text x="{f((X(xmin)+R)/2)}" y="{B+42}" font-size="12" fill="#8c8c8c" text-anchor="middle">Lead of the market in log loss (positive favors the market)</text>'
fig1 = svg("Market lead by comparator, with and without the five biggest wins", inner)

# ---- Figure 2: civicAPI delay behind NYT (CCDF, log x)
ld = pd.read_csv(f"{D}/lag_distribution.csv"); ld = ld[ld.step_pp >= 1]; dl = ld.delay_min.values; n = len(dl)
xs = np.logspace(math.log10(0.5), math.log10(2000), 60); ys = np.array([(dl > x).mean() for x in xs])
LX = lambda v: L + (math.log10(v) - math.log10(0.5)) / (math.log10(2000) - math.log10(0.5)) * (R - L)
YY = lambda v: B - v / 1.0 * (B - T)
inner = legend([("Share of count changes civicAPI showed later than this", "line", 1)])
inner += axis_y([0, 0.25, 0.5, 0.75, 1.0], 0, 1.0, lambda v: f"{int(round(v*100))}%")
for v in [1, 10, 100, 1000]: inner += f'<line x1="{f(LX(v))}" x2="{f(LX(v))}" y1="{T}" y2="{B}" stroke="#2a2a2a"/><text x="{f(LX(v))}" y="{B+20}" font-size="12" fill="#8c8c8c" text-anchor="middle">{v}</text>'
inner += f'<polyline data-s="1" fill="none" stroke="#ffffff" stroke-width="2" points="' + " ".join(f"{f(LX(x))},{f(YY(y))}" for x, y in zip(xs, ys)) + '"/>'
for q, lab in ((0.5, "median"), (0.95, "95th percentile")):
    v = float(np.quantile(dl, q)); y = (dl > v).mean()
    inner += f'<circle data-s="1" cx="{f(LX(v))}" cy="{f(YY(y))}" r="4" fill="#ffffff"/><text x="{f(LX(v)+8)}" y="{f(YY(y)-8)}" font-size="12" fill="#ffffff">{lab}: {v:.1f} min</text>'
inner += f'<text x="{(L+R)//2}" y="{B+42}" font-size="12" fill="#8c8c8c" text-anchor="middle">Minutes civicAPI trailed the New York Times feed (log scale)</text>'
fig2 = svg("How late civicAPI trailed the New York Times feed", inner); n2 = n

# ---- Figure 3: response profile around the earlier clock (as-of coefficients)
sp = pd.read_csv(f"{D}/surprise_profile.csv"); a = sp[(sp.surprise == "cnt") & (sp.clock == "min") & (sp["sample"] == "all") & (sp.kind == "asof")].sort_values("tau_lo")
a = a[(a.tau_lo >= -10) & (a.tau_lo <= 10) & (a.tau_lo == a.tau_lo.round())]
ymin, ymax = -0.15, 0.25; PX = lambda t: L + (t + 10) / 20 * (R - L); PY = lambda v: B - (v - ymin) / (ymax - ymin) * (B - T)
inner = legend([("Price response per unit of surprise", "line", 1), ("95% interval", "band", 0)])
inner += axis_y([-0.1, 0, 0.1, 0.2], ymin, ymax, lambda v: f"{v:+.1f}" if v else "0")
for t in range(-10, 11, 5): inner += f'<text x="{f(PX(t))}" y="{B+20}" font-size="12" fill="#8c8c8c" text-anchor="middle">{t:+d}</text>'
up = " ".join(f"{f(PX(t))},{f(PY(h))}" for t, h in zip(a.tau_lo, a.boot_hi)); dn = " ".join(f"{f(PX(t))},{f(PY(l))}" for t, l in zip(a.tau_lo[::-1], a.boot_lo[::-1]))
inner += f'<polygon data-band points="{up} {dn}" fill="#3a3a3a" opacity="0.85"/>'
inner += f'<line x1="{f(PX(0))}" x2="{f(PX(0))}" y1="{T}" y2="{B}" stroke="#8c8c8c" stroke-dasharray="3 3"/><text x="{f(PX(0)+6)}" y="{T+14}" font-size="12" fill="#8c8c8c">earlier public clock</text>'
inner += f'<polyline data-s="1" fill="none" stroke="#ffffff" stroke-width="2" points="' + " ".join(f"{f(PX(t))},{f(PY(b))}" for t, b in zip(a.tau_lo, a.beta)) + '"/>'
for t, b in zip(a.tau_lo, a.beta): inner += f'<circle data-s="1" cx="{f(PX(t))}" cy="{f(PY(b))}" r="3" fill="#ffffff"/>'
inner += f'<text x="{(L+R)//2}" y="{B+42}" font-size="12" fill="#8c8c8c" text-anchor="middle">Minutes from the earlier of civicAPI\'s and the Times\' update time</text>'
fig3 = svg("Price response to a count batch around the earlier public clock", inner)

# ---- Figure 4: net-of-speed lead against assumed lag
ls = pd.read_csv(f"{D}/lag_sensitivity.csv"); ls = ls[ls.L_min <= 60]
ymin, ymax = -0.1, 0.25; PX = lambda t: L + t / 60 * (R - L); PY = lambda v: B - (v - ymin) / (ymax - ymin) * (B - T)
inner = legend([("Lead, races 10 to 90 percent", "line", 1), ("Without the five biggest wins", "line", 2)])
inner += axis_y([-0.1, 0, 0.1, 0.2], ymin, ymax, lambda v: f"{v:.1f}")
for t in (0, 10, 20, 30, 60): inner += f'<text x="{f(PX(t))}" y="{B+20}" font-size="12" fill="#8c8c8c" text-anchor="middle">{t}</text>'
inner += f'<line x1="{L}" x2="{R}" y1="{f(PY(0))}" y2="{f(PY(0))}" stroke="#8c8c8c" stroke-width="1"/>'
for samp, sn in (("row 6 type (10-90%)", 1), ("row 7 type (drop 5 largest)", 2)):
    d = ls[ls["sample"] == samp].sort_values("L_min")
    up = " ".join(f"{f(PX(t))},{f(PY(h))}" for t, h in zip(d.L_min, d.hi)); dn = " ".join(f"{f(PX(t))},{f(PY(l))}" for t, l in zip(d.L_min[::-1], d.lo[::-1]))
    inner += f'<polygon data-band points="{up} {dn}" fill="#3a3a3a" opacity="0.5"/>'
    inner += f'<polyline data-s="{sn}" fill="none" stroke="#ffffff" stroke-width="2" points="' + " ".join(f"{f(PX(t))},{f(PY(g))}" for t, g in zip(d.L_min, d.gap)) + '"/>'
    for t, g in zip(d.L_min, d.gap): inner += f'<circle data-s="{sn}" cx="{f(PX(t))}" cy="{f(PY(g))}" r="3.5" fill="#ffffff"/>'
inner += f'<text x="{(L+R)//2}" y="{B+42}" font-size="12" fill="#8c8c8c" text-anchor="middle">Assumed minutes between a county\'s release and civicAPI\'s snapshot</text>'
fig4 = svg("Market lead net of speed against assumed civicAPI lag", inner)

# ---- numbers quoted in the text (read from files)
q = dict(lead=r1.ll_gap, trim=r3.ll_gap, carry=c1.ll_gap, med=float(np.quantile(dl, .5)), p95=float(np.quantile(dl, .95)), n=n2)
caps = {
 1: f"Figure 1. The price beat every count-only forecaster, by less once the hardest is used. Each row is a comparator. The filled dot is the average lead in log loss over the 91 races still uncertain at poll close, the open dot drops the five races with the biggest leads, and the lines are 95 percent intervals that resample states. The hardest comparator comes from a search over settings run after the data were in, so its interval pays for the search.",
 2: f"Figure 2. civicAPI is the later clock, with a long tail. Each of {q['n']:,} count changes of at least one percentage point of the expected vote is timed in both civicAPI's snapshots and the New York Times feed, and the curve is the share civicAPI showed later than a given number of minutes.",
 4: "Figure 4. The price does not move toward a count batch before the earlier public clock, but the test is weak. Each point is how far the price had moved from a base just before the batch, to the minute shown, per unit of surprise in the batch, with a 95 percent interval over states. The test could only detect a head start worth about two thirds of the whole response.",
 3: "Figure 3. The lead net of speed shrinks as civicAPI's lag is assumed larger. If its saves trail releases by 10 minutes the trimmed lead is 0.028 and its interval reaches zero.",
}
P = lambda s: f"          <p>{s}</p>"
FIG = lambda n, svgs: f'          <figure>\n            {svgs}\n            <figcaption>{caps[n]}</figcaption>\n          </figure>'
body = "\n".join([
 P("i wanted to know whether kalshi's election-night prices beat just reading the vote count, so for all 506 house, senate and governor races in 2026 i built a stand-in forecaster that starts from the price at poll close and moves only when the public count moves, then scored the price against it with log loss, where lower is better and giving the eventual winner 90 percent costs 0.11."),
 FIG(1, fig1),
 P(f"the price won, but by less than it first looked, because one arkansas race is about a third of the {q['lead']:.3f} headline, and against the hardest stand-in i could build the trimmed lead is something the data can't tell apart from zero, although holding the poll close price fixed all night loses to the market by {q['carry']:.3f}."),
 P(f"what i can't say is where the lead came from, since civicapi's timestamps are save times and not release times, and it runs behind the new york times feed by {q['med']:.1f} minutes at the median with a tail past two hours."),
 FIG(2, fig2),
 FIG(3, fig4),
 P("i also tested whether the price moves toward a batch of votes before the earlier public clock shows it, using about half a million trades, and it doesn't, but the test could only have caught a head start worth about two thirds of the whole response, so i didn't see a head start and i can't rule one out."),
 FIG(4, fig3),
 P("decision desk hq's millisecond county updates would turn the release time from a bound into a number, and the pipeline reruns on that file unchanged, hence until then this is a draft and none of the numbers are final."),
])
src = open(os.path.expanduser("~/bdyee/blog/battlecode-2026/index.html")).read()
head = src.split('<main class="content top">')[0].replace("cambridge battlecode 2026 · Brandon Yee", "kalshi's election-night prices against the public vote count · Brandon Yee").replace("scouting 156,000 ranked games instead of guessing in a strategy tournament", "election-night prices against a count-only forecaster, and what a vote-count clock can and cannot say about speed")
page = head + f'''<main class="content top">
      <article class="post">
        <a class="back" href="/blog/">&larr; blog</a>
        <h1 class="post-title">kalshi's election-night prices against the public vote count</h1>
        <p class="post-sub">election-night prices against a count-only forecaster, and what a vote-count clock can and cannot say about speed</p>
        <p class="byline">dec 2026 · technical writeup · pre-decision-desk-hq draft, numbers not final</p>
        <div class="body">
{body}
        </div>
      </article>
    </main>
  </div>

  <script src="/site.js"></script>
  <script src="/blog/fx.js"></script>
</body>
</html>
'''
open(OUT, "w").write(page); print("wrote", OUT, len(page), q)
