"""
Report Generator
Outputs HTML and plain-text AWR analysis reports.
"""
import os
from datetime import datetime


# ------------------------------------------------------------------ #
#  Text Reporter
# ------------------------------------------------------------------ #

class TextReporter:
    WIDTH = 100

    def __init__(self, data: dict):
        self.d = data
        self.lines = []

    def _h1(self, title):
        self.lines.append("=" * self.WIDTH)
        self.lines.append(f"  {title}")
        self.lines.append("=" * self.WIDTH)

    def _h2(self, title):
        self.lines.append("")
        self.lines.append("-" * self.WIDTH)
        self.lines.append(f"  {title}")
        self.lines.append("-" * self.WIDTH)

    def _row(self, label, value, unit=""):
        self.lines.append(f"  {label:<40} {value} {unit}")

    def generate(self) -> str:
        d = self.d
        info = d.get("instance_info", {})
        lp   = d.get("load_profile", {})
        eff  = d.get("efficiency", {})
        os_  = d.get("os_stats", {})

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self._h1(f"Oracle AWR Performance Analysis Report  [{now}]")

        # Instance Info
        self._h2("1. Instance Information")
        self._row("DB Name",          info.get("db_name", ""))
        self._row("Instance Name",    info.get("instance_name", ""))
        self._row("Host Name",        info.get("host_name", ""))
        self._row("Version",          info.get("version", ""))
        self._row("Startup Time",     str(info.get("startup_time", "")))
        self._row("Status",           info.get("status", ""))
        self._row("Platform",         info.get("platform_name", ""))

        snap = d.get("snap_range", [])
        if len(snap) >= 2:
            self._row("Snapshot Begin", snap[0].get("begin_time", ""))
            self._row("Snapshot End",   snap[-1].get("end_time", ""))
        self._row("Elapsed Time (sec)", str(lp.get("elapsed_secs", "")))

        # Load Profile
        self._h2("2. Load Profile (per Second / per Transaction)")
        rows = [
            ("DB Time (s)",          lp.get("db_time_per_sec", 0)),
            ("DB CPU (s)",           lp.get("db_cpu_per_sec", 0)),
            ("Redo Size (KB)",        lp.get("redo_size_per_sec_kb", 0)),
            ("Logical Reads",         lp.get("logical_reads_per_sec", 0)),
            ("Physical Reads",        lp.get("phys_reads_per_sec", 0)),
            ("Physical Writes",       lp.get("phys_writes_per_sec", 0)),
            ("User Calls",            lp.get("user_calls_per_sec", 0)),
            ("Parses",                lp.get("parses_per_sec", 0)),
            ("Hard Parses",           lp.get("hard_parses_per_sec", 0)),
            ("Executes",              lp.get("executes_per_sec", 0)),
            ("Transactions",          lp.get("transactions_per_sec", 0)),
            ("Commits",               lp.get("commits_per_sec", 0)),
            ("Rollbacks",             lp.get("rollbacks_per_sec", 0)),
            ("Sorts (Mem)",           lp.get("sorts_mem_per_sec", 0)),
            ("Sorts (Disk)",          lp.get("sorts_disk_per_sec", 0)),
            ("Read IO Requests",      lp.get("read_io_req_per_sec", 0)),
            ("Write IO Requests",     lp.get("write_io_req_per_sec", 0)),
        ]
        self.lines.append(f"  {'Metric':<35} {'Per Sec':>15}")
        self.lines.append("  " + "-" * 52)
        for label, val in rows:
            self.lines.append(f"  {label:<35} {val:>15.2f}")

        # Time Model
        self._h2("3. Time Model Statistics")
        self.lines.append(f"  {'Stat Name':<45} {'Secs':>12}")
        self.lines.append("  " + "-" * 58)
        for r in d.get("time_model", [])[:15]:
            self.lines.append(f"  {r['stat_name']:<45} {r['value_secs']:>12.2f}")

        # Instance Efficiency
        self._h2("4. Instance Efficiency Percentages")
        eff_rows = [
            ("Buffer Cache Hit Ratio (%)",   eff.get("buffer_cache_hit_pct")),
            ("Library Cache Hit Ratio (%)",  eff.get("library_cache_hit_pct")),
            ("Soft Parse Ratio (%)",         eff.get("soft_parse_pct")),
            ("In-Memory Sort Ratio (%)",     eff.get("in_memory_sort_pct")),
        ]
        for label, val in eff_rows:
            display = f"{val:.2f}" if val is not None else "N/A"
            self.lines.append(f"  {label:<40} {display:>10}")

        # Top Wait Events
        self._h2("5. Top Wait Events (non-idle)")
        hdr = f"  {'Event':<42} {'Waits':>10} {'Time(s)':>10} {'Avg(ms)':>10} {'Class':<20}"
        self.lines.append(hdr)
        self.lines.append("  " + "-" * 96)
        for r in d.get("wait_events", []):
            self.lines.append(
                f"  {r['event_name']:<42} "
                f"{int(r.get('total_waits', 0) or 0):>10,} "
                f"{float(r.get('time_waited_secs', 0) or 0):>10.2f} "
                f"{float(r.get('avg_wait_ms', 0) or 0):>10.3f} "
                f"{r.get('wait_class', ''):20}"
            )

        # Top SQL
        for section, key in [
            ("6. Top SQL by Elapsed Time",  "top_sql_elapsed"),
            ("7. Top SQL by CPU Time",      "top_sql_cpu"),
            ("8. Top SQL by Disk Reads",    "top_sql_disk"),
            ("9. Top SQL by Buffer Gets",   "top_sql_buffer"),
        ]:
            self._h2(section)
            hdr = (f"  {'SQL_ID':<15} {'Execs':>8} {'Elapsed(s)':>12} "
                   f"{'CPU(s)':>10} {'DiskReads':>10} {'BufGets':>10}")
            self.lines.append(hdr)
            self.lines.append("  " + "-" * 68)
            for r in d.get(key, []):
                self.lines.append(
                    f"  {r['sql_id']:<15} "
                    f"{int(r.get('executions_total', 0) or 0):>8,} "
                    f"{float(r.get('elapsed_secs', 0) or 0):>12.2f} "
                    f"{float(r.get('cpu_secs', 0) or 0):>10.2f} "
                    f"{int(r.get('disk_reads_total', 0) or 0):>10,} "
                    f"{int(r.get('buffer_gets_total', 0) or 0):>10,}"
                )
                sql_text = r.get("sql_text") or ""
                self.lines.append(f"    {sql_text[:96]}")

        # Memory
        self._h2("10. SGA Statistics (Top 20 by Size)")
        self.lines.append(f"  {'Pool':<20} {'Name':<40} {'Avg MB':>10}")
        self.lines.append("  " + "-" * 72)
        for r in d.get("sga", [])[:20]:
            self.lines.append(
                f"  {str(r.get('pool') or ''):20} "
                f"{r.get('name', ''):40} "
                f"{float(r.get('avg_mb', 0) or 0):>10.2f}"
            )

        self._h2("11. PGA Statistics (Top 10)")
        self.lines.append(f"  {'Name':<50} {'Avg MB':>10}")
        self.lines.append("  " + "-" * 62)
        for r in d.get("pga", [])[:10]:
            self.lines.append(
                f"  {r.get('name', ''):50} "
                f"{float(r.get('avg_mb', 0) or 0):>10.2f}"
            )

        # I/O
        self._h2("12. I/O Stats by Function")
        hdr = (f"  {'Function':<30} {'SmReads':>10} {'SmWrites':>10} "
               f"{'LgReads':>10} {'LgWrites':>10} "
               f"{'AvgRd(ms)':>10} {'AvgWr(ms)':>10}")
        self.lines.append(hdr)
        self.lines.append("  " + "-" * 92)
        for r in d.get("io_function", []):
            self.lines.append(
                f"  {r.get('function_name', ''):30} "
                f"{int(r.get('small_reads', 0) or 0):>10,} "
                f"{int(r.get('small_writes', 0) or 0):>10,} "
                f"{int(r.get('large_reads', 0) or 0):>10,} "
                f"{int(r.get('large_writes', 0) or 0):>10,} "
                f"{float(r.get('avg_small_read_ms', 0) or 0):>10.2f} "
                f"{float(r.get('avg_small_write_ms', 0) or 0):>10.2f}"
            )

        self._h2("13. Top 10 Files by I/O")
        hdr = f"  {'File':<55} {'Reads':>8} {'Writes':>8} {'AvgRd(ms)':>10} {'AvgWr(ms)':>10}"
        self.lines.append(hdr)
        self.lines.append("  " + "-" * 93)
        for r in d.get("io_file", []):
            fname = (r.get("filename") or "")[-55:]
            self.lines.append(
                f"  {fname:<55} "
                f"{int(r.get('phyrds', 0) or 0):>8,} "
                f"{int(r.get('phywrts', 0) or 0):>8,} "
                f"{float(r.get('avg_read_ms', 0) or 0):>10.2f} "
                f"{float(r.get('avg_write_ms', 0) or 0):>10.2f}"
            )

        # OS Stats
        self._h2("14. OS Statistics")
        self._row("# CPUs",             os_.get("num_cpus", ""))
        self._row("# CPU Cores",        os_.get("num_cores", ""))
        self._row("Physical Memory (GB)", os_.get("physical_memory_gb", ""))
        self._row("CPU Utilization (%)", os_.get("cpu_util_pct", ""))
        self._row("Busy Time (s)",      os_.get("busy_time_secs", ""))
        self._row("Idle Time (s)",      os_.get("idle_time_secs", ""))
        self._row("User Time (s)",      os_.get("user_time_secs", ""))
        self._row("Sys Time (s)",       os_.get("sys_time_secs", ""))
        self._row("IO Wait Time (s)",   os_.get("iowait_time_secs", ""))
        vm_in  = os_.get("vm_in_bytes", 0) or 0
        vm_out = os_.get("vm_out_bytes", 0) or 0
        self._row("VM Page In (MB)",  round(vm_in / 1024 / 1024, 2))
        self._row("VM Page Out (MB)", round(vm_out / 1024 / 1024, 2))

        # Library Cache
        self._h2("15. Library Cache")
        hdr = (f"  {'Namespace':<20} {'Gets':>10} {'GetHit%':>9} "
               f"{'Pins':>10} {'PinHit%':>9} {'Reloads':>8}")
        self.lines.append(hdr)
        self.lines.append("  " + "-" * 68)
        for r in d.get("library_cache", [])[:10]:
            self.lines.append(
                f"  {r.get('namespace', ''):20} "
                f"{int(r.get('gets', 0) or 0):>10,} "
                f"{float(r.get('get_hit_pct', 0) or 0):>9.2f} "
                f"{int(r.get('pins', 0) or 0):>10,} "
                f"{float(r.get('pin_hit_pct', 0) or 0):>9.2f} "
                f"{int(r.get('reloads', 0) or 0):>8,}"
            )

        # Segments
        self._h2("16. Top Segments by Logical Reads")
        hdr = (f"  {'Owner':<15} {'Object':<35} {'Type':<15} "
               f"{'LogReads':>10} {'PhyReads':>10}")
        self.lines.append(hdr)
        self.lines.append("  " + "-" * 87)
        for r in d.get("top_segments", [])[:10]:
            self.lines.append(
                f"  {r.get('owner', ''):15} "
                f"{r.get('object_name', ''):35} "
                f"{r.get('object_type', ''):15} "
                f"{int(r.get('logical_reads', 0) or 0):>10,} "
                f"{int(r.get('physical_reads', 0) or 0):>10,}"
            )

        # Tablespace
        self._h2("17. Tablespace Usage")
        hdr = f"  {'Tablespace':<30} {'Total MB':>12} {'Used MB':>12} {'Free MB':>12} {'Used%':>8}"
        self.lines.append(hdr)
        self.lines.append("  " + "-" * 76)
        for r in d.get("tablespace", []):
            bar = "!!!" if (r.get("used_pct") or 0) > 90 else ""
            self.lines.append(
                f"  {r.get('tablespace_name', ''):30} "
                f"{float(r.get('total_mb', 0) or 0):>12.1f} "
                f"{float(r.get('used_mb', 0) or 0):>12.1f} "
                f"{float(r.get('free_mb', 0) or 0):>12.1f} "
                f"{float(r.get('used_pct', 0) or 0):>7.1f}% {bar}"
            )

        # Latches
        self._h2("18. Top Latch Misses")
        hdr = f"  {'Latch':<45} {'Gets':>12} {'Misses':>10} {'Miss%':>8}"
        self.lines.append(hdr)
        self.lines.append("  " + "-" * 77)
        for r in d.get("latches", [])[:10]:
            self.lines.append(
                f"  {r.get('latch_name', ''):45} "
                f"{int(r.get('gets', 0) or 0):>12,} "
                f"{int(r.get('misses', 0) or 0):>10,} "
                f"{float(r.get('miss_pct', 0) or 0):>8.4f}"
            )

        # Enqueues
        self._h2("19. Enqueue (Lock) Statistics")
        hdr = f"  {'Type':<10} {'Requests':>12} {'Waits':>10} {'Wait(s)':>10}"
        self.lines.append(hdr)
        self.lines.append("  " + "-" * 44)
        for r in d.get("enqueues", []):
            self.lines.append(
                f"  {r.get('eq_type', ''):10} "
                f"{int(r.get('total_requests', 0) or 0):>12,} "
                f"{int(r.get('total_waits', 0) or 0):>10,} "
                f"{float(r.get('wait_time_secs', 0) or 0):>10.2f}"
            )

        # Recommendations
        self._h2("20. Recommendations & Findings")
        SEV_ICON = {"HIGH": "[!!!]", "MEDIUM": "[!] ", "LOW": "[ ] ", "INFO": "[i] "}
        for i, rec in enumerate(d.get("recommendations", []), 1):
            icon = SEV_ICON.get(rec.get("severity", "INFO"), "[i] ")
            self.lines.append(
                f"  {i:2}. {icon} [{rec.get('category',''):<12}] "
                f"{rec.get('title','')}"
            )
            detail = rec.get("detail", "")
            if detail:
                for chunk in [detail[j:j+90] for j in range(0, len(detail), 90)]:
                    self.lines.append(f"      {chunk}")
            self.lines.append("")

        self.lines.append("=" * self.WIDTH)
        return "\n".join(self.lines)


