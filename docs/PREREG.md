# Pre-analysis plan (draft, to be frozen before scoring the full data)

Freeze by committing this file, tagging `prereg-v1`, and posting the hash. Any later change is listed as old to new.

**Universe.** All 506 civicAPI US House, Senate and Governor races of 2026-11-03 that have a Kalshi winner market with a Democratic and a Republican contract and a Democratic or Republican winner. Races won by others are counted and listed, not scored.

**Unit and window.** A snapshot is a civicAPI county-level save from the first one at or after poll close until Kalshi's market close. The scored market price is the midpoint of yes bid and ask closes when the spread is 0.06 or less, otherwise the last such midpoint (all-spreads midpoint as a robustness row); at snapshot time plus 2 minutes (last candle at or before that minute). The share counted s for 2026 is NYT's expected-vote share at its last update at or before the snapshot. Original wording: the midpoint of yes bid and ask closes at snapshot time plus 2 minutes (last candle at or before that minute).

**Benchmark.** Poll-close price p0 (last candle at or before poll close, rejected if older than 60 minutes) read as expected final margin mu0 = sigma0 * Phi^-1(p0). With counted share s and counted margin m, the final margin has posterior mean and variance from combining N(mu0, sigma0^2) with N(m, tau(s)^2), where tau(s) is the root mean square of (certified or last available final margin minus margin when share s was counted) in the 839 House, Senate and Governor races of 2020 and 2024 in NYT's election-night feeds (`data/inputs/shift_2020_24.csv`), with s the NYT expected-vote share. The probability that the Democrat wins is Phi(posterior mean / posterior sd). Primary: sigma0 = 0.0908 (95% bootstrap 0.064 to 0.114), the maximum-likelihood value for N(sigma0 * Phi^-1(p0), sigma0^2) as the law of the certified final margin, fitted on the 47 House, Senate and Governor races of 2024 that have a Jacob-pilot Kalshi poll-close price (`code/fit_sigma0.py`, `data/inputs/sigma0_2024.json`); Kalshi's margin markets cover too few 2026 races to use. tau uses the certified final margin. Robustness row 4: sigma0 (MLE) and tau (leave-one-state-out) tuned on 2026 outcomes.

**Scores.** Log loss (probabilities clipped to [0.001, 0.999]) and Brier score of the eventual winner's probability. Race score is the mean over its snapshots, except Table 1 row 2 which weights snapshots equally.

**Table 1 rows, in order.** (1) races priced 10 to 90% at poll close; (2) same, snapshots weighted equally; (3) same without the five largest-gap races; (4) same, benchmark uncertainty tuned on 2026; (5) all races; (6) row 1 with the market scored at its price one minute before the previous snapshot (stale bound); (7) row 3 under the stale bound. Fresh bound (price one minute before the current snapshot) reported beside rows 6 and 7. Intervals: 95% percentile from 2,000 resamples of states.

**Speed split.** Total lead = row 1. Net of speed = market scored before release. With DDHQ times the release minute is exact; with civicAPI, both bounds are reported. The net lead counts only if its interval excludes zero under every benchmark specified here.

**Power.** Pilot-based: 80% power for a log-loss lead near 0.08 overall, 0.07 net of speed, 0.02 speed share, with 88 races in 34 states. Recompute with the realized number of races priced 10 to 90 and states; report.

**Fixed on 2026-12-15 (owner delegated the choices to the assistant).** Share counted: NYT eevp. Price rule: spread 0.06 or less, with all spreads as a robustness run reported beside Table 1. Sigma0: the 2024 fit above.

**Not decided here.** The AP-call comparison, and the county-level speed regressions. Each is added as a dated amendment before it is run.
