# """Çok yangınlı analiz hattı komut satırı arayüzü.

#     wildfire manavgat
#     wildfire marmaris --skip compute_dnbr
#     wildfire manavgat --from het_method
#     wildfire manavgat --only model_recovery het_skill
# """
# import argparse
# import os
# import platform
# import subprocess
# import sys
# import time
# from datetime import datetime

# import pandas as pd

# from wildfire.events import EVENTS, ROOT, event_paths, get_event
# from wildfire.console import basari, bilgi, hata, renklendir

# STEPS = [
#     ("compute_dnbr", "1_severity/compute_dnbr.py", True),
#     ("classify_severity", "1_severity/classify_severity.py", True),
#     ("build_timeseries", "2_timeseries/build_timeseries.py", True),
#     ("build_dense_timeseries", "2_timeseries/build_dense_timeseries.py", True),
#     ("build_prefire_baseline", "2_timeseries/build_prefire_baseline.py", True),
#     ("estimate_recovery_time", "2_timeseries/estimate_recovery_time.py", False),
#     ("analyze_recovery_drivers", "3_drivers/analyze_recovery_drivers.py", True),
#     ("model_recovery", "3_drivers/model_recovery.py", False),
#     ("recovery_metrics", "3_drivers/recovery_metrics.py", False),
#     ("het_method", "4_het/het_method.py", False),
#     ("het_diagnostics", "4_het/het_diagnostics.py", False),
#     ("het_calibration", "4_het/het_calibration.py", False),
#     ("het_skill", "4_het/het_skill.py", False),
#     ("het_reliability", "4_het/het_reliability.py", True),
#     ("het_scales", "4_het/het_scales.py", False),
#     ("het_illumination", "4_het/het_illumination.py", True),
#     ("export_geopackage", "5_export/export_geopackage.py", False),
# ]


# def run_step(name, script, event_name, logs_dir):
#     """Betiği alt süreçte çalıştırır; (çıkış kodu, duvar saati s, CPU s, tepe bellek MB)."""
#     env = dict(
#         os.environ,
#         MPLBACKEND="Agg",
#         PYTHONUNBUFFERED="1",
#         WILDFIRE_EVENT=event_name,
#     )
#     log_path = logs_dir / f"{name}.txt"
#     t0 = time.perf_counter()
#     with open(log_path, "w") as log:
#         proc = subprocess.Popen(
#             [sys.executable, str(ROOT / "scripts" / script)],
#             stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, env=env,
#         )
#         _, status, usage = os.wait4(proc.pid, 0)   # Linux/WSL: alt sürecin kaynak kullanımı
#     wall = time.perf_counter() - t0
#     code = os.waitstatus_to_exitcode(status)
#     cpu = usage.ru_utime + usage.ru_stime
#     peak_mb = usage.ru_maxrss / 1024
#     return code, wall, cpu, peak_mb


# def run_pipeline(event_name, start=None, only=None, skip=()):
#     event = get_event(event_name)
#     paths = event_paths(event, create=True)
#     perf_csv = paths.tables_dir / "performance.csv"
#     names = [s[0] for s in STEPS]

#     steps = STEPS[names.index(start):] if start else STEPS
#     if only:
#         steps = [s for s in steps if s[0] in only]
#     steps = [s for s in steps if s[0] not in skip]

#     if not steps:
#         print("Çalıştırılacak adım yok.")
#         return 0

#     prev = pd.read_csv(perf_csv) if perf_csv.exists() else pd.DataFrame()
#     rows = []
#     print(f"Olay: {event.title} ({event.name})")
#     print(f"Python {platform.python_version()}, {os.cpu_count()} çekirdek, {platform.system()} {platform.release()}")
#     for name, script, network in steps:
#         print(f"→ {name} ...", end=" ", flush=True)
#         code, wall, cpu, peak = run_step(name, script, event.name, paths.logs_dir)
#         print(f"{'tamam' if code == 0 else f'HATA (çıkış {code})'}  {wall:7.1f} s  "
#               f"CPU {cpu:7.1f} s  tepe bellek {peak:6.0f} MB")
#         rows.append({
#             "adim": name,
#             "betik": f"scripts/{script}",
#             "ag_erisimi": "evet" if network else "hayır",
#             "sure_s": round(wall, 1),
#             "cpu_s": round(cpu, 1),
#             "cpu_orani": round(cpu / wall, 2) if wall > 0 else None,
#             "tepe_bellek_mb": round(peak),
#             "cikis_kodu": code,
#             "tarih": datetime.now().strftime("%Y-%m-%d %H:%M"),
#         })
#         if code != 0:
#             print(f"  ayrıntı: {paths.logs_dir / (name + '.txt')}")
#             break

