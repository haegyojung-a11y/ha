"""
Oracle DB Connection Manager
Supports Oracle 12c ~ 19c using python-oracledb (thin mode, no client needed)
Fallback to cx_Oracle if available
"""
import sys
import getpass


def get_oracle_driver():
    """Return available Oracle driver module."""
    try:
        import oracledb
        return oracledb, "oracledb"
    except ImportError:
        pass
    try:
        import cx_Oracle as oracledb
        return oracledb, "cx_Oracle"
    except ImportError:
        pass
    return None, None


class OracleConnector:
    def __init__(self, host, port, service_name, username, password=None,
                 sysdba=False, encoding="UTF-8"):
        self.host = host
        self.port = int(port)
        self.service_name = service_name
        self.username = username
        self.password = password
        self.sysdba = sysdba
        self.encoding = encoding
        self.conn = None
        self.driver_module = None
        self.driver_name = None

    def connect(self):
        """Establish DB connection."""
        module, name = get_oracle_driver()
        if module is None:
            print("[ERROR] Oracle driver not found.")
            print("  Install with: pip install oracledb")
            sys.exit(1)

        self.driver_module = module
        self.driver_name = name

        if self.password is None:
            self.password = getpass.getpass(
                f"Password for {self.username}@{self.host}:{self.port}/{self.service_name}: "
            )

        dsn = f"{self.host}:{self.port}/{self.service_name}"

        try:
            kwargs = {
                "user": self.username,
                "password": self.password,
                "dsn": dsn,
            }

            if name == "oracledb":
                # python-oracledb thin mode (no Oracle client required)
                module.init_oracle_client()  # thick mode if client installed
            if self.sysdba:
                kwargs["mode"] = module.AUTH_MODE_SYSDBA if name == "oracledb" else module.SYSDBA

            self.conn = module.connect(**kwargs)
            print(f"[OK] Connected via {name} -> {self.username}@{self.host}:{self.port}/{self.service_name}")
            return self.conn
        except Exception as e:
            # Retry in thin mode if thick mode init failed
            if name == "oracledb":
                try:
                    kwargs = {
                        "user": self.username,
                        "password": self.password,
                        "dsn": dsn,
                    }
                    if self.sysdba:
                        kwargs["mode"] = module.AUTH_MODE_SYSDBA
                    self.conn = module.connect(**kwargs)
                    print(f"[OK] Connected via {name} (thin mode) -> {self.username}@{self.host}:{self.port}/{self.service_name}")
                    return self.conn
                except Exception as e2:
                    print(f"[ERROR] Connection failed: {e2}")
                    sys.exit(1)
            else:
                print(f"[ERROR] Connection failed: {e}")
                sys.exit(1)

    def cursor(self):
        return self.conn.cursor()

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    def fetch_one(self, sql, params=None):
        cur = self.cursor()
        try:
            cur.execute(sql, params or {})
            return cur.fetchone()
        finally:
            cur.close()

    def fetch_all(self, sql, params=None):
        cur = self.cursor()
        try:
            cur.execute(sql, params or {})
            columns = [d[0].lower() for d in cur.description]
            rows = cur.fetchall()
            return [dict(zip(columns, row)) for row in rows]
        finally:
            cur.close()

    def get_db_version(self):
        row = self.fetch_one("SELECT version FROM v$instance")
        return row[0] if row else "unknown"

    def get_db_name(self):
        row = self.fetch_one("SELECT name FROM v$database")
        return row[0] if row else "unknown"

    def get_instance_info(self):
        sql = """
            SELECT i.instance_number, i.instance_name, i.host_name,
                   i.version, i.startup_time, i.status,
                   d.name db_name, d.db_unique_name, d.platform_name
            FROM v$instance i, v$database d
        """
        row = self.fetch_one(sql)
        if row:
            return {
                "instance_number": row[0],
                "instance_name":   row[1],
                "host_name":       row[2],
                "version":         row[3],
                "startup_time":    row[4],
                "status":          row[5],
                "db_name":         row[6],
                "db_unique_name":  row[7],
                "platform_name":   row[8],
            }
        return {}
