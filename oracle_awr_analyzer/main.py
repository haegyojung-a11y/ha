#!/usr/bin/env python3
"""
Oracle AWR Performance Analyzer
Supports Oracle 12c ~ 19c

Usage examples:
  # Interactive mode (prompts for all values)
  python main.py

  # Command-line mode
  python main.py -H dbhost -P 1521 -s ORCL -u system \
                 --begin-snap 100 --end-snap 110

  # Using a config file
  python main.py --config mydb.yaml

  # List snapshots only
  python main.py -H dbhost -s ORCL -u system --list-snaps --days 3

  # Output format
  python main.py ... --format html        # HTML only
  python main.py ... --format text        # Text only (default: both)
"""

import sys
import os
import argparse

# Allow running as standalone script (sys.path fix for PyInstaller)
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from connector import OracleConnector
from collector import AWRCollector
from analyzer  import AWRAnalyzer
from reporter  import save_report


# ------------------------------------------------------------------ #
#  Snapshot selector (interactive)
# ------------------------------------------------------------------ #

def _print_snapshots(snaps, limit=30):
    print(f"\n{'Snap ID':>9}  {'Inst':>5}  {'Begin Time':>20}  {'End Time':>20}  {'Dur(min)':>8}")
    print("-" * 70)
    display = snaps[-limit:] if len(snaps) > limit else snaps
    for s in display:
        print(f"{s['snap_id']:>9}  "
              f"{s['instance_number']:>5}  "
              f"{s['begin_time']:>20}  "
              f"{s['end_time']:>20}  "
              f"{float(s.get('dur_min') or 0):>8.1f}")
    if len(snaps) > limit:
        print(f"  (showing last {limit} of {len(snaps)} snapshots)")


def _interactive_snap_selection(collector, days):
    print(f"\n[INFO] Fetching snapshots for the last {days} day(s)...")
    snaps = collector.list_snapshots(days=days)
    if not snaps:
        print("[ERROR] No snapshots found. Try increasing --days.")
        sys.exit(1)
    _print_snapshots(snaps)

    while True:
        try:
            begin = int(input("\nBegin Snap ID: ").strip())
            end   = int(input("End   Snap ID: ").strip())
            if begin >= end:
                print("[WARN] Begin snap must be less than End snap.")
                continue
            valid_ids = {int(s["snap_id"]) for s in snaps}
            # allow a wider range than displayed
            break
        except (ValueError, KeyboardInterrupt):
            print("\nAborted.")
            sys.exit(0)

    return begin, end


# ------------------------------------------------------------------ #
#  Config file loader
# ------------------------------------------------------------------ #

def _load_config(path: str) -> dict:
    try:
        import yaml
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        # fallback: simple key=value parser
        cfg = {}
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if ":" in line:
                    k, _, v = line.partition(":")
                    cfg[k.strip()] = v.strip()
        return cfg


# ------------------------------------------------------------------ #
#  Argument parser
# ------------------------------------------------------------------ #

def build_parser():
    p = argparse.ArgumentParser(
        prog="oracle_awr",
        description="Oracle AWR Performance Analyzer (12c ~ 19c)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    conn = p.add_argument_group("Connection")
    conn.add_argument("-H", "--host",         default=None, help="DB host (default: localhost)")
    conn.add_argument("-P", "--port",         default=None, help="DB port (default: 1521)")
    conn.add_argument("-s", "--service-name", default=None, dest="service_name",
                      help="Service name or SID")
    conn.add_argument("-u", "--username",     default=None, help="DB user (default: sys)")
    conn.add_argument("-p", "--password",     default=None, help="DB password (prompted if omitted)")
    conn.add_argument("--sysdba",             action="store_true", help="Connect as SYSDBA")
    conn.add_argument("--config",             default=None, metavar="FILE",
                      help="YAML config file (see config.example.yaml)")

    snap = p.add_argument_group("Snapshot")
    snap.add_argument("--begin-snap", type=int, default=None, dest="begin_snap",
                      help="Begin snapshot ID")
    snap.add_argument("--end-snap",   type=int, default=None, dest="end_snap",
                      help="End snapshot ID")
    snap.add_argument("--instance",   type=int, default=1,
                      help="Instance number for RAC (default: 1)")
    snap.add_argument("--dbid",       type=int, default=None,
                      help="Database DBID (auto-detected if omitted)")
    snap.add_argument("--days",       type=int, default=7,
                      help="Days of snapshots to list (default: 7)")
    snap.add_argument("--list-snaps", action="store_true", dest="list_snaps",
                      help="List available snapshots and exit")

    out = p.add_argument_group("Output")
    out.add_argument("--format", choices=["text", "html", "both"], default="both",
                     help="Report format (default: both)")
    out.add_argument("--output-dir", default=".", dest="output_dir",
                     help="Output directory (default: current dir)")
    return p


# ------------------------------------------------------------------ #
#  Main
# ------------------------------------------------------------------ #

def main():
    parser = build_parser()
    args = parser.parse_args()

    # Load config file if provided
    cfg = {}
    if args.config:
        if not os.path.exists(args.config):
            print(f"[ERROR] Config file not found: {args.config}")
            sys.exit(1)
        cfg = _load_config(args.config)

    # Merge: CLI args override config file
    host         = args.host         or cfg.get("host",         "localhost")
    port         = args.port         or cfg.get("port",         1521)
    service_name = args.service_name or cfg.get("service_name") or cfg.get("service")
    username     = args.username     or cfg.get("username",     "sys")
    password     = args.password     or cfg.get("password",     None)
    sysdba       = args.sysdba       or bool(cfg.get("sysdba",  False))
    instance_num = args.instance
    days         = args.days
    fmt          = args.format
    output_dir   = args.output_dir

    if not service_name:
        if sys.stdin.isatty():
            service_name = input("Service name (or SID): ").strip()
        else:
            print("[ERROR] --service-name is required.")
            sys.exit(1)

    print("\n" + "=" * 60)
    print("  Oracle AWR Performance Analyzer")
    print("=" * 60)

    # Connect
    conn = OracleConnector(host, port, service_name, username, password, sysdba)
    conn.connect()

    db_version = conn.get_db_version()
    print(f"[INFO] DB Version: {db_version}")

    collector = AWRCollector(conn)
    dbid = args.dbid or collector.get_dbid()

    # List snapshots only
    if args.list_snaps:
        snaps = collector.list_snapshots(days=days, dbid=dbid, instance_number=instance_num)
        if not snaps:
            print(f"[WARN] No snapshots found in the last {days} day(s).")
        else:
            _print_snapshots(snaps)
        conn.close()
        return

    # Determine snapshot range
    begin_snap = args.begin_snap
    end_snap   = args.end_snap

    if begin_snap is None or end_snap is None:
        if sys.stdin.isatty():
            begin_snap, end_snap = _interactive_snap_selection(collector, days)
        else:
            print("[ERROR] --begin-snap and --end-snap are required in non-interactive mode.")
            sys.exit(1)

    print(f"\n[INFO] Analyzing snaps {begin_snap} -> {end_snap} "
          f"(instance {instance_num}, dbid {dbid})")

    # Analyze
    analyzer = AWRAnalyzer(collector, begin_snap, end_snap, dbid, instance_num)
    data = analyzer.run()

    # Report
    print(f"\n[INFO] Generating report(s) -> {os.path.abspath(output_dir)}")
    paths = save_report(data, output_dir, fmt)

    print("\n[DONE] Report files:")
    for k, v in paths.items():
        print(f"  [{k.upper()}] {v}")

    conn.close()


if __name__ == "__main__":
    main()
