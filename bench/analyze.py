#!/usr/bin/env python3
"""Régénère tous les CSV de figures et les PNG depuis raw/.   Usage : python bench/analyze.py"""
import glob, os, re
import pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

TRIM_S = 5  # secondes ignorées au début de chaque run (montée en charge)
os.makedirs("figures", exist_ok=True)

def load(path):
    d = pd.read_csv(path)
    d["SERVER_MS"] = pd.to_numeric(d["SERVER_MS"], errors="coerce")
    return d

def summarize(d):
    t0 = d["T_START"].min()
    w = d[d["T_START"] >= t0 + TRIM_S]
    ok = w[w["STATUS"] == 200]
    dur = (w["T_START"].max() - w["T_START"].min()) or 1
    return dict(n_req=len(w), n_ok=len(ok), n_fail=len(w) - len(ok),
                codes=";".join(f"{k}:{v}" for k, v in w["STATUS"].value_counts().items()),
                instances=ok["INSTANCE"].nunique(),
                throughput_rps=len(ok) / dur,
                client_median_ms=ok["LATENCY_MS"].median(),
                server_median_ms=ok["SERVER_MS"].median())

# ---------- Partie 1
rows = []
for f in sorted(glob.glob("raw/p1_*.csv")):
    pre = re.match(r"p1_(.*)\.csv", os.path.basename(f)).group(1)
    rows.append(dict(prefix=pre, **summarize(load(f))))
p1 = pd.DataFrame(rows)
if len(p1):
    p1.to_csv("figures/part1_all.csv", index=False)
    a = []
    for pre, fac, v in [("u100","U",100),("base","U",1000),("u10000","U",10000),
                        ("p10","P",10),("base","P",20),("p100","P",100),("p1000","P",1000)]:
        r = p1[p1.prefix == pre]
        if len(r): a.append(dict(factor=fac, value=v, server_median_ms=r.server_median_ms.iloc[0]))
    a = pd.DataFrame(a); a.to_csv("figures/fig1a.csv", index=False)
    fig, ax = plt.subplots()
    for fac, g in a.groupby("factor"):
        ax.plot(g.value, g.server_median_ms, "o-", label=fac)
    ax.set_xscale("log"); ax.set_xlabel("valeur du facteur (U ou P)"); ax.set_ylabel("temps serveur médian (ms)")
    ax.set_title("Fig 1a – autres paramètres à la valeur de référence (U=1000,P=20,F=20)"); ax.legend()
    fig.savefig("figures/fig1a.png", dpi=130); plt.close(fig)
    b = p1[p1.prefix.str.fullmatch(r"f\d+")].copy(); b["F"] = b.prefix.str[1:].astype(int); b = b.sort_values("F")
    b[["F","server_median_ms","client_median_ms","instances","codes"]].rename(
        columns={"F":"F_followees"}).to_csv("figures/fig1b.csv", index=False)
    fig, ax = plt.subplots()
    ax.plot(b.F, b.server_median_ms, "o-", label="serveur (Server-Timing)")
    ax.plot(b.F, b.client_median_ms, "s-", label="client")
    ax.set_xlabel("F (followees)"); ax.set_ylabel("médiane (ms)")
    ax.set_title("Fig 1b – fixed1, -u 1, U=120, P=20"); ax.legend()
    fig.savefig("figures/fig1b.png", dpi=130); plt.close(fig)

# ---------- Partie 2 / 3
def part2(tag, out_csv):
    rows = []
    for f in sorted(glob.glob(f"raw/{tag}_n*_c*.csv")):
        n, c = map(int, re.search(r"_n(\d+)_c(\d+)", f).groups())
        rows.append(dict(N=n, C=c, **summarize(load(f))))
    if not rows: return None
    d = pd.DataFrame(rows).sort_values(["N","C"])
    d["little_latency_ms"] = d.C / d.throughput_rps * 1000
    d.to_csv(out_csv, index=False)
    return d

p2 = part2("p2", "figures/fig2.csv")
if p2 is not None:
    p2[["N","C","throughput_rps"]].to_csv("figures/fig2a.csv", index=False)
    p2[["N","C","client_median_ms","little_latency_ms"]].to_csv("figures/fig2b.csv", index=False)
    fig, ax = plt.subplots()
    for n, g in p2.groupby("N"): ax.plot(g.C, g.throughput_rps, "o-", label=f"N={n}")
    ax.set_xscale("log", base=2); ax.set_xlabel("concurrence C"); ax.set_ylabel("débit (req/s)")
    ax.set_title("Fig 2a – base (U=1000,P=20,F=20)"); ax.legend()
    fig.savefig("figures/fig2a.png", dpi=130); plt.close(fig)
    fig, ax = plt.subplots()
    for n, g in p2.groupby("N"):
        l, = ax.plot(g.C, g.client_median_ms, "o-", label=f"N={n} mesuré")
        ax.plot(g.C, g.little_latency_ms, "--", color=l.get_color(), label=f"N={n} Little (C/débit)")
    ax.set_xscale("log", base=2); ax.set_yscale("log")
    ax.set_xlabel("concurrence C"); ax.set_ylabel("latence médiane (ms)")
    ax.set_title("Fig 2b – latence et loi de Little"); ax.legend(fontsize=7)
    fig.savefig("figures/fig2b.png", dpi=130); plt.close(fig)

p3 = part2("p3", "figures/fig3_p3.csv")
if p3 is not None and p2 is not None:
    both = pd.concat([p2.assign(version="avant"), p3.assign(version="apres")])
    both[["version","N","C","throughput_rps","client_median_ms"]].to_csv("figures/fig3.csv", index=False)
    fig, ax = plt.subplots()
    for (v, n), g in both.groupby(["version","N"]):
        ax.plot(g.C, g.throughput_rps, "o-" if v=="avant" else "s--", label=f"{v}, N={n}")
    ax.set_xscale("log", base=2); ax.set_xlabel("concurrence C"); ax.set_ylabel("débit (req/s)")
    ax.set_title("Fig 3 – avant / après correction"); ax.legend()
    fig.savefig("figures/fig3.png", dpi=130); plt.close(fig)
print("OK : figures/ régénérées")