#     new = pd.DataFrame(rows)
#     if not prev.empty:
#         prev = prev[~prev["adim"].isin(new["adim"])]
#         new = pd.concat([prev, new], ignore_index=True)
#     order = {n: i for i, n in enumerate(names)}
#     new = new.sort_values("adim", key=lambda s: s.map(order)).reset_index(drop=True)
#     new.to_csv(perf_csv, index=False)
#     print(f"\nKaydedildi: {perf_csv}")
#     return 0 if all(r["cikis_kodu"] == 0 for r in rows) else 1


# def build_parser():
#     names = [s[0] for s in STEPS]
#     ap = argparse.ArgumentParser(
#         prog="wildfire",
#         description="Çok yangınlı uydu tabanlı toparlanma analizi.",
#     )
#     ap.add_argument("event", choices=sorted(EVENTS), help="çalıştırılacak yangın olayı")
#     ap.add_argument("--from", dest="start", choices=names, help="bu adımdan başla")
#     ap.add_argument("--only", nargs="+", choices=names, help="yalnızca bu adımlar")
#     ap.add_argument("--skip", nargs="+", choices=names, default=[], help="bu adımları atla")
#     return ap


# def main(argv=None):
#     args = build_parser().parse_args(argv)
#     sys.exit(run_pipeline(args.event, start=args.start, only=args.only, skip=args.skip))


# if __name__ == "__main__":
#     main()
"""Çok yangınlı analiz hattı komut satırı arayüzü.

    wildfire manavgat
    wildfire marmaris --skip compute_dnbr
    wildfire manavgat --from het_method
    wildfire manavgat --only model_recovery het_skill
"""
import argparse
import os
import platform
import subprocess
import sys
import time
from datetime import datetime

import pandas as pd

from wildfire.console import basari, bilgi, hata, renklendir, uyari
from wildfire.events import EVENTS, ROOT, event_paths, get_event

STEPS = [
    ("compute_dnbr", "1_severity/compute_dnbr.py", True),
    ("classify_severity", "1_severity/classify_severity.py", True),
    ("build_timeseries", "2_timeseries/build_timeseries.py", True),
    ("build_dense_timeseries", "2_timeseries/build_dense_timeseries.py", True),
    ("build_prefire_baseline", "2_timeseries/build_prefire_baseline.py", True),
    ("estimate_recovery_time", "2_timeseries/estimate_recovery_time.py", False),
    ("analyze_recovery_drivers", "3_drivers/analyze_recovery_drivers.py", True),
    ("model_recovery", "3_drivers/model_recovery.py", False),
    ("recovery_metrics", "3_drivers/recovery_metrics.py", False),
    ("het_method", "4_het/het_method.py", False),
    ("het_diagnostics", "4_het/het_diagnostics.py", False),
    ("het_calibration", "4_het/het_calibration.py", False),
    ("het_skill", "4_het/het_skill.py", False),
    ("het_reliability", "4_het/het_reliability.py", True),
    ("het_scales", "4_het/het_scales.py", False),
    ("het_illumination", "4_het/het_illumination.py", True),
    ("export_geopackage", "5_export/export_geopackage.py", False),
]


