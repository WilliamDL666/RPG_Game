"""Table for ab.ps1: median GPU time per pass and per set over all runs, readings disturbed by other programs left out. Ends with 3 while a set has fewer than two good turns."""
import csv, datetime as dt, json, os, re, statistics as st, sys

J = json.load(open(sys.argv[1], encoding="utf-8-sig"))
if "runs" not in J: J = {"runs": [J], "plan": J["plan"], "rows": J["rows"], "last": True}
as_list = lambda v: v if isinstance(v, list) else [v] if v else []
stamp = lambda t: dt.datetime.strptime(t, "%Y.%m.%d-%H.%M.%S")
plan, sums, bad = as_list(J["plan"]), {}, []
for run in as_list(J["runs"]):
    start, end, perf = {}, {}, {}
    for line in open(run["log"], encoding="utf-8", errors="replace"):
        m = re.match(r"\[([\d.]+-[\d.]+):(\d+)\]", line)
        if not m: continue
        at = stamp(m[1]) + dt.timedelta(milliseconds=int(m[2]))
        if s := re.search(r"script HvPerf (\S+)", line): start[s[1]] = at
        elif s := re.search(r"perf (\S+): ([\d.]+) ms avg.*?slowest 5% ([\d.]+) ms.*?game ([\d.]+), draw ([\d.]+), GPU ([\d.]+)", line): end[s[1]] = at; perf[s[1]] = [float(x) for x in s.groups()[1:]]
        elif re.search(r"Fatal error|Ensure condition|Failed to compile", line): print(line.strip()[:200])
    watch = []
    for line in open(run["watch"], encoding="utf-8", errors="replace"):
        a = line.strip().split("|")
        if len(a) >= 2: watch.append((dt.datetime.strptime(a[0][:26], "%Y-%m-%dT%H:%M:%S.%f"), int(re.sub(r"\D", "", a[1]) or 0), a[2] if len(a) > 2 else ""))
    # A recording carries its start in local time in its name; the log is in UTC.
    recs = []
    for path in as_list(run["csv"]):
        if m := re.search(r"(\d{8}_\d{6})", os.path.basename(path)):
            recs.append((dt.datetime.strptime(m[1], "%Y%m%d_%H%M%S").astimezone(dt.timezone.utc).replace(tzinfo=None), path))
    for label in plan:
        if label not in perf: bad.append(f"{label} (not finished)"); continue
        near = [w for w in watch if start[label] - dt.timedelta(seconds=.6) <= w[0] <= end[label] + dt.timedelta(seconds=.6)]
        if not near or max(w[1] for w in near) > 12:
            bad.append(f"{label} ({max((w[1] for w in near), default=-1)} % by {max(near, key=lambda w: w[1])[2] if near else 'nobody watching'})"); continue
        case, name, _ = label.split("__")
        d = sums.setdefault(case, {}).setdefault(name, {})
        for k, v in zip(("frame", "slowest 5%", "game", "draw", "GPU"), perf[label]): d.setdefault("= " + k, []).append(v)
        path = next((p for t, p in recs if -1.5 <= (t - start[label]).total_seconds() <= 1.5), None)
        if not path: print(f"note: no recording for {label}"); continue
        table = list(csv.reader(open(path, encoding="utf-8", errors="replace"))); head = table[0]
        rows = [r for r in table[1:] if len(r) == len(head) and r[0] != head[0] and not r[0].startswith("[")]
        for i, h in enumerate(head):
            if h.startswith("GPU/") or h in ("RHI/DrawCalls", "RHI/PrimitivesDrawn", "GPUMem/LocalUsedMB", "GPUMem/LocalBudgetMB"):
                try: d.setdefault(h, []).append(st.median(float(r[i] or 0) for r in rows))
                except (ValueError, st.StatisticsError): pass
want = {tuple(p.split("__")[:2]) for p in plan}
need = min(2, max(int(p.split("__")[2]) for p in plan) + 1) if plan else 0
short = [f"{c} {n}" for c, n in sorted(want) if len(sums.get(c, {}).get(n, {}).get("= frame", [])) < need]
if short and not J["last"]:
    print(f"disturbed, once more: {', '.join(short)}"); sys.exit(3)
for case, sets in sums.items():
    names = list(sets)
    names.sort(key=lambda n: next(i for i, p in enumerate(plan) if p.startswith(f"{case}__{n}__")))
    print(f"\n{case}: ms, median of the turns" + " " * 14 + "".join(f"{n[:12]:>13}" for n in names) + f"   (turns {', '.join(str(len(sets[n]['= frame'])) for n in names)})")
    keys = [k for k in sets[names[0]] if k.startswith("= ")] + sorted((k for k in {k for n in names for k in sets[n]} if k.startswith("GPU/")), key=lambda k: -max(st.median(sets[n].get(k, [0])) for n in names))[:J["rows"]] + ["RHI/DrawCalls", "RHI/PrimitivesDrawn", "GPUMem/LocalUsedMB", "GPUMem/LocalBudgetMB"]
    for k in keys:
        v = [st.median(sets[n].get(k, [0])) for n in names]
        print(f"{k:44}" + "".join(f"{x:13.0f}" if x > 1000 else f"{x:13.2f}" for x in v))
if short: print("\nTOO FEW GOOD TURNS: " + ", ".join(short))
if bad: print("\nleft out: " + "; ".join(bad))
