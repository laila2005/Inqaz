"""
Inqaz Database — SQLite persistence for incident management.

Stores all AI-detected incidents with full lifecycle tracking:
detection → dispatch → response → resolution.

Zero dependencies — uses Python's built-in sqlite3 module.
"""

import sqlite3
import uuid
import json
import os
from datetime import datetime
from typing import Dict, List, Optional


DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "data", "Inqaz.db")


def _get_conn() -> sqlite3.Connection:
    """Get a database connection with row_factory for dict-like access."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # Better concurrent read performance
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """Create tables if they don't exist."""
    conn = _get_conn()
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
    
    # Run SQLite migration dynamically to support existing databases
    try:
        conn.execute("ALTER TABLE incidents ADD COLUMN image_base64 TEXT DEFAULT ''")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # Column already exists in the table schema

    try:
        conn.execute("ALTER TABLE incidents ADD COLUMN mci_triage TEXT DEFAULT '{}'")
        conn.commit()
    except sqlite3.OperationalError:
        pass  # Column already exists in the table schema
        
    conn.close()
    print("[DB] SQLite database initialized.")


# ── CRUD Operations ──────────────────────────────────────────────────────────


def create_incident(dispatch_report: Dict) -> str:
    """
    Save a new incident from a dispatch report.
    Returns the incident UUID.
    """
    incident_id = str(uuid.uuid4())[:8]  # Short UUID for readability
    now = datetime.now().isoformat()

    conn = _get_conn()
    conn.execute("""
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
    ))

    # Log creation
    conn.execute("""
        INSERT INTO activity_log (incident_id, timestamp, action, new_value, operator)
        VALUES (?, ?, 'CREATED', 'PENDING', 'AI System')
    """, (incident_id, now))

    conn.commit()
    conn.close()
    return incident_id


def get_all_incidents(
    status: Optional[str] = None,
    incident_type: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
) -> List[Dict]:
    """Get all incidents with optional filtering."""
    conn = _get_conn()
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

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_incident(incident_id: str) -> Optional[Dict]:
    """Get a single incident by ID."""
    conn = _get_conn()
    row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def update_incident_status(incident_id: str, new_status: str, operator: str = "operator") -> bool:
    """
    Update incident status. Automatically computes response_time_sec
    when moving to RESPONDING, and resolved_at when moving to RESOLVED.
    """
    conn = _get_conn()
    now = datetime.now().isoformat()

    incident = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
    if not incident:
        conn.close()
        return False

    old_status = incident["status"]
    updates = {"status": new_status}

    # Calculate response time when first responding
    if new_status == "RESPONDING" and old_status == "PENDING":
        created = datetime.fromisoformat(incident["created_at"])
        elapsed = (datetime.now() - created).total_seconds()
        updates["response_time_sec"] = int(elapsed)

    # Set resolved_at when closing
    if new_status in ("RESOLVED", "DISMISSED"):
        updates["resolved_at"] = now

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [incident_id]
    conn.execute(f"UPDATE incidents SET {set_clause} WHERE id = ?", values)

    # Log the change
    conn.execute("""
        INSERT INTO activity_log (incident_id, timestamp, action, old_value, new_value, operator)
        VALUES (?, ?, 'STATUS_CHANGE', ?, ?, ?)
    """, (incident_id, now, old_status, new_status, operator))

    conn.commit()
    conn.close()
    return True


def add_incident_notes(incident_id: str, notes: str, operator: str = "operator") -> bool:
    """Add resolution notes to an incident."""
    conn = _get_conn()
    now = datetime.now().isoformat()

    result = conn.execute(
        "UPDATE incidents SET resolution_notes = ? WHERE id = ?",
        (notes, incident_id)
    )
    if result.rowcount == 0:
        conn.close()
        return False

    conn.execute("""
        INSERT INTO activity_log (incident_id, timestamp, action, new_value, operator)
        VALUES (?, ?, 'NOTE_ADDED', ?, ?)
    """, (incident_id, now, notes, operator))

    conn.commit()
    conn.close()
    return True


def get_activity_log(incident_id: str) -> List[Dict]:
    """Get the full activity timeline for an incident."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM activity_log WHERE incident_id = ? ORDER BY timestamp ASC",
        (incident_id,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_analytics() -> Dict:
    """Compute aggregated analytics for the dashboard."""
    conn = _get_conn()

    total = conn.execute("SELECT COUNT(*) as c FROM incidents").fetchone()["c"]
    pending = conn.execute("SELECT COUNT(*) as c FROM incidents WHERE status = 'PENDING'").fetchone()["c"]
    responding = conn.execute("SELECT COUNT(*) as c FROM incidents WHERE status = 'RESPONDING'").fetchone()["c"]
    resolved = conn.execute("SELECT COUNT(*) as c FROM incidents WHERE status = 'RESOLVED'").fetchone()["c"]
    dismissed = conn.execute("SELECT COUNT(*) as c FROM incidents WHERE status = 'DISMISSED'").fetchone()["c"]

    # By type
    type_rows = conn.execute(
        "SELECT incident_type, COUNT(*) as c FROM incidents GROUP BY incident_type"
    ).fetchall()
    by_type = {row["incident_type"]: row["c"] for row in type_rows}

    # Average response time (only resolved)
    avg_row = conn.execute(
        "SELECT AVG(response_time_sec) as avg_time FROM incidents WHERE response_time_sec IS NOT NULL"
    ).fetchone()
    avg_response_time = round(avg_row["avg_time"] or 0, 1)

    # By priority
    priority_rows = conn.execute(
        "SELECT priority, COUNT(*) as c FROM incidents GROUP BY priority"
    ).fetchall()
    by_priority = {row["priority"]: row["c"] for row in priority_rows}

    # By severity tier
    tier_rows = conn.execute(
        "SELECT severity_tier, COUNT(*) as c FROM incidents GROUP BY severity_tier"
    ).fetchall()
    by_tier = {row["severity_tier"]: row["c"] for row in tier_rows}

    # Recent trend (last 7 days)
    trend_rows = conn.execute("""
        SELECT DATE(created_at) as day, COUNT(*) as c
        FROM incidents
        WHERE created_at >= datetime('now', '-7 days')
        GROUP BY DATE(created_at)
        ORDER BY day
    """).fetchall()
    daily_trend = [{"date": row["day"], "count": row["c"]} for row in trend_rows]

    conn.close()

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


# Initialize on import
init_db()
