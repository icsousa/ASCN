"""
Gráficos e tabela-resumo dos testes (Tarefa 2).

  plot_results.py loadtest <pasta>   # <pasta>/<cenário>/u<N>_stats.csv  (+ u<N>_cluster.csv)
  plot_results.py failover <pasta>   # <pasta>/<cenário>_stats_history.csv (+ <cenário>_events.csv)

Gera PNGs e um summary.md na própria pasta.
"""
import csv
import glob
import os
import re
import sys
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def fnum(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------- loadtest
def loadtest(root):
    scenarios = {}
    endpoints = defaultdict(dict)     # cenário -> users -> linhas por endpoint
    for d in sorted(glob.glob(os.path.join(root, "*"))):
        if not os.path.isdir(d):
            continue
        name = os.path.basename(d)
        rows = []
        for f in glob.glob(os.path.join(d, "u*_stats.csv")):
            users = int(re.search(r"u(\d+)_stats", f).group(1))
            data = read_csv(f)
            agg = next((r for r in data if r["Name"] == "Aggregated"), None)
            if not agg:
                continue
            reqs = fnum(agg["Request Count"])
            fails = fnum(agg["Failure Count"])
            cpu = {"warracker": [], "warrackerdb": []}
            replicas = []
            cf = os.path.join(d, f"u{users}_cluster.csv")
            if os.path.exists(cf):
                per_t = defaultdict(lambda: defaultdict(float))
                for r in read_csv(cf):
                    comp = "warrackerdb" if r["pod"].startswith("warrackerdb") else \
                           "warracker" if r["pod"].startswith("warracker-deployment") else None
                    if comp:
                        per_t[r["elapsed_s"]][comp] += fnum(r["cpu_millicores"])
                    replicas.append(fnum(r["warracker_ready"]))
                for t in per_t.values():
                    for comp in cpu:
                        cpu[comp].append(t.get(comp, 0.0))
            avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
            rows.append({
                "users": users,
                "rps": fnum(agg["Requests/s"]),
                "p50": fnum(agg["50%"]),
                "p95": fnum(agg["95%"]),
                "p99": fnum(agg["99%"]),
                "avg": fnum(agg["Average Response Time"]),
                "fail_pct": 100.0 * fails / reqs if reqs else 0.0,
                "cpu_app": avg(cpu["warracker"]),
                "cpu_db": avg(cpu["warrackerdb"]),
                "replicas": max(replicas) if replicas else 0,
            })
            endpoints[name][users] = [r for r in data if r["Name"] != "Aggregated"]
        if rows:
            scenarios[name] = sorted(rows, key=lambda r: r["users"])

    if not scenarios:
        print("Sem resultados em", root)
        return

    charts = [
        ("rps", "Débito (pedidos/s)", "throughput.png"),
        ("p95", "Latência p95 (ms)", "latency_p95.png"),
        ("p50", "Latência mediana (ms)", "latency_p50.png"),
        ("fail_pct", "Pedidos falhados (%)", "failures.png"),
        ("cpu_app", "CPU médio do Warracker (millicores, soma das réplicas)", "cpu_app.png"),
        ("cpu_db", "CPU médio do PostgreSQL (millicores)", "cpu_db.png"),
    ]
    for key, label, fname in charts:
        plt.figure(figsize=(6, 4))
        for name, rows in scenarios.items():
            plt.plot([r["users"] for r in rows], [r[key] for r in rows], marker="o", label=name)
        plt.xlabel("Utilizadores simultâneos")
        plt.ylabel(label)
        plt.grid(alpha=0.3)
        plt.legend()
        plt.tight_layout()
        plt.savefig(os.path.join(root, fname), dpi=150)
        plt.close()

    with open(os.path.join(root, "summary.md"), "w") as out:
        out.write("| Cenário | Utilizadores | Pedidos/s | Mediana (ms) | p95 (ms) | p99 (ms) | Falhas (%) "
                  "| CPU app (m) | CPU BD (m) | Réplicas (máx.) |\n|---|---|---|---|---|---|---|---|---|---|\n")
        for name, rows in scenarios.items():
            for r in rows:
                out.write(f"| {name} | {r['users']} | {r['rps']:.1f} | {r['p50']:.0f} | {r['p95']:.0f} | "
                          f"{r['p99']:.0f} | {r['fail_pct']:.2f} | {r['cpu_app']:.0f} | {r['cpu_db']:.0f} | "
                          f"{r['replicas']:.0f} |\n")
        out.write("\n## Latência p95 por endpoint (ms)\n\n")
        for name in scenarios:
            levels = sorted(endpoints[name])
            out.write(f"\n### {name}\n\n| Endpoint | " + " | ".join(f"{u} utiliz." for u in levels) +
                      " |\n|---|" + "---|" * len(levels) + "\n")
            names = sorted({r["Type"] + " " + r["Name"] for u in levels for r in endpoints[name][u]})
            for ep in names:
                cells = []
                for u in levels:
                    row = next((r for r in endpoints[name][u] if r["Type"] + " " + r["Name"] == ep), None)
                    cells.append(f"{fnum(row['95%']):.0f}" if row else "-")
                out.write(f"| {ep} | " + " | ".join(cells) + " |\n")
    print("Gráficos e summary.md em", root)


# ---------------------------------------------------------------- failover
def failover(root):
    files = sorted(glob.glob(os.path.join(root, "*_stats_history.csv")))
    if not files:
        print("Sem resultados em", root)
        return
    fig, axes = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
    lines = ["| Cenário | Pedidos | Falhas | Falhas (%) | Segundos com falhas |\n|---|---|---|---|---|\n"]
    for f in files:
        name = os.path.basename(f).replace("_stats_history.csv", "")
        rows = [r for r in read_csv(f) if r["Name"] == "Aggregated"]
        if not rows:
            continue
        t0 = fnum(rows[0]["Timestamp"])
        t = [fnum(r["Timestamp"]) - t0 for r in rows]
        rps = [fnum(r["Requests/s"]) for r in rows]
        fps = [fnum(r["Failures/s"]) for r in rows]
        axes[0].plot(t, rps, label=name)
        axes[1].plot(t, fps, label=name)
        ev = os.path.join(root, f"{name}_events.csv")
        if os.path.exists(ev):
            for e in read_csv(ev):
                x = fnum(e["epoch"]) - t0
                for ax in axes:
                    ax.axvline(x, color="red", linestyle="--", alpha=0.6)
                axes[0].annotate("réplica apagada", (x, 1), fontsize=8, color="red", ha="left")
        total = fnum(rows[-1]["Total Request Count"])
        fails = fnum(rows[-1]["Total Failure Count"])
        bad_s = sum(1 for v in fps if v > 0)
        lines.append(f"| {name} | {total:.0f} | {fails:.0f} | {100 * fails / total if total else 0:.2f} | {bad_s} |\n")
    axes[0].set_ylabel("Pedidos/s")
    axes[1].set_ylabel("Falhas/s")
    axes[1].set_xlabel("Tempo (s)")
    for ax in axes:
        ax.grid(alpha=0.3)
        ax.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(root, "failover.png"), dpi=150)
    with open(os.path.join(root, "summary.md"), "w") as out:
        out.writelines(lines)
    print("Gráfico e summary.md em", root)


if __name__ == "__main__":
    {"loadtest": loadtest, "failover": failover}[sys.argv[1]](sys.argv[2])
