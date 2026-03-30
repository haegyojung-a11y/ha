"""
Performance Analyzer
Derives insights and recommendations from collected AWR data.
"""


class AWRAnalyzer:
    def __init__(self, collector, begin_snap_id, end_snap_id, dbid, instance_number=1):
        self.c = collector
        self.begin_snap = begin_snap_id
        self.end_snap = end_snap_id
        self.dbid = dbid
        self.inst = instance_number
        self.elapsed_secs = self.c.get_elapsed_seconds(
            begin_snap_id, end_snap_id, dbid, instance_number
        )

    # ------------------------------------------------------------------ #
    #  Collect all sections
    # ------------------------------------------------------------------ #

    def run(self):
        print("[INFO] Collecting AWR data ...")
        result = {}
        result["elapsed_secs"] = self.elapsed_secs

        print("  - Instance info")
        result["instance_info"] = self.c.db.get_instance_info()

        print("  - Snapshot range")
        result["snap_range"] = self.c.get_snap_range(
            self.begin_snap, self.end_snap, self.dbid
        )

        print("  - Load profile (sysstat)")
        sysstat = self.c.get_load_profile(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )
        result["load_profile"] = self._build_load_profile(sysstat)

        print("  - Time model")
        result["time_model"] = self.c.get_time_model(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - Top wait events")
        result["wait_events"] = self.c.get_top_wait_events(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - Top SQL by elapsed time")
        result["top_sql_elapsed"] = self.c.get_top_sql(
            self.begin_snap, self.end_snap, self.dbid, self.inst,
            order_by="elapsed_time_total"
        )
        print("  - Top SQL by CPU time")
        result["top_sql_cpu"] = self.c.get_top_sql(
            self.begin_snap, self.end_snap, self.dbid, self.inst,
            order_by="cpu_time_total"
        )
        print("  - Top SQL by disk reads")
        result["top_sql_disk"] = self.c.get_top_sql(
            self.begin_snap, self.end_snap, self.dbid, self.inst,
            order_by="disk_reads_total"
        )
        print("  - Top SQL by buffer gets")
        result["top_sql_buffer"] = self.c.get_top_sql(
            self.begin_snap, self.end_snap, self.dbid, self.inst,
            order_by="buffer_gets_total"
        )

        print("  - Cache hit ratios")
        cache_stats = self.c.get_cache_hit_ratios(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )
        result["efficiency"] = self._calc_efficiency(cache_stats)

        print("  - SGA stats")
        result["sga"] = self.c.get_sga_stats(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - PGA stats")
        result["pga"] = self.c.get_pga_stats(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - I/O stats by function")
        result["io_function"] = self.c.get_io_stats(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - I/O stats by file")
        result["io_file"] = self.c.get_file_io_stats(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - OS stats")
        os_raw = self.c.get_os_stats(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )
        result["os_stats"] = self._build_os_stats(os_raw)

        print("  - Library cache")
        result["library_cache"] = self.c.get_library_cache(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - Top segments by logical reads")
        result["top_segments"] = self.c.get_top_segments(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - Tablespace usage")
        result["tablespace"] = self.c.get_tablespace_usage()

        print("  - Latch stats")
        result["latches"] = self.c.get_top_latches(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - Enqueue (lock) stats")
        result["enqueues"] = self.c.get_enqueue_stats(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - Undo stats")
        result["undo"] = self.c.get_undo_stats(
            self.begin_snap, self.end_snap, self.dbid, self.inst
        )

        print("  - Generating recommendations")
        result["recommendations"] = self._generate_recommendations(result)

        return result

    # ------------------------------------------------------------------ #
    #  Internal helpers
    # ------------------------------------------------------------------ #

    def _build_load_profile(self, stats):
        elapsed = max(self.elapsed_secs, 1)
        per_sec  = lambda v: round(v / elapsed, 2)
        per_txn  = lambda v, txn: round(v / max(txn, 1), 2)

        txns = stats.get("user commits", 0) + stats.get("user rollbacks", 0)

        def s(name):
            return stats.get(name, 0)

        return {
            "elapsed_secs":          round(elapsed, 1),
            "transactions_per_sec":  per_sec(txns),
            "db_time_per_sec":       per_sec(s("DB time") / 1e6),
            "db_cpu_per_sec":        per_sec(s("DB CPU") / 1e6),
            "redo_size_per_sec_kb":  per_sec(s("redo size") / 1024),
            "logical_reads_per_sec": per_sec(s("logical reads")),
            "block_changes_per_sec": per_sec(s("block changes")),
            "phys_reads_per_sec":    per_sec(s("physical reads")),
            "phys_writes_per_sec":   per_sec(s("physical writes")),
            "read_io_req_per_sec":   per_sec(s("read IO requests")),
            "write_io_req_per_sec":  per_sec(s("write IO requests")),
            "user_calls_per_sec":    per_sec(s("user calls")),
            "parses_per_sec":        per_sec(s("parses")),
            "hard_parses_per_sec":   per_sec(s("hard parses")),
            "executes_per_sec":      per_sec(s("execute count")),
            "rollbacks_per_sec":     per_sec(s("user rollbacks")),
            "commits_per_sec":       per_sec(s("user commits")),
            "sorts_mem_per_sec":     per_sec(s("sorts (memory)")),
            "sorts_disk_per_sec":    per_sec(s("sorts (disk)")),
            "logons_per_sec":        per_sec(s("logons cumulative")),
            "phys_reads_per_txn":    per_txn(s("physical reads"), txns),
            "phys_writes_per_txn":   per_txn(s("physical writes"), txns),
            "redo_kb_per_txn":       per_txn(s("redo size") / 1024, txns),
            "logical_reads_per_txn": per_txn(s("logical reads"), txns),
        }

    def _calc_efficiency(self, stats):
        def s(name):
            return stats.get(name, 0)

        logical    = s("session logical reads") + s("db block gets")
        consistent = s("consistent gets from cache") + s("db block gets from cache")
        phys_cache = s("physical reads cache")
        phys_total = s("physical reads")
        parses     = s("parse count (total)")
        hard_p     = s("parse count (hard)")
        sorts_disk = s("sorts (disk)")
        sorts_mem  = s("sorts (memory)")

        def pct(num, den):
            return round(num / max(den, 1) * 100, 2)

        return {
            "buffer_cache_hit_pct":    pct(consistent - phys_cache, consistent),
            "library_cache_hit_pct":   pct(parses - hard_p, parses),
            "soft_parse_pct":          pct(parses - hard_p, parses),
            "in_memory_sort_pct":      pct(sorts_mem, sorts_mem + sorts_disk),
            "redo_nowait_pct":         None,  # needs redo nowait requests / requests
            "physical_reads_pct":      pct(phys_total, max(logical, 1)),
        }

    def _build_os_stats(self, raw: dict):
        num_cpus  = int(raw.get("NUM_CPUS", raw.get("NUM_CPU_CORES", 1)) or 1)
        num_cores = int(raw.get("NUM_CPU_CORES", num_cpus) or num_cpus)
        busy_time = raw.get("BUSY_TIME", 0)
        idle_time = raw.get("IDLE_TIME", 0)
        total_time = busy_time + idle_time
        cpu_util_pct = round(busy_time / max(total_time, 1) * 100, 1)

        return {
            "num_cpus":          num_cpus,
            "num_cores":         num_cores,
            "physical_memory_gb": round(raw.get("PHYSICAL_MEMORY_BYTES", 0) / (1024**3), 2),
            "cpu_util_pct":      cpu_util_pct,
            "busy_time_secs":    round(busy_time / 100, 1),
            "idle_time_secs":    round(idle_time / 100, 1),
            "user_time_secs":    round(raw.get("USER_TIME", 0) / 100, 1),
            "sys_time_secs":     round(raw.get("SYS_TIME", 0) / 100, 1),
            "iowait_time_secs":  round(raw.get("IOWAIT_TIME", 0) / 100, 1),
            "vm_in_bytes":       raw.get("VM_IN_BYTES", 0),
            "vm_out_bytes":      raw.get("VM_OUT_BYTES", 0),
        }

    # ------------------------------------------------------------------ #
    #  Recommendations
    # ------------------------------------------------------------------ #

    def _generate_recommendations(self, data) -> list:
        recs = []

        # 1. Buffer cache hit ratio
        eff = data.get("efficiency", {})
        bhr = eff.get("buffer_cache_hit_pct", 100)
        if bhr is not None and bhr < 95:
            recs.append({
                "severity": "HIGH",
                "category": "Memory",
                "title": f"Buffer Cache Hit Ratio 낮음 ({bhr:.1f}%)",
                "detail": "Buffer Cache Hit Ratio가 95% 미만입니다. "
                          "DB_CACHE_SIZE 증가 또는 불필요한 Full Table Scan SQL 튜닝을 검토하세요.",
            })

        # 2. Hard parse ratio
        lp = data.get("load_profile", {})
        hard = lp.get("hard_parses_per_sec", 0)
        parses = lp.get("parses_per_sec", 0)
        if parses > 0:
            hard_pct = hard / parses * 100
            if hard_pct > 10:
                recs.append({
                    "severity": "HIGH",
                    "category": "SQL",
                    "title": f"Hard Parse 비율 높음 ({hard_pct:.1f}%)",
                    "detail": "Bind Variable 사용을 권장합니다. "
                              "CURSOR_SHARING=FORCE 임시 조치를 고려하거나 SQL 재작성하세요.",
                })

        # 3. Sort to disk
        sorts_disk = lp.get("sorts_disk_per_sec", 0)
        if sorts_disk > 1:
            recs.append({
                "severity": "MEDIUM",
                "category": "Memory",
                "title": f"Disk Sort 발생 ({sorts_disk:.2f}/sec)",
                "detail": "PGA_AGGREGATE_TARGET 증가 또는 SORT_AREA_SIZE 조정을 검토하세요.",
            })

        # 4. Physical reads
        phys_reads = lp.get("phys_reads_per_sec", 0)
        if phys_reads > 1000:
            recs.append({
                "severity": "MEDIUM",
                "category": "I/O",
                "title": f"물리 읽기 높음 ({phys_reads:.0f} reads/sec)",
                "detail": "I/O 성능 문제 또는 Full Table Scan을 확인하세요. "
                          "Top SQL Disk Reads 항목을 검토하세요.",
            })

        # 5. Top wait events
        waits = data.get("wait_events", [])
        if waits:
            top_wait = waits[0]
            wait_class = top_wait.get("wait_class", "")
            event_name = top_wait.get("event_name", "")
            time_waited = top_wait.get("time_waited_secs", 0)

            if wait_class == "User I/O" and time_waited > 60:
                recs.append({
                    "severity": "HIGH",
                    "category": "I/O",
                    "title": f"최상위 대기이벤트: {event_name} ({time_waited:.0f}s)",
                    "detail": "I/O 대기가 높습니다. 스토리지 성능, 인덱스 활용도, "
                              "SQL 튜닝을 검토하세요.",
                })
            elif wait_class == "Concurrency" and time_waited > 30:
                recs.append({
                    "severity": "HIGH",
                    "category": "Concurrency",
                    "title": f"최상위 대기이벤트: {event_name} ({time_waited:.0f}s)",
                    "detail": "동시성 경합이 발생합니다. 래치 경합, Hot Block 여부를 확인하세요.",
                })
            elif event_name and "log file sync" in event_name.lower() and time_waited > 30:
                recs.append({
                    "severity": "HIGH",
                    "category": "I/O",
                    "title": f"Log File Sync 대기 높음 ({time_waited:.0f}s)",
                    "detail": "Redo Log 파일을 SSD/빠른 디스크로 이동하거나 "
                              "그룹/멤버 수를 늘리세요. Commit 빈도도 확인하세요.",
                })

        # 6. CPU utilization
        os = data.get("os_stats", {})
        cpu_pct = os.get("cpu_util_pct", 0)
        if cpu_pct > 80:
            recs.append({
                "severity": "HIGH",
                "category": "CPU",
                "title": f"CPU 사용률 높음 ({cpu_pct:.1f}%)",
                "detail": "CPU Bound 환경입니다. Top SQL CPU 항목을 검토하고 "
                          "불필요한 Full Scan/비효율 쿼리를 튜닝하세요.",
            })

        # 7. Tablespace usage
        for ts in data.get("tablespace", []):
            pct = ts.get("used_pct", 0) or 0
            if pct > 85:
                recs.append({
                    "severity": "HIGH" if pct > 95 else "MEDIUM",
                    "category": "Tablespace",
                    "title": f"테이블스페이스 {ts['tablespace_name']} 사용률 높음 ({pct}%)",
                    "detail": f"사용: {ts.get('used_mb', 0):.0f}MB / "
                              f"전체: {ts.get('total_mb', 0):.0f}MB. "
                              "데이터파일 추가 또는 AUTOEXTEND 설정을 검토하세요.",
                })

        # 8. Enqueue waits
        for eq in data.get("enqueues", []):
            if eq.get("wait_time_secs", 0) > 30:
                recs.append({
                    "severity": "MEDIUM",
                    "category": "Lock",
                    "title": f"Enqueue 대기 ({eq['eq_type']}) {eq['wait_time_secs']:.1f}s",
                    "detail": "Lock 경합이 발생합니다. 트랜잭션 설계와 "
                              "오랜 세션의 잠금 보유 여부를 확인하세요.",
                })

        # 9. Undo errors
        for u in data.get("undo", []):
            if (u.get("nospaceerrcnt") or 0) > 0:
                recs.append({
                    "severity": "HIGH",
                    "category": "Undo",
                    "title": f"Undo 공간 부족 오류 발생 ({u['nospaceerrcnt']}건)",
                    "detail": "UNDO Tablespace 크기를 늘리거나 "
                              "UNDO_RETENTION 설정을 검토하세요.",
                })

        # 10. VM paging
        vm_in  = os.get("vm_in_bytes", 0)
        vm_out = os.get("vm_out_bytes", 0)
        if vm_in + vm_out > 100 * 1024 * 1024:
            recs.append({
                "severity": "HIGH",
                "category": "Memory",
                "title": "OS 메모리 Paging 발생",
                "detail": f"Page In: {vm_in/1024/1024:.1f}MB, "
                          f"Page Out: {vm_out/1024/1024:.1f}MB. "
                          "OS 물리 메모리를 확장하거나 SGA/PGA 크기를 줄이세요.",
            })

        if not recs:
            recs.append({
                "severity": "INFO",
                "category": "General",
                "title": "특이사항 없음",
                "detail": "수집된 지표 범위 내에서 주요 성능 문제가 감지되지 않았습니다.",
            })

        # Sort: HIGH > MEDIUM > LOW > INFO
        order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2, "INFO": 3}
        recs.sort(key=lambda r: order.get(r["severity"], 9))
        return recs