# ------------------------------------------------------------------ #
#  HTML Reporter
# ------------------------------------------------------------------ #

_HTML_CSS = """
<style>
  body { font-family: 'Segoe UI', Arial, sans-serif; background:#f4f6f9;
         color:#222; margin:0; padding:20px; }
  h1   { background:#1a3c5e; color:#fff; padding:16px 24px;
         border-radius:6px; margin-bottom:24px; font-size:1.4em; }
  h2   { color:#1a3c5e; border-bottom:2px solid #1a3c5e;
         padding-bottom:6px; margin-top:32px; font-size:1.1em; }
  table{ border-collapse:collapse; width:100%; margin-bottom:16px;
         background:#fff; box-shadow:0 1px 3px rgba(0,0,0,.12);
         border-radius:4px; overflow:hidden; }
  th   { background:#1a3c5e; color:#fff; padding:8px 12px;
         text-align:left; font-size:.85em; }
  td   { padding:6px 12px; font-size:.83em; border-bottom:1px solid #e8ecf0; }
  tr:hover td { background:#f0f4fa; }
  .badge-HIGH   { background:#c0392b; color:#fff; padding:2px 7px;
                  border-radius:3px; font-weight:bold; font-size:.8em; }
  .badge-MEDIUM { background:#e67e22; color:#fff; padding:2px 7px;
                  border-radius:3px; font-weight:bold; font-size:.8em; }
  .badge-LOW    { background:#27ae60; color:#fff; padding:2px 7px;
                  border-radius:3px; font-weight:bold; font-size:.8em; }
  .badge-INFO   { background:#2980b9; color:#fff; padding:2px 7px;
                  border-radius:3px; font-weight:bold; font-size:.8em; }
  .warn { color:#c0392b; font-weight:bold; }
  .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:20px; }
  .card { background:#fff; border-radius:6px; padding:16px;
          box-shadow:0 1px 3px rgba(0,0,0,.12); }
  .card-label { color:#666; font-size:.8em; }
  .card-value { font-size:1.5em; font-weight:bold; color:#1a3c5e; }
  .sql-text { font-family:monospace; font-size:.78em; color:#555;
              word-break:break-all; max-width:500px; }
  pre  { background:#f8f8f8; border:1px solid #ddd; padding:8px;
         border-radius:4px; font-size:.8em; overflow-x:auto; }
</style>
"""


