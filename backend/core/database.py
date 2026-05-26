"""
Inqaz Database — Dual-Engine Persistence Manager.

Supports both production PostgreSQL (on Supabase) and fallback SQLite.
Automatically handles parameter translations (? vs %s) and row factory conversions
to ensure the API code remains 100% database-agnostic.
"""

import sqlite3
import psycopg2
import psycopg2.extras
import uuid
import json
import os
from datetime import datetime
from typing import Dict, List, Optional

# ── Environment Configurations ────────────────────────────────────────────────
DATABASE_TYPE = os.getenv("DATABASE_TYPE", "sqlite").lower()
DATABASE_URL  = os.getenv("DATABASE_URL", "")

# Fallback SQLite Path
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "Inqaz.db")

print(f"[DB] Initializing persistence layer. Mode: {DATABASE_TYPE.upper()}")


def _get_sqlite_conn() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _get_pg_conn():
    if not DATABASE_URL:
        raise ValueError("[DB] PostgreSQL selected but DATABASE_URL is not set in environment.")
    # Use RealDictCursor to mirror sqlite3.Row dict-like behavior
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor)
    return conn


def _execute_sql(query: str, params: tuple = (), is_write: bool = False, fetch_all: bool = False, fetch_one: bool = False):
    """
    Executes a query against the active database engine.
    Translates '?' placeholders to '%s' dynamically when running on PostgreSQL.
    """
    if DATABASE_TYPE == "postgres":
        # Convert SQLite ? parameters to PostgreSQL %s parameters
        query = query.replace("?", "%s")
        conn = _get_pg_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(query, params)
                if is_write:
                    conn.commit()
                    rowcount = cur.rowcount
                    return rowcount
                if fetch_all:
                    return [dict(row) for row in cur.fetchall()]
                if fetch_one:
                    row = cur.fetchone()
                    return dict(row) if row else None
        except Exception as e:
            if is_write:
                conn.rollback()
            raise e
        finally:
            conn.close()
    else:
        conn = _get_sqlite_conn()
        try:
            cur = conn.cursor()
            cur.execute(query, params)
            if is_write:
                conn.commit()
                rowcount = cur.rowcount
                return rowcount
            if fetch_all:
                rows = cur.fetchall()
                return [dict(row) for row in rows]
            if fetch_one:
                row = cur.fetchone()
                return dict(row) if row else None
        finally:
            conn.close()


def init_db():
    """Create tables on remote PostgreSQL or local SQLite."""
    if DATABASE_TYPE == "postgres":
        conn = _get_pg_conn()
        try:
            with conn.cursor() as cur:
                # PostgreSQL requires SERIAL instead of AUTOINCREMENT
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS incidents (
                        id                VARCHAR(50) PRIMARY KEY,
                        created_at        VARCHAR(50) NOT NULL,
                        incident_type     VARCHAR(100) NOT NULL,
                        severity_score    INTEGER DEFAULT 0,
                        severity_tier     VARCHAR(20) DEFAULT 'MILD',
                        ai_confidence     REAL DEFAULT 0,
                        priority          VARCHAR(20) DEFAULT 'NONE',
                        gps_lat           REAL DEFAULT 30.0444,
                        gps_lon           REAL DEFAULT 31.2357,
                        google_maps_link  TEXT,
                        status            VARCHAR(20) DEFAULT 'PENDING',
                        assigned_to       VARCHAR(100) DEFAULT '',
                        response_time_sec INTEGER DEFAULT NULL,
                        resolution_notes  TEXT DEFAULT '',
                        resolved_at       VARCHAR(50) DEFAULT NULL,
                        dispatched_services TEXT DEFAULT '[]',
                        arabic_summary    TEXT DEFAULT '',
                        mode              VARCHAR(50) DEFAULT 'SIMULATION',
                        image_base64      TEXT DEFAULT '',
                        mci_triage        TEXT DEFAULT '{}'
                    );

                    CREATE TABLE IF NOT EXISTS activity_log (
                        id            SERIAL PRIMARY KEY,
                        incident_id   VARCHAR(50) NOT NULL,
                        timestamp     VARCHAR(50) NOT NULL,
                        action        VARCHAR(50) NOT NULL,
                        old_value     TEXT DEFAULT '',
                        new_value     TEXT DEFAULT '',
                        operator      VARCHAR(100) DEFAULT 'system',
                        FOREIGN KEY (incident_id) REFERENCES incidents(id)
                    );

                    CREATE INDEX IF NOT EXISTS idx_incidents_created ON incidents(created_at);
                    CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
                    CREATE INDEX IF NOT EXISTS idx_incidents_type ON incidents(incident_type);
                    CREATE INDEX IF NOT EXISTS idx_activity_incident ON activity_log(incident_id);
                """)
                conn.commit()
            print("[DB] Supabase PostgreSQL database tables initialized.")
        except Exception as e:
            conn.rollback()
            print(f"[DB] PostgreSQL initialization failed: {e}. Falling back to SQLite.")
        finally:
            conn.close()
    else:
        conn = _get_sqlite_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS incidents (
                id                TEXT PRIMARY KEY,
                created_at        TEXT NOT NULL,
                incident_type     TEXT NOT NULL,
                severity_score    INTEGER DEFAULT 0,
                severity_tier     TEXT DEFAULT 'MILD',
                ai_confidence     REAL DEFAULT 0,
                priority          TEXT DEFAULT 'NONE',
                gps_lat           REAL DEFAULT 30.0444,
                gps_lon           REAL DEFAULT 31.2357,
                google_maps_link  TEXT,
                status            TEXT DEFAULT 'PENDING',
                assigned_to       TEXT DEFAULT '',
                response_time_sec INTEGER DEFAULT NULL,
                resolution_notes  TEXT DEFAULT '',
                resolved_at       TEXT DEFAULT NULL,
                dispatched_services TEXT DEFAULT '[]',
                arabic_summary    TEXT DEFAULT '',
                mode              TEXT DEFAULT 'SIMULATION',
                image_base64      TEXT DEFAULT '',
                mci_triage        TEXT DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS activity_log (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                incident_id   TEXT NOT NULL,
                timestamp     TEXT NOT NULL,
                action        TEXT NOT NULL,
                old_value     TEXT DEFAULT '',
                new_value     TEXT DEFAULT '',
                operator      TEXT DEFAULT 'system',
                FOREIGN KEY (incident_id) REFERENCES incidents(id)
            );

            CREATE INDEX IF NOT EXISTS idx_incidents_created ON incidents(created_at);
            CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
            CREATE INDEX IF NOT EXISTS idx_incidents_type ON incidents(incident_type);
            CREATE INDEX IF NOT EXISTS idx_activity_incident ON activity_log(incident_id);
        """)
        conn.close()
        print("[DB] Local SQLite database tables initialized.")


