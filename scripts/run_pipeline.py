# """Bütün pipeline'ı sırayla çalıştırır; her adımın süresini, CPU süresini ve en yüksek
# bellek kullanımını ölçer.

#     python scripts/run_pipeline.py                      # tüm adımlar
#     python scripts/run_pipeline.py --from het_method    # bir adımdan başlayarak
#     python scripts/run_pipeline.py --only model_recovery het_skill
#     python scripts/run_pipeline.py --skip build_dense_timeseries

# Her adımın konsol çıktısı outputs/logs/<adım>.txt dosyasına, ölçümler
# outputs/tables/performance.csv dosyasına yazılır (önceki ölçümler adım adına göre
# güncellenir). Bir adım hata verirse çalıştırma durur.
# """
# import argparse
# import os
# import platform
# import subprocess
# import sys
# import time
# from datetime import datetime
# from pathlib import Path

# import pandas as pd

# from wildfire.config import LOGS_DIR, ROOT, TABLES_DIR

# # (adım adı, betik, ağ erişimi gerekir mi)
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
# PERF_CSV = TABLES_DIR / "performance.csv"


# def run_step(name, script):
#     """Betiği alt süreçte çalıştırır; (çıkış kodu, duvar saati s, CPU s, tepe bellek MB)."""
#     env = dict(os.environ, MPLBACKEND="Agg", PYTHONUNBUFFERED="1")
#     log_path = LOGS_DIR / f"{name}.txt"
#     t0 = time.perf_counter()
#     with open(log_path, "w") as log:
#         proc = subprocess.Popen([sys.executable, str(ROOT / "scripts" / script)],
#                                 stdout=log, stderr=subprocess.STDOUT, cwd=ROOT, env=env)
#         _, status, usage = os.wait4(proc.pid, 0)   # alt sürecin kendi kaynak kullanımı
#     wall = time.perf_counter() - t0
#     proc.returncode = os.waitstatus_to_exitcode(status)
#     cpu = usage.ru_utime + usage.ru_stime
#     peak_mb = usage.ru_maxrss / 1024                 # Linux: ru_maxrss KB cinsinden
#     return proc.returncode, wall, cpu, peak_mb


# def main():
#     names = [s[0] for s in STEPS]
#     ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
#     ap.add_argument("--from", dest="start", choices=names, help="bu adımdan başla")
#     ap.add_argument("--only", nargs="+", choices=names, help="yalnızca bu adımlar")
#     ap.add_argument("--skip", nargs="+", choices=names, default=[], help="bu adımları atla")
#     args = ap.parse_args()

#     steps = STEPS[names.index(args.start):] if args.start else STEPS
#     if args.only:
#         steps = [s for s in steps if s[0] in args.only]
#     steps = [s for s in steps if s[0] not in args.skip]

#     prev = pd.read_csv(PERF_CSV) if PERF_CSV.exists() else pd.DataFrame()
#     rows = []
#     print(f"Python {platform.python_version()}, {os.cpu_count()} çekirdek, {platform.system()} {platform.release()}")
#     # This is where computing starts.
#     for name, script, network in steps:
#         print(f"→ {name} ...", end=" ", flush=True) # Prints the command
#         code, wall, cpu, peak = run_step(name, script)
#         print(f"{'tamam' if code == 0 else f'HATA (çıkış {code})'}  {wall:7.1f} s  "
#               f"CPU {cpu:7.1f} s  tepe bellek {peak:6.0f} MB")
#         rows.append({
#             "adim": name, "betik": f"scripts/{script}", "ag_erisimi": "evet" if network else "hayır",
#             "sure_s": round(wall, 1), "cpu_s": round(cpu, 1),
#             "cpu_orani": round(cpu / wall, 2) if wall > 0 else None,
#             "tepe_bellek_mb": round(peak), "cikis_kodu": code,
#             "tarih": datetime.now().strftime("%Y-%m-%d %H:%M"),
#         })
#         if code != 0:
#             print(f"  ayrıntı: {LOGS_DIR / (name + '.txt')}")
#             break

#     new = pd.DataFrame(rows)
#     if not prev.empty:
#         prev = prev[~prev["adim"].isin(new["adim"])]
#         new = pd.concat([prev, new], ignore_index=True)
#     order = {n: i for i, n in enumerate(names)}
#     new = new.sort_values("adim", key=lambda s: s.map(order)).reset_index(drop=True)
#     new.to_csv(PERF_CSV, index=False)
#     print(f"\nKaydedildi: {PERF_CSV}")
#     sys.exit(0 if all(r["cikis_kodu"] == 0 for r in rows) else 1)


# if __name__ == "__main__":
#     main()


"""Geriye dönük uyumlu başlatıcı; asıl CLI src/wildfire/cli.py içindedir."""
from wildfire.cli import main

if __name__ == "__main__":
    main()