def _esc(v):
    if v is None:
        return ""
    return str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _fmt(v, decimals=2):
    if v is None:
        return "N/A"
    try:
        return f"{float(v):,.{decimals}f}"
    except Exception:
        return str(v)


def _pct_class(pct):
    try:
        p = float(pct)
        if p > 90:
            return " class='warn'"
        return ""
    except Exception:
        return ""


class HtmlReporter:
    def __init__(self, data: dict):
        self.d = data

    def generate(self) -> str:
        d = self.d
        info = d.get("instance_info", {})
        lp   = d.get("load_profile", {})
        eff  = d.get("efficiency", {})
        os_  = d.get("os_stats", {})
        now  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        snap = d.get("snap_range", [])
        snap_begin = snap[0].get("begin_time", "") if snap else ""
        snap_end   = snap[-1].get("end_time", "") if len(snap) >= 2 else ""

        parts = []
        parts.append(f"""<!DOCTYPE html><html lang="ko"><head>
<meta charset="UTF-8">
<title>Oracle AWR Analysis - {_esc(info.get('db_name',''))}</title>
{_HTML_CSS}
</head><body>
<h1>Oracle AWR Performance Analysis Report
  <span style="font-size:.7em;font-weight:normal">
    {_esc(info.get('db_name',''))} / {_esc(info.get('instance_name',''))} &nbsp;|&nbsp;
    {_esc(snap_begin)} ~ {_esc(snap_end)} &nbsp;|&nbsp; Generated: {now}
  </span>
</h1>""")

        # --- Summary Cards ---
        parts.append("<h2>Summary</h2><div class='grid2'>")
        cards = [
            ("DB Time / sec",    f"{_fmt(lp.get('db_time_per_sec'))} s"),
            ("DB CPU / sec",     f"{_fmt(lp.get('db_cpu_per_sec'))} s"),
            ("Transactions/sec", _fmt(lp.get("transactions_per_sec"))),
            ("Phys Reads/sec",   _fmt(lp.get("phys_reads_per_sec"))),
            ("Hard Parses/sec",  _fmt(lp.get("hard_parses_per_sec"))),
            ("CPU Utilization",  f"{_fmt(os_.get('cpu_util_pct'))} %"),
            ("Buffer Cache Hit", f"{_fmt(eff.get('buffer_cache_hit_pct'))} %"),
            ("Soft Parse %",     f"{_fmt(eff.get('soft_parse_pct'))} %"),
        ]
        for label, val in cards:
            parts.append(f"""<div class='card'>
  <div class='card-label'>{label}</div>
  <div class='card-value'>{val}</div>
</div>""")
        parts.append("</div>")

        # --- Recommendations ---
        parts.append("<h2>Recommendations &amp; Findings</h2>")
        parts.append("<table><tr><th>#</th><th>Severity</th><th>Category</th>"
                     "<th>Title</th><th>Detail</th></tr>")
        for i, rec in enumerate(d.get("recommendations", []), 1):
            sev = rec.get("severity", "INFO")
            parts.append(
                f"<tr><td>{i}</td>"
                f"<td><span class='badge-{sev}'>{sev}</span></td>"
                f"<td>{_esc(rec.get('category',''))}</td>"
                f"<td>{_esc(rec.get('title',''))}</td>"
                f"<td>{_esc(rec.get('detail',''))}</td></tr>"
            )
        parts.append("</table>")

        # --- Instance Info ---
        parts.append("<h2>1. Instance Information</h2><table>")
        for k, v in [
            ("DB Name",          info.get("db_name","")),
            ("Instance Name",    info.get("instance_name","")),
            ("Host",             info.get("host_name","")),
            ("Version",          info.get("version","")),
            ("Startup Time",     info.get("startup_time","")),
            ("Status",           info.get("status","")),
            ("Platform",         info.get("platform_name","")),
            ("Elapsed Secs",     lp.get("elapsed_secs","")),
        ]:
            parts.append(f"<tr><th style='width:200px'>{k}</th><td>{_esc(v)}</td></tr>")
        parts.append("</table>")

        # --- Load Profile ---
        parts.append("<h2>2. Load Profile (per Second)</h2><table>"
                     "<tr><th>Metric</th><th>Per Second</th></tr>")
        for label, key in [
            ("DB Time (s)",      "db_time_per_sec"),
            ("DB CPU (s)",       "db_cpu_per_sec"),
            ("Redo Size (KB)",   "redo_size_per_sec_kb"),
            ("Logical Reads",    "logical_reads_per_sec"),
            ("Physical Reads",   "phys_reads_per_sec"),
            ("Physical Writes",  "phys_writes_per_sec"),
            ("User Calls",       "user_calls_per_sec"),
            ("Parses",           "parses_per_sec"),
            ("Hard Parses",      "hard_parses_per_sec"),
            ("Executes",         "executes_per_sec"),
            ("Transactions",     "transactions_per_sec"),
            ("Sorts (Disk)",     "sorts_disk_per_sec"),
        ]:
            parts.append(f"<tr><td>{label}</td><td>{_fmt(lp.get(key))}</td></tr>")
        parts.append("</table>")

        # --- Time Model ---
        parts.append("<h2>3. Time Model Statistics</h2><table>"
                     "<tr><th>Stat Name</th><th>Seconds</th></tr>")
        for r in d.get("time_model", [])[:15]:
            parts.append(f"<tr><td>{_esc(r['stat_name'])}</td>"
                         f"<td>{_fmt(r['value_secs'])}</td></tr>")
        parts.append("</table>")

        # --- Efficiency ---
        parts.append("<h2>4. Instance Efficiency</h2><table>"
                     "<tr><th>Metric</th><th>Value (%)</th></tr>")
        for label, key in [
            ("Buffer Cache Hit Ratio",  "buffer_cache_hit_pct"),
            ("Library Cache Hit Ratio", "library_cache_hit_pct"),
            ("Soft Parse Ratio",        "soft_parse_pct"),
            ("In-Memory Sort Ratio",    "in_memory_sort_pct"),
        ]:
            val = eff.get(key)
            display = f"{val:.2f}" if val is not None else "N/A"
            warn_cls = ""
            if val is not None and val < 95 and "Sort" not in label:
                warn_cls = " class='warn'"
            parts.append(f"<tr><td>{label}</td><td{warn_cls}>{display}</td></tr>")
        parts.append("</table>")

        # --- Wait Events ---
        parts.append("<h2>5. Top Wait Events (non-idle)</h2><table>"
                     "<tr><th>Event</th><th>Waits</th><th>Time(s)</th>"
                     "<th>Avg(ms)</th><th>Class</th></tr>")
        for r in d.get("wait_events", []):
            parts.append(
                f"<tr><td>{_esc(r['event_name'])}</td>"
                f"<td>{_fmt(r.get('total_waits'), 0)}</td>"
                f"<td>{_fmt(r.get('time_waited_secs'))}</td>"
                f"<td>{_fmt(r.get('avg_wait_ms'), 3)}</td>"
                f"<td>{_esc(r.get('wait_class',''))}</td></tr>"
            )
        parts.append("</table>")

        # --- Top SQL sections ---
        for title, key in [
            ("6. Top SQL by Elapsed Time",  "top_sql_elapsed"),
            ("7. Top SQL by CPU Time",      "top_sql_cpu"),
            ("8. Top SQL by Disk Reads",    "top_sql_disk"),
            ("9. Top SQL by Buffer Gets",   "top_sql_buffer"),
        ]:
            parts.append(f"<h2>{title}</h2><table>"
                         "<tr><th>SQL ID</th><th>Execs</th><th>Elapsed(s)</th>"
                         "<th>CPU(s)</th><th>Disk Reads</th><th>Buffer Gets</th>"
                         "<th>SQL Text</th></tr>")
            for r in d.get(key, []):
                txt = (r.get("sql_text") or "")[:120]
                parts.append(
                    f"<tr><td><code>{_esc(r['sql_id'])}</code></td>"
                    f"<td>{_fmt(r.get('executions_total'), 0)}</td>"
                    f"<td>{_fmt(r.get('elapsed_secs'))}</td>"
                    f"<td>{_fmt(r.get('cpu_secs'))}</td>"
                    f"<td>{_fmt(r.get('disk_reads_total'), 0)}</td>"
                    f"<td>{_fmt(r.get('buffer_gets_total'), 0)}</td>"
                    f"<td class='sql-text'>{_esc(txt)}</td></tr>"
                )
            parts.append("</table>")

        # --- SGA ---
        parts.append("<h2>10. SGA Statistics (Top 20)</h2><table>"
                     "<tr><th>Pool</th><th>Name</th><th>Avg MB</th></tr>")
        for r in d.get("sga", [])[:20]:
            parts.append(
                f"<tr><td>{_esc(r.get('pool') or '')}</td>"
                f"<td>{_esc(r.get('name',''))}</td>"
                f"<td>{_fmt(r.get('avg_mb'))}</td></tr>"
            )
        parts.append("</table>")

        # --- PGA ---
        parts.append("<h2>11. PGA Statistics (Top 10)</h2><table>"
                     "<tr><th>Name</th><th>Avg MB</th></tr>")
        for r in d.get("pga", [])[:10]:
            parts.append(
                f"<tr><td>{_esc(r.get('name',''))}</td>"
                f"<td>{_fmt(r.get('avg_mb'))}</td></tr>"
            )
        parts.append("</table>")

        # --- I/O by Function ---
        parts.append("<h2>12. I/O Stats by Function</h2><table>"
                     "<tr><th>Function</th><th>SmReads</th><th>SmWrites</th>"
                     "<th>LgReads</th><th>LgWrites</th>"
                     "<th>AvgSmRd(ms)</th><th>AvgSmWr(ms)</th></tr>")
        for r in d.get("io_function", []):
            parts.append(
                f"<tr><td>{_esc(r.get('function_name',''))}</td>"
                f"<td>{_fmt(r.get('small_reads'), 0)}</td>"
                f"<td>{_fmt(r.get('small_writes'), 0)}</td>"
                f"<td>{_fmt(r.get('large_reads'), 0)}</td>"
                f"<td>{_fmt(r.get('large_writes'), 0)}</td>"
                f"<td>{_fmt(r.get('avg_small_read_ms'))}</td>"
                f"<td>{_fmt(r.get('avg_small_write_ms'))}</td></tr>"
            )
        parts.append("</table>")

        # --- I/O by File ---
        parts.append("<h2>13. Top Files by I/O</h2><table>"
                     "<tr><th>File</th><th>Reads</th><th>Writes</th>"
                     "<th>AvgRd(ms)</th><th>AvgWr(ms)</th></tr>")
        for r in d.get("io_file", []):
            parts.append(
                f"<tr><td style='font-size:.75em'>{_esc(r.get('filename',''))}</td>"
                f"<td>{_fmt(r.get('phyrds'), 0)}</td>"
                f"<td>{_fmt(r.get('phywrts'), 0)}</td>"
                f"<td>{_fmt(r.get('avg_read_ms'))}</td>"
                f"<td>{_fmt(r.get('avg_write_ms'))}</td></tr>"
            )
        parts.append("</table>")

        # --- OS Stats ---
        parts.append("<h2>14. OS Statistics</h2><table>")
        vm_in  = (os_.get("vm_in_bytes") or 0) / 1024 / 1024
        vm_out = (os_.get("vm_out_bytes") or 0) / 1024 / 1024
        for label, val in [
            ("# CPUs",               os_.get("num_cpus","")),
            ("# Cores",              os_.get("num_cores","")),
            ("Physical Memory (GB)", os_.get("physical_memory_gb","")),
            ("CPU Utilization (%)",  os_.get("cpu_util_pct","")),
            ("Busy Time (s)",        os_.get("busy_time_secs","")),
            ("IO Wait (s)",          os_.get("iowait_time_secs","")),
            ("VM Page In (MB)",      round(vm_in, 2)),
            ("VM Page Out (MB)",     round(vm_out, 2)),
        ]:
            parts.append(f"<tr><th style='width:220px'>{label}</th>"
                         f"<td>{_esc(val)}</td></tr>")
        parts.append("</table>")

        # --- Library Cache ---
        parts.append("<h2>15. Library Cache</h2><table>"
                     "<tr><th>Namespace</th><th>Gets</th><th>GetHit%</th>"
                     "<th>Pins</th><th>PinHit%</th><th>Reloads</th></tr>")
        for r in d.get("library_cache", [])[:10]:
            parts.append(
                f"<tr><td>{_esc(r.get('namespace',''))}</td>"
                f"<td>{_fmt(r.get('gets'), 0)}</td>"
                f"<td>{_fmt(r.get('get_hit_pct'))}</td>"
                f"<td>{_fmt(r.get('pins'), 0)}</td>"
                f"<td>{_fmt(r.get('pin_hit_pct'))}</td>"
                f"<td>{_fmt(r.get('reloads'), 0)}</td></tr>"
            )
        parts.append("</table>")

        # --- Segments ---
        parts.append("<h2>16. Top Segments by Logical Reads</h2><table>"
                     "<tr><th>Owner</th><th>Object</th><th>Type</th>"
                     "<th>Logical Reads</th><th>Physical Reads</th></tr>")
        for r in d.get("top_segments", [])[:10]:
            parts.append(
                f"<tr><td>{_esc(r.get('owner',''))}</td>"
                f"<td>{_esc(r.get('object_name',''))}</td>"
                f"<td>{_esc(r.get('object_type',''))}</td>"
                f"<td>{_fmt(r.get('logical_reads'), 0)}</td>"
                f"<td>{_fmt(r.get('physical_reads'), 0)}</td></tr>"
            )
        parts.append("</table>")

        # --- Tablespace ---
        parts.append("<h2>17. Tablespace Usage</h2><table>"
                     "<tr><th>Tablespace</th><th>Total MB</th><th>Used MB</th>"
                     "<th>Free MB</th><th>Used %</th></tr>")
        for r in d.get("tablespace", []):
            pct = r.get("used_pct") or 0
            warn = " class='warn'" if pct > 85 else ""
            parts.append(
                f"<tr><td{warn}>{_esc(r.get('tablespace_name',''))}</td>"
                f"<td>{_fmt(r.get('total_mb'))}</td>"
                f"<td>{_fmt(r.get('used_mb'))}</td>"
                f"<td>{_fmt(r.get('free_mb'))}</td>"
                f"<td{warn}>{_fmt(r.get('used_pct'))}%</td></tr>"
            )
        parts.append("</table>")

        # --- Latches ---
        parts.append("<h2>18. Top Latch Misses</h2><table>"
                     "<tr><th>Latch Name</th><th>Gets</th>"
                     "<th>Misses</th><th>Miss %</th></tr>")
        for r in d.get("latches", [])[:10]:
            parts.append(
                f"<tr><td>{_esc(r.get('latch_name',''))}</td>"
                f"<td>{_fmt(r.get('gets'), 0)}</td>"
                f"<td>{_fmt(r.get('misses'), 0)}</td>"
                f"<td>{_fmt(r.get('miss_pct'), 4)}</td></tr>"
            )
        parts.append("</table>")

        # --- Enqueues ---
        parts.append("<h2>19. Enqueue (Lock) Statistics</h2><table>"
                     "<tr><th>Type</th><th>Requests</th>"
                     "<th>Waits</th><th>Wait Time (s)</th></tr>")
        for r in d.get("enqueues", []):
            parts.append(
                f"<tr><td>{_esc(r.get('eq_type',''))}</td>"
                f"<td>{_fmt(r.get('total_requests'), 0)}</td>"
                f"<td>{_fmt(r.get('total_waits'), 0)}</td>"
                f"<td>{_fmt(r.get('wait_time_secs'))}</td></tr>"
            )
        parts.append("</table>")

        parts.append("</body></html>")
        return "\n".join(parts)


# ------------------------------------------------------------------ #
#  Dispatcher
# ------------------------------------------------------------------ #

def save_report(data: dict, output_dir: str, fmt: str = "both") -> dict:
    """Save report(s) and return file paths."""
    os.makedirs(output_dir, exist_ok=True)
    db = data.get("instance_info", {}).get("db_name", "oracle")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = os.path.join(output_dir, f"awr_{db}_{ts}")

    paths = {}

    if fmt in ("text", "both"):
        txt_path = base + ".txt"
        content  = TextReporter(data).generate()
        with open(txt_path, "w", encoding="utf-8") as f:
            f.write(content)
        paths["text"] = txt_path
        print(content)  # also print to stdout

    if fmt in ("html", "both"):
        html_path = base + ".html"
        content   = HtmlReporter(data).generate()
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(content)
        paths["html"] = html_path

    return paths
