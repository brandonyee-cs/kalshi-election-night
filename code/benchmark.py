"""Benchmark: starts from the poll-close price, reads it as an expected final margin, and updates on the public count only.
final margin M ~ N(mu0, s0^2); counted margin m at counted share s satisfies M - m ~ N(0, tau(s)^2) (tau from past shifts)."""
import numpy as np
from scipy.stats import norm
class ShiftTable:
    """tau(s): sd of (final margin - margin at counted share s), linear interpolation between bin centres."""
    def __init__(self, s_grid, tau): self.s, self.tau = np.asarray(s_grid), np.asarray(tau)
    def __call__(self, s): return np.interp(s, self.s, self.tau)
    @classmethod
    def fit(cls, s, resid, edges=(0, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .97, 1.0001), floor=0.003):
        s, resid = np.asarray(s), np.asarray(resid); xs, ts = [], []
        for lo, hi in zip(edges[:-1], edges[1:]):
            k = (s >= lo) & (s < hi)
            if k.sum() >= 30: xs.append(s[k].mean()); ts.append(max(np.sqrt(np.mean(resid[k] ** 2)), floor))
        ts = np.minimum.accumulate(ts)  # remaining uncertainty cannot rise with more votes counted
        return cls(xs, ts)
def prior_margin(p0, sigma0):
    p0 = np.clip(p0, 1e-4, 1 - 1e-4); return sigma0 * norm.ppf(p0)
def prob_D(mu0, sigma0, m, s, shift):
    tau = np.maximum(shift(s), 1e-4)
    prec = 1 / sigma0 ** 2 + 1 / tau ** 2
    mu = (mu0 / sigma0 ** 2 + m / tau ** 2) / prec
    out = norm.cdf(mu * np.sqrt(prec))
    return np.where(np.asarray(s) <= 0, norm.cdf(mu0 / sigma0), out)