def run_step(name, script, event_name, logs_dir):
    """Betiği alt süreçte çalıştırır; (çıkış kodu, duvar saati s, CPU s, tepe bellek MB)."""
    env = dict(
        os.environ,
        MPLBACKEND="Agg",
        PYTHONUNBUFFERED="1",
        WILDFIRE_EVENT=event_name,
    )
    env.pop("FORCE_COLOR", None)  # Log dosyalarına ANSI kodu sızmasın
    log_path = logs_dir / f"{name}.txt"
    t0 = time.perf_counter()
    with open(log_path, "w") as log:
        proc = subprocess.Popen(
            [sys.executable, str(ROOT / "scripts" / script)],
            stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, env=env,
        )
        _, status, usage = os.wait4(proc.pid, 0)   # Linux/WSL: alt sürecin kaynak kullanımı
    wall = time.perf_counter() - t0
    code = os.waitstatus_to_exitcode(status)
    cpu = usage.ru_utime + usage.ru_stime
    peak_mb = usage.ru_maxrss / 1024
    return code, wall, cpu, peak_mb


def run_pipeline(event_name, start=None, only=None, skip=()):
    event = get_event(event_name)
    paths = event_paths(event, create=True)
    perf_csv = paths.tables_dir / "performance.csv"
    names = [s[0] for s in STEPS]

    steps = STEPS[names.index(start):] if start else STEPS
    if only:
        steps = [s for s in steps if s[0] in only]
    steps = [s for s in steps if s[0] not in skip]

    if not steps:
        uyari("Çalıştırılacak adım yok.")
        return 0

    prev = pd.read_csv(perf_csv) if perf_csv.exists() else pd.DataFrame()
    rows = []
    bilgi(f"Olay: {event.title} ({event.name})")
    bilgi(f"Python {platform.python_version()}, {os.cpu_count()} çekirdek, {platform.system()} {platform.release()}")
    for name, script, network in steps:
        print(f"→ {name} ...", end=" ", flush=True)
        code, wall, cpu, peak = run_step(name, script, event.name, paths.logs_dir)
        durum = (
            renklendir("tamam", "basari")
            if code == 0
            else renklendir(f"HATA (çıkış {code})", "hata")
        )
        print(f"{durum}  {wall:7.1f} s  CPU {cpu:7.1f} s  tepe bellek {peak:6.0f} MB", flush=True)
        rows.append({
            "adim": name,
            "betik": f"scripts/{script}",
            "ag_erisimi": "evet" if network else "hayır",
            "sure_s": round(wall, 1),
            "cpu_s": round(cpu, 1),
            "cpu_orani": round(cpu / wall, 2) if wall > 0 else None,
            "tepe_bellek_mb": round(peak),
            "cikis_kodu": code,
            "tarih": datetime.now().strftime("%Y-%m-%d %H:%M"),
        })
        if code != 0:
            hata(f"ayrıntı: {paths.logs_dir / (name + '.txt')}")
            break

    new = pd.DataFrame(rows)
    if not prev.empty:
        prev = prev[~prev["adim"].isin(new["adim"])]
        new = pd.concat([prev, new], ignore_index=True)
    order = {n: i for i, n in enumerate(names)}
    new = new.sort_values("adim", key=lambda s: s.map(order)).reset_index(drop=True)
    new.to_csv(perf_csv, index=False)

    ok = all(r["cikis_kodu"] == 0 for r in rows)
    print(flush=True)
    if ok:
        basari(f"Kaydedildi: {perf_csv}")
    else:
        uyari(f"Kaydedildi (hatalı adım dahil): {perf_csv}")
    return 0 if ok else 1


def build_parser():
    names = [s[0] for s in STEPS]
    ap = argparse.ArgumentParser(
        prog="wildfire",
        description="Çok yangınlı uydu tabanlı toparlanma analizi.",
    )
    ap.add_argument("event", choices=sorted(EVENTS), help="çalıştırılacak yangın olayı")
    ap.add_argument("--from", dest="start", choices=names, help="bu adımdan başla")
    ap.add_argument("--only", nargs="+", choices=names, help="yalnızca bu adımlar")
    ap.add_argument("--skip", nargs="+", choices=names, default=[], help="bu adımları atla")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    sys.exit(run_pipeline(args.event, start=args.start, only=args.only, skip=args.skip))


if __name__ == "__main__":
    main()