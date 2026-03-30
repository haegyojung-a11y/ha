"""
AWR Data Collector
Queries DBA_HIST_* views for Oracle 12c ~ 19c
"""
from datetime import datetime


class AWRCollector:
    def __init__(self, connector):
        self.db = connector

    # ------------------------------------------------------------------ #
    #  Snapshot management
    # ------------------------------------------------------------------ #

    def list_snapshots(self, days=7, dbid=None, instance_number=None):
        """List available AWR snapshots."""
        where = "WHERE end_interval_time >= SYSDATE - :days"
        params = {"days": days}
        if dbid:
            where += " AND dbid = :dbid"
            params["dbid"] = dbid
        if instance_number:
            where += " AND instance_number = :inst"
            params["inst"] = instance_number

        sql = f"""
            SELECT snap_id,
                   instance_number,
                   TO_CHAR(begin_interval_time, 'YYYY-MM-DD HH24:MI:SS') begin_time,
                   TO_CHAR(end_interval_time,   'YYYY-MM-DD HH24:MI:SS') end_time,
                   ROUND((end_interval_time - begin_interval_time) * 24 * 60, 1) dur_min
            FROM dba_hist_snapshot
            {where}
            ORDER BY snap_id
        """
        return self.db.fetch_all(sql, params)

    def get_snap_range(self, begin_snap_id, end_snap_id, dbid=None):
        """Validate and return snapshot range metadata."""
        params = {"b": begin_snap_id, "e": end_snap_id}
        where = "WHERE snap_id IN (:b, :e)"
        if dbid:
            where += " AND dbid = :dbid"
            params["dbid"] = dbid
        sql = f"""
            SELECT snap_id,
                   TO_CHAR(begin_interval_time, 'YYYY-MM-DD HH24:MI:SS') begin_time,
                   TO_CHAR(end_interval_time,   'YYYY-MM-DD HH24:MI:SS') end_time
            FROM dba_hist_snapshot
            {where}
            ORDER BY snap_id
        """
        return self.db.fetch_all(sql, params)

    def get_dbid(self):
        row = self.db.fetch_one("SELECT dbid FROM v$database")
        return row[0] if row else None

    def get_elapsed_seconds(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT (CAST(e.end_interval_time AS DATE) - CAST(b.end_interval_time AS DATE))
                   * 86400 elapsed_seconds
            FROM dba_hist_snapshot b, dba_hist_snapshot e
            WHERE b.snap_id          = :b
              AND e.snap_id          = :e
              AND b.dbid             = :dbid
              AND e.dbid             = :dbid
              AND b.instance_number  = :inst
              AND e.instance_number  = :inst
        """
        row = self.db.fetch_one(sql, {"b": begin_snap_id, "e": end_snap_id,
                                      "dbid": dbid, "inst": instance_number})
        return float(row[0]) if row and row[0] else 3600.0

    # ------------------------------------------------------------------ #
    #  Load Profile
    # ------------------------------------------------------------------ #

    def get_load_profile(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        """Collect key sysstat metrics for load profile."""
        stats = [
            "DB time",
            "DB CPU",
            "redo size",
            "logical reads",
            "block changes",
            "physical reads",
            "physical writes",
            "read IO requests",
            "write IO requests",
            "user calls",
            "parses",
            "hard parses",
            "sorts (memory)",
            "sorts (disk)",
            "logons cumulative",
            "execute count",
            "user commits",
            "user rollbacks",
            "session logical reads",
            "physical read total bytes",
            "physical write total bytes",
        ]
        stat_list = ", ".join(f"'{s}'" for s in stats)

        sql = f"""
            SELECT stat_name,
                   SUM(value) total_value
            FROM (
                SELECT s.stat_name,
                       e.value - NVL(b.value, 0) value
                FROM dba_hist_sysstat e
                JOIN dba_hist_sysstat b
                  ON b.snap_id         = :b
                 AND b.dbid            = e.dbid
                 AND b.instance_number = e.instance_number
                 AND b.stat_id         = e.stat_id
                JOIN dba_hist_stat_name s
                  ON s.stat_id = e.stat_id AND s.dbid = e.dbid
                WHERE e.snap_id         = :e
                  AND e.dbid            = :dbid
                  AND e.instance_number = :inst
                  AND s.stat_name       IN ({stat_list})
            )
            GROUP BY stat_name
        """
        rows = self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})
        return {r["stat_name"]: float(r["total_value"] or 0) for r in rows}

    # ------------------------------------------------------------------ #
    #  Time Model
    # ------------------------------------------------------------------ #

    def get_time_model(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT stat_name,
                   ROUND(SUM(e.value - NVL(b.value, 0)) / 1e6, 2) value_secs
            FROM dba_hist_sys_time_model e
            JOIN dba_hist_sys_time_model b
              ON b.snap_id         = :b
             AND b.dbid            = e.dbid
             AND b.instance_number = e.instance_number
             AND b.stat_id         = e.stat_id
            WHERE e.snap_id         = :e
              AND e.dbid            = :dbid
              AND e.instance_number = :inst
            GROUP BY stat_name
            ORDER BY value_secs DESC
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})

    # ------------------------------------------------------------------ #
    #  Wait Events
    # ------------------------------------------------------------------ #

    def get_top_wait_events(self, begin_snap_id, end_snap_id, dbid,
                            instance_number=1, top_n=10):
        sql = """
            SELECT event_name,
                   wait_class,
                   total_waits,
                   total_timeouts,
                   ROUND(time_waited_secs, 2)       time_waited_secs,
                   ROUND(avg_wait_ms, 2)             avg_wait_ms
            FROM (
                SELECT e.event_name,
                       e.wait_class,
                       SUM(e.total_waits     - NVL(b.total_waits, 0))    total_waits,
                       SUM(e.total_timeouts  - NVL(b.total_timeouts, 0)) total_timeouts,
                       SUM(e.time_waited_micro - NVL(b.time_waited_micro, 0)) / 1e6
                                                                          time_waited_secs,
                       CASE WHEN SUM(e.total_waits - NVL(b.total_waits, 0)) > 0
                            THEN SUM(e.time_waited_micro - NVL(b.time_waited_micro, 0))
                                 / SUM(e.total_waits - NVL(b.total_waits, 0)) / 1000
                            ELSE 0
                       END avg_wait_ms
                FROM dba_hist_system_event e
                JOIN dba_hist_system_event b
                  ON b.snap_id         = :b
                 AND b.dbid            = e.dbid
                 AND b.instance_number = e.instance_number
                 AND b.event_id        = e.event_id
                WHERE e.snap_id         = :e
                  AND e.dbid            = :dbid
                  AND e.instance_number = :inst
                  AND e.wait_class     != 'Idle'
                GROUP BY e.event_name, e.wait_class
                HAVING SUM(e.time_waited_micro - NVL(b.time_waited_micro, 0)) > 0
                ORDER BY time_waited_secs DESC
            )
            WHERE ROWNUM <= :top_n
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number,
                                       "top_n": top_n})

    # ------------------------------------------------------------------ #
    #  Top SQL
    # ------------------------------------------------------------------ #

    def get_top_sql(self, begin_snap_id, end_snap_id, dbid,
                    instance_number=1, top_n=10, order_by="elapsed_time_total"):
        """
        order_by: elapsed_time_total | cpu_time_total | disk_reads_total |
                  buffer_gets_total | executions_total | parse_calls_total
        """
        valid_cols = {
            "elapsed_time_total", "cpu_time_total", "disk_reads_total",
            "buffer_gets_total", "executions_total", "parse_calls_total",
        }
        if order_by not in valid_cols:
            order_by = "elapsed_time_total"

        sql = f"""
            SELECT sql_id,
                   SUBSTR(sql_text, 1, 120)   sql_text,
                   executions_total,
                   ROUND(elapsed_time_total / 1e6, 2)  elapsed_secs,
                   ROUND(cpu_time_total / 1e6, 2)      cpu_secs,
                   disk_reads_total,
                   buffer_gets_total,
                   ROUND(CASE WHEN executions_total > 0
                              THEN elapsed_time_total / executions_total / 1e6
                              ELSE 0 END, 4) elapsed_per_exec,
                   ROUND(CASE WHEN executions_total > 0
                              THEN buffer_gets_total / executions_total
                              ELSE 0 END, 0) gets_per_exec,
                   parse_calls_total,
                   rows_processed_total
            FROM (
                SELECT s.sql_id,
                       t.sql_text,
                       SUM(s.executions_delta)     executions_total,
                       SUM(s.elapsed_time_delta)   elapsed_time_total,
                       SUM(s.cpu_time_delta)        cpu_time_total,
                       SUM(s.disk_reads_delta)      disk_reads_total,
                       SUM(s.buffer_gets_delta)     buffer_gets_total,
                       SUM(s.parse_calls_delta)     parse_calls_total,
                       SUM(s.rows_processed_delta)  rows_processed_total
                FROM dba_hist_sqlstat s
                LEFT JOIN dba_hist_sqltext t
                  ON t.sql_id = s.sql_id AND t.dbid = s.dbid
                WHERE s.snap_id         BETWEEN :b AND :e
                  AND s.dbid            = :dbid
                  AND s.instance_number = :inst
                GROUP BY s.sql_id, t.sql_text
                ORDER BY {order_by} DESC NULLS LAST
            )
            WHERE ROWNUM <= :top_n
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number,
                                       "top_n": top_n})

    # ------------------------------------------------------------------ #
    #  Instance Efficiency
    # ------------------------------------------------------------------ #

    def get_cache_hit_ratios(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT stat_name, SUM(value) value
            FROM (
                SELECT s.stat_name,
                       e.value - NVL(b.value, 0) value
                FROM dba_hist_sysstat e
                JOIN dba_hist_sysstat b
                  ON b.snap_id = :b AND b.dbid = e.dbid
                 AND b.instance_number = e.instance_number AND b.stat_id = e.stat_id
                JOIN dba_hist_stat_name s ON s.stat_id = e.stat_id AND s.dbid = e.dbid
                WHERE e.snap_id = :e AND e.dbid = :dbid AND e.instance_number = :inst
                  AND s.stat_name IN (
                    'session logical reads','physical reads','physical reads direct',
                    'db block gets from cache','consistent gets from cache',
                    'physical reads cache','db block gets','consistent gets',
                    'parse count (hard)','parse count (total)',
                    'user calls','recursive calls',
                    'sorts (disk)','sorts (memory)','sorts (rows)'
                  )
            )
            GROUP BY stat_name
        """
        rows = self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})
        return {r["stat_name"]: float(r["value"] or 0) for r in rows}

    # ------------------------------------------------------------------ #
    #  Memory (SGA / PGA)
    # ------------------------------------------------------------------ #

    def get_sga_stats(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT pool, name,
                   ROUND(AVG(bytes) / 1024 / 1024, 2) avg_mb
            FROM dba_hist_sgastat
            WHERE snap_id         BETWEEN :b AND :e
              AND dbid            = :dbid
              AND instance_number = :inst
            GROUP BY pool, name
            ORDER BY avg_mb DESC
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})

    def get_pga_stats(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT name,
                   ROUND(AVG(value) / 1024 / 1024, 2) avg_mb
            FROM dba_hist_pgastat
            WHERE snap_id         BETWEEN :b AND :e
              AND dbid            = :dbid
              AND instance_number = :inst
            GROUP BY name
            ORDER BY avg_mb DESC
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})

    # ------------------------------------------------------------------ #
    #  I/O Statistics
    # ------------------------------------------------------------------ #

    def get_io_stats(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT function_name,
                   SUM(e.small_read_reqs  - NVL(b.small_read_reqs, 0))  small_reads,
                   SUM(e.small_write_reqs - NVL(b.small_write_reqs, 0)) small_writes,
                   SUM(e.large_read_reqs  - NVL(b.large_read_reqs, 0))  large_reads,
                   SUM(e.large_write_reqs - NVL(b.large_write_reqs, 0)) large_writes,
                   ROUND(SUM(e.small_read_servicetime  - NVL(b.small_read_servicetime, 0))
                         / NULLIF(SUM(e.small_read_reqs - NVL(b.small_read_reqs, 0)), 0), 2)
                                                                         avg_small_read_ms,
                   ROUND(SUM(e.small_write_servicetime - NVL(b.small_write_servicetime, 0))
                         / NULLIF(SUM(e.small_write_reqs - NVL(b.small_write_reqs, 0)), 0), 2)
                                                                         avg_small_write_ms
            FROM dba_hist_iostat_function e
            JOIN dba_hist_iostat_function b
              ON b.snap_id         = :b
             AND b.dbid            = e.dbid
             AND b.instance_number = e.instance_number
             AND b.function_name   = e.function_name
            WHERE e.snap_id         = :e
              AND e.dbid            = :dbid
              AND e.instance_number = :inst
            GROUP BY function_name
            ORDER BY small_reads + large_reads DESC
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})

    def get_file_io_stats(self, begin_snap_id, end_snap_id, dbid, instance_number=1, top_n=10):
        sql = """
            SELECT filename,
                   SUM(e.phyrds  - NVL(b.phyrds, 0))  phyrds,
                   SUM(e.phywrts - NVL(b.phywrts, 0)) phywrts,
                   ROUND(SUM(e.readtim  - NVL(b.readtim, 0))
                         / NULLIF(SUM(e.phyrds - NVL(b.phyrds, 0)), 0) * 10, 2)
                                                        avg_read_ms,
                   ROUND(SUM(e.writetim - NVL(b.writetim, 0))
                         / NULLIF(SUM(e.phywrts - NVL(b.phywrts, 0)), 0) * 10, 2)
                                                        avg_write_ms
            FROM dba_hist_filestatxs e
            JOIN dba_hist_filestatxs b
              ON b.snap_id         = :b
             AND b.dbid            = e.dbid
             AND b.instance_number = e.instance_number
             AND b.file#           = e.file#
            WHERE e.snap_id         = :e
              AND e.dbid            = :dbid
              AND e.instance_number = :inst
            GROUP BY filename
            ORDER BY phyrds + phywrts DESC
            FETCH FIRST :top_n ROWS ONLY
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number,
                                       "top_n": top_n})

    # ------------------------------------------------------------------ #
    #  OS Statistics
    # ------------------------------------------------------------------ #

    def get_os_stats(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT stat_name,
                   SUM(e.value - NVL(b.value, 0)) delta_value
            FROM dba_hist_osstat e
            JOIN dba_hist_osstat b
              ON b.snap_id         = :b
             AND b.dbid            = e.dbid
             AND b.instance_number = e.instance_number
             AND b.osstat_id       = e.osstat_id
            WHERE e.snap_id         = :e
              AND e.dbid            = :dbid
              AND e.instance_number = :inst
            GROUP BY stat_name
            ORDER BY stat_name
        """
        rows = self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})
        return {r["stat_name"]: float(r["delta_value"] or 0) for r in rows}

    # ------------------------------------------------------------------ #
    #  Segment Statistics
    # ------------------------------------------------------------------ #

    def get_top_segments(self, begin_snap_id, end_snap_id, dbid,
                         instance_number=1, top_n=10, order_by="logical_reads_total"):
        valid_cols = {
            "logical_reads_total", "physical_reads_total",
            "physical_writes_total", "buffer_busy_waits_total",
            "gc_buffer_busy_complete_total", "db_block_changes_total",
        }
        if order_by not in valid_cols:
            order_by = "logical_reads_total"

        sql = f"""
            SELECT owner, object_name, object_type,
                   SUM(logical_reads_total)        logical_reads,
                   SUM(physical_reads_total)       physical_reads,
                   SUM(physical_writes_total)      physical_writes,
                   SUM(buffer_busy_waits_total)    buffer_busy_waits,
                   SUM(db_block_changes_total)     db_block_changes
            FROM (
                SELECT o.owner, o.object_name, o.object_type,
                       s.logical_reads_total,
                       s.physical_reads_total,
                       s.physical_writes_total,
                       s.buffer_busy_waits_total,
                       s.db_block_changes_total
                FROM dba_hist_seg_stat s
                JOIN dba_hist_seg_stat_obj o
                  ON o.dataobj# = s.dataobj# AND o.obj# = s.obj#
                 AND o.dbid = s.dbid
                WHERE s.snap_id         BETWEEN :b AND :e
                  AND s.dbid            = :dbid
                  AND s.instance_number = :inst
            )
            GROUP BY owner, object_name, object_type
            ORDER BY {order_by} DESC NULLS LAST
            FETCH FIRST :top_n ROWS ONLY
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number,
                                       "top_n": top_n})

    # ------------------------------------------------------------------ #
    #  Tablespace Usage
    # ------------------------------------------------------------------ #

    def get_tablespace_usage(self):
        sql = """
            SELECT df.tablespace_name,
                   ROUND(df.total_mb, 2)                                   total_mb,
                   ROUND(NVL(fs.free_mb, 0), 2)                            free_mb,
                   ROUND(df.total_mb - NVL(fs.free_mb, 0), 2)             used_mb,
                   ROUND((df.total_mb - NVL(fs.free_mb, 0))
                         / NULLIF(df.total_mb, 0) * 100, 1)               used_pct
            FROM (
                SELECT tablespace_name, SUM(bytes) / 1024 / 1024 total_mb
                FROM dba_data_files
                GROUP BY tablespace_name
            ) df
            LEFT JOIN (
                SELECT tablespace_name, SUM(bytes) / 1024 / 1024 free_mb
                FROM dba_free_space
                GROUP BY tablespace_name
            ) fs ON fs.tablespace_name = df.tablespace_name
            ORDER BY used_pct DESC NULLS LAST
        """
        return self.db.fetch_all(sql)

    # ------------------------------------------------------------------ #
    #  Library Cache
    # ------------------------------------------------------------------ #

    def get_library_cache(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT namespace,
                   SUM(e.gets     - NVL(b.gets, 0))     gets,
                   SUM(e.gethits  - NVL(b.gethits, 0))  gethits,
                   SUM(e.pins     - NVL(b.pins, 0))     pins,
                   SUM(e.pinhits  - NVL(b.pinhits, 0))  pinhits,
                   SUM(e.reloads  - NVL(b.reloads, 0))  reloads,
                   SUM(e.invalidations - NVL(b.invalidations, 0)) invalidations,
                   ROUND(SUM(e.gethits - NVL(b.gethits, 0))
                         / NULLIF(SUM(e.gets - NVL(b.gets, 0)), 0) * 100, 2) get_hit_pct,
                   ROUND(SUM(e.pinhits - NVL(b.pinhits, 0))
                         / NULLIF(SUM(e.pins - NVL(b.pins, 0)), 0) * 100, 2) pin_hit_pct
            FROM dba_hist_librarycache e
            JOIN dba_hist_librarycache b
              ON b.snap_id         = :b
             AND b.dbid            = e.dbid
             AND b.instance_number = e.instance_number
             AND b.namespace       = e.namespace
            WHERE e.snap_id         = :e
              AND e.dbid            = :dbid
              AND e.instance_number = :inst
            GROUP BY namespace
            ORDER BY pins DESC
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})

    # ------------------------------------------------------------------ #
    #  Undo Statistics
    # ------------------------------------------------------------------ #

    def get_undo_stats(self, begin_snap_id, end_snap_id, dbid, instance_number=1):
        sql = """
            SELECT TO_CHAR(begin_time, 'YYYY-MM-DD HH24:MI') begin_time,
                   maxquerylen, maxconcurrency, undoblks,
                   txncount, nospaceerrcnt, ssolderrcnt, activeblks, unexpiredblks
            FROM dba_hist_undostat
            WHERE begin_time >= (
                SELECT MIN(begin_interval_time) FROM dba_hist_snapshot
                WHERE snap_id = :b AND dbid = :dbid AND instance_number = :inst
            )
            AND end_time <= (
                SELECT MAX(end_interval_time) FROM dba_hist_snapshot
                WHERE snap_id = :e AND dbid = :dbid AND instance_number = :inst
            )
            AND dbid = :dbid AND instance_number = :inst
            ORDER BY begin_time
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number})

    # ------------------------------------------------------------------ #
    #  Latch Statistics
    # ------------------------------------------------------------------ #

    def get_top_latches(self, begin_snap_id, end_snap_id, dbid,
                        instance_number=1, top_n=10):
        sql = """
            SELECT latch_name,
                   SUM(e.gets        - NVL(b.gets, 0))        gets,
                   SUM(e.misses      - NVL(b.misses, 0))      misses,
                   SUM(e.sleeps      - NVL(b.sleeps, 0))      sleeps,
                   SUM(e.spin_gets   - NVL(b.spin_gets, 0))   spin_gets,
                   ROUND(SUM(e.misses - NVL(b.misses, 0))
                         / NULLIF(SUM(e.gets - NVL(b.gets, 0)), 0) * 100, 4)
                         miss_pct
            FROM dba_hist_latch e
            JOIN dba_hist_latch b
              ON b.snap_id         = :b
             AND b.dbid            = e.dbid
             AND b.instance_number = e.instance_number
             AND b.latch#          = e.latch#
            WHERE e.snap_id         = :e
              AND e.dbid            = :dbid
              AND e.instance_number = :inst
            GROUP BY latch_name
            HAVING SUM(e.misses - NVL(b.misses, 0)) > 0
            ORDER BY misses DESC NULLS LAST
            FETCH FIRST :top_n ROWS ONLY
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number,
                                       "top_n": top_n})

    # ------------------------------------------------------------------ #
    #  Enqueue (Lock) Statistics
    # ------------------------------------------------------------------ #

    def get_enqueue_stats(self, begin_snap_id, end_snap_id, dbid,
                          instance_number=1, top_n=10):
        sql = """
            SELECT eq_type,
                   SUM(e.total_req#     - NVL(b.total_req#, 0))     total_requests,
                   SUM(e.total_wait#    - NVL(b.total_wait#, 0))    total_waits,
                   SUM(e.succ_req#      - NVL(b.succ_req#, 0))      succ_requests,
                   SUM(e.failed_req#    - NVL(b.failed_req#, 0))    failed_requests,
                   ROUND(SUM(e.cum_wait_time - NVL(b.cum_wait_time, 0)) / 1000, 2)
                                                                     wait_time_secs
            FROM dba_hist_enqueue_stat e
            JOIN dba_hist_enqueue_stat b
              ON b.snap_id         = :b
             AND b.dbid            = e.dbid
             AND b.instance_number = e.instance_number
             AND b.eq_type         = e.eq_type
            WHERE e.snap_id         = :e
              AND e.dbid            = :dbid
              AND e.instance_number = :inst
            GROUP BY eq_type
            HAVING SUM(e.total_wait# - NVL(b.total_wait#, 0)) > 0
            ORDER BY wait_time_secs DESC
            FETCH FIRST :top_n ROWS ONLY
        """
        return self.db.fetch_all(sql, {"b": begin_snap_id, "e": end_snap_id,
                                       "dbid": dbid, "inst": instance_number,
                                       "top_n": top_n})