# ── CRUD Operations ──────────────────────────────────────────────────────────

def create_incident(dispatch_report: Dict) -> str:
    """Save a new incident from a dispatch report. Returns the incident UUID."""
    incident_id = str(uuid.uuid4())[:8]  # Short UUID for readability
    now = datetime.now().isoformat()

    _execute_sql("""
        INSERT INTO incidents (
            id, created_at, incident_type, severity_score, severity_tier,
            ai_confidence, priority, gps_lat, gps_lon, google_maps_link,
            status, dispatched_services, arabic_summary, mode, image_base64,
            mci_triage
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        incident_id,
        dispatch_report.get("timestamp", now),
        dispatch_report.get("scene_classification", "UNKNOWN"),
        dispatch_report.get("severity_score", 0),
        dispatch_report.get("severity_tier", "MILD"),
        float(str(dispatch_report.get("ai_confidence", "0")).replace("%", "")),
        dispatch_report.get("priority", "NONE"),
        dispatch_report.get("gps", {}).get("lat", 30.0444),
        dispatch_report.get("gps", {}).get("lon", 31.2357),
        dispatch_report.get("google_maps_link", ""),
        "PENDING",
        json.dumps(dispatch_report.get("dispatched_services", []), ensure_ascii=False),
        dispatch_report.get("arabic_summary", ""),
        dispatch_report.get("mode", "SIMULATION"),
        dispatch_report.get("image_base64", ""),
        json.dumps(dispatch_report.get("mci_triage", {}), ensure_ascii=False),
    ), is_write=True)

    # Log creation
    _execute_sql("""
        INSERT INTO activity_log (incident_id, timestamp, action, new_value, operator)
        VALUES (?, ?, 'CREATED', 'PENDING', 'AI System')
    """, (incident_id, now), is_write=True)

    return incident_id


def get_all_incidents(
    status: Optional[str] = None,
    incident_type: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[Dict]:
    """Get all incidents with optional filtering."""
    query = "SELECT * FROM incidents"
    params = []
    conditions = []

    if status:
        conditions.append("status = ?")
        params.append(status)
    if incident_type:
        conditions.append("incident_type = ?")
        params.append(incident_type)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    return _execute_sql(query, tuple(params), fetch_all=True)


def get_incident(incident_id: str) -> Optional[Dict]:
    """Get a single incident by ID."""
    return _execute_sql("SELECT * FROM incidents WHERE id = ?", (incident_id,), fetch_one=True)


def update_incident_status(incident_id: str, new_status: str, operator: str = "operator") -> bool:
    """Update incident status and compute metadata."""
    now = datetime.now().isoformat()

    incident = get_incident(incident_id)
    if not incident:
        return False

    old_status = incident["status"]
    updates = {"status": new_status}

    if new_status == "RESPONDING" and old_status == "PENDING":
        created = datetime.fromisoformat(incident["created_at"])
        elapsed = (datetime.now() - created).total_seconds()
        updates["response_time_sec"] = int(elapsed)

    if new_status in ("RESOLVED", "DISMISSED"):
        updates["resolved_at"] = now

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [incident_id]
    
    _execute_sql(f"UPDATE incidents SET {set_clause} WHERE id = ?", tuple(values), is_write=True)

    # Log the change
    _execute_sql("""
        INSERT INTO activity_log (incident_id, timestamp, action, old_value, new_value, operator)
        VALUES (?, ?, 'STATUS_CHANGE', ?, ?, ?)
    """, (incident_id, now, old_status, new_status, operator), is_write=True)

    return True


def add_incident_notes(incident_id: str, notes: str, operator: str = "operator") -> bool:
    """Add resolution notes to an incident."""
    now = datetime.now().isoformat()

    rowcount = _execute_sql(
        "UPDATE incidents SET resolution_notes = ? WHERE id = ?",
        (notes, incident_id), is_write=True
    )
    if rowcount == 0:
        return False

    _execute_sql("""
        INSERT INTO activity_log (incident_id, timestamp, action, new_value, operator)
        VALUES (?, ?, 'NOTE_ADDED', ?, ?)
    """, (incident_id, now, notes, operator), is_write=True)

    return True


def get_activity_log(incident_id: str) -> List[Dict]:
    """Get the full activity timeline for an incident."""
    return _execute_sql(
        "SELECT * FROM activity_log WHERE incident_id = ? ORDER BY timestamp ASC",
        (incident_id,), fetch_all=True
    )


def get_analytics() -> Dict:
    """Compute aggregated analytics for the dashboard."""
    total = _execute_sql("SELECT COUNT(*) as c FROM incidents", fetch_one=True)["c"]
    pending = _execute_sql("SELECT COUNT(*) as c FROM incidents WHERE status = 'PENDING'", fetch_one=True)["c"]
    responding = _execute_sql("SELECT COUNT(*) as c FROM incidents WHERE status = 'RESPONDING'", fetch_one=True)["c"]
    resolved = _execute_sql("SELECT COUNT(*) as c FROM incidents WHERE status = 'RESOLVED'", fetch_one=True)["c"]
    dismissed = _execute_sql("SELECT COUNT(*) as c FROM incidents WHERE status = 'DISMISSED'", fetch_one=True)["c"]

    type_rows = _execute_sql(
        "SELECT incident_type, COUNT(*) as c FROM incidents GROUP BY incident_type", fetch_all=True
    )
    by_type = {row["incident_type"]: row["c"] for row in type_rows}

    avg_row = _execute_sql(
        "SELECT AVG(response_time_sec) as avg_time FROM incidents WHERE response_time_sec IS NOT NULL", fetch_one=True
    )
    avg_response_time = round(float(avg_row["avg_time"] or 0), 1)

    priority_rows = _execute_sql(
        "SELECT priority, COUNT(*) as c FROM incidents GROUP BY priority", fetch_all=True
    )
    by_priority = {row["priority"]: row["c"] for row in priority_rows}

    tier_rows = _execute_sql(
        "SELECT severity_tier, COUNT(*) as c FROM incidents GROUP BY severity_tier", fetch_all=True
    )
    by_tier = {row["severity_tier"]: row["c"] for row in tier_rows}

    # Recent trend (last 7 days) handles postgres dates vs sqlite dates
    if DATABASE_TYPE == "postgres":
        trend_rows = _execute_sql("""
            SELECT DATE(TO_TIMESTAMP(created_at, 'YYYY-MM-DD"T"HH24:MI:SS')) as day, COUNT(*) as c
            FROM incidents
            WHERE created_at >= to_char(NOW() - INTERVAL '7 days', 'YYYY-MM-DD"T"HH24:MI:SS')
            GROUP BY day
            ORDER BY day
        """, fetch_all=True)
    else:
        trend_rows = _execute_sql("""
            SELECT DATE(created_at) as day, COUNT(*) as c
            FROM incidents
            WHERE created_at >= datetime('now', '-7 days')
            GROUP BY DATE(created_at)
            ORDER BY day
        """, fetch_all=True)

    daily_trend = [{"date": str(row["day"]), "count": row["c"]} for row in trend_rows]

    return {
        "total_incidents": total,
        "by_status": {
            "pending": pending,
            "responding": responding,
            "resolved": resolved,
            "dismissed": dismissed,
        },
        "by_type": by_type,
        "by_priority": by_priority,
        "by_tier": by_tier,
        "avg_response_time_sec": avg_response_time,
        "resolution_rate": round((resolved / total * 100) if total > 0 else 0, 1),
        "daily_trend": daily_trend,
    }


# Initialize tables on load
init_db()
