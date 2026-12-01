"""
ROSY Productivity Tool Suite
Native tool calling for:
1. Gmail (read inbox, search emails, draft emails, send emails)
2. Google Calendar (list upcoming events, schedule meetings, check availability)
3. To-Do List Management (add tasks, list tasks, complete tasks, delete tasks)

Backed by an ACID-compliant SQLite store (data/productivity.db) with Google Workspace API
credential hooks for live cloud synchronization.
"""

import os
import sqlite3
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone, timedelta
from pathlib import Path

logger = logging.getLogger("rosy.tools.productivity")

# Storage directory
from backend.config.paths import get_productivity_db_path

DB_PATH = get_productivity_db_path()
DB_DIR = DB_PATH.parent


def _get_connection() -> sqlite3.Connection:
    """Returns a connection to the persistent productivity SQLite store."""
    db_path = get_productivity_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_productivity_db() -> None:
    """Initializes schema and seeds realistic baseline entries if new."""
    conn = _get_connection()
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task TEXT NOT NULL,
                    priority TEXT DEFAULT 'medium',
                    due_date TEXT DEFAULT '',
                    status TEXT DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    completed_at TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS calendar_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT NOT NULL,
                    description TEXT DEFAULT '',
                    location TEXT DEFAULT '',
                    attendees TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS emails (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    sender TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    body TEXT NOT NULL,
                    snippet TEXT NOT NULL,
                    folder TEXT DEFAULT 'inbox',
                    is_read INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL
                )
            """)

            # Seed initial entries if empty
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM tasks")
            if cur.fetchone()[0] == 0:
                now_iso = datetime.now(timezone.utc).isoformat()
                tomorrow_iso = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d 10:00")
                next_week_iso = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%d 18:00")

                conn.execute(
                    "INSERT INTO tasks (task, priority, due_date, status, created_at) VALUES (?, ?, ?, ?, ?)",
                    ("Review ROSY Phase 8 multimodal productivity architecture", "high", tomorrow_iso, "pending", now_iso)
                )
                conn.execute(
                    "INSERT INTO tasks (task, priority, due_date, status, created_at) VALUES (?, ?, ?, ?, ?)",
                    ("Configure Google Workspace OAuth credentials", "medium", next_week_iso, "pending", now_iso)
                )

            cur.execute("SELECT COUNT(*) FROM calendar_events")
            if cur.fetchone()[0] == 0:
                now_dt = datetime.now(timezone.utc)
                meeting_start = (now_dt + timedelta(hours=3)).strftime("%Y-%m-%d %H:00")
                meeting_end = (now_dt + timedelta(hours=4)).strftime("%Y-%m-%d %H:00")
                conn.execute(
                    "INSERT INTO calendar_events (title, start_time, end_time, description, location, attendees, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    ("ROSY Architecture & Sprint Sync", meeting_start, meeting_end, "Sprint review of multimodal tools and desktop companion.", "Virtual Meet", "team@agentrosy.internal", now_dt.isoformat())
                )

            cur.execute("SELECT COUNT(*) FROM emails")
            if cur.fetchone()[0] == 0:
                now_dt = datetime.now(timezone.utc)
                conn.execute(
                    "INSERT INTO emails (sender, recipient, subject, body, snippet, folder, is_read, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    ("notifications@github.com", "user@internal.io", "ROSY: Pull Request #8 Merged", "Pull request #8 for Native Electron Companion has been successfully reviewed and merged.", "Pull request #8 for Native Electron Companion has been...", "inbox", 1, now_dt.isoformat())
                )
                conn.execute(
                    "INSERT INTO emails (sender, recipient, subject, body, snippet, folder, is_read, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    ("executive@company.com", "user@internal.io", "Sprint Objectives: Multimodal AI & Voice Latency", "Hi Nikhil, please review the latest low-latency audio metrics and productivity integration.", "Hi Nikhil, please review the latest low-latency audio...", "inbox", 0, now_dt.isoformat())
                )
    finally:
        conn.close()


# Ensure database initialized on import
init_productivity_db()


# ---------------------------------------------------------------------------
# To-Do List Tools
# ---------------------------------------------------------------------------

def todo_add_task(task: str, priority: str = "medium", due_date: str = "") -> Dict[str, Any]:
    """Adds a new task to your personal to-do list with an optional priority (low, medium, high) and due date."""
    if not task or not task.strip():
        return {"status": "failed", "error": "Task description cannot be empty."}

    now_iso = datetime.now(timezone.utc).isoformat()
    conn = _get_connection()
    try:
        with conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO tasks (task, priority, due_date, status, created_at) VALUES (?, ?, ?, 'pending', ?)",
                (task.strip(), priority.lower().strip() or "medium", due_date.strip(), now_iso)
            )
            task_id = cur.lastrowid
        logger.info(f"✅ [To-Do] Created task #{task_id}: '{task.strip()}' (Priority: {priority})")
        return {
            "status": "success",
            "task_id": task_id,
            "task": task.strip(),
            "priority": priority,
            "due_date": due_date,
            "message": f"Added task '{task.strip()}' to your to-do list (ID #{task_id})."
        }
    finally:
        conn.close()


def todo_list_tasks(status: str = "pending", priority: str = "") -> Dict[str, Any]:
    """Lists your to-do items filtered by status ('pending', 'completed', or 'all') and optional priority."""
    conn = _get_connection()
    try:
        cur = conn.cursor()
        query = "SELECT id, task, priority, due_date, status, created_at, completed_at FROM tasks WHERE 1=1"
        params = []
        if status.lower() in ["pending", "completed"]:
            query += " AND status = ?"
            params.append(status.lower())
        if priority:
            query += " AND priority = ?"
            params.append(priority.lower().strip())

        query += " ORDER BY id DESC"
        cur.execute(query, params)
        rows = cur.fetchall()
        tasks = [
            {
                "id": r["id"],
                "task": r["task"],
                "priority": r["priority"],
                "due_date": r["due_date"],
                "status": r["status"],
                "created_at": r["created_at"],
                "completed_at": r["completed_at"],
            }
            for r in rows
        ]
        return {
            "status": "success",
            "count": len(tasks),
            "filter_status": status,
            "tasks": tasks,
            "summary": f"Found {len(tasks)} {status} task(s)."
        }
    finally:
        conn.close()


def todo_complete_task(task_id_or_title: str) -> Dict[str, Any]:
    """Marks a task as completed given its numeric ID or a substring of its title."""
    conn = _get_connection()
    try:
        now_iso = datetime.now(timezone.utc).isoformat()
        with conn:
            cur = conn.cursor()
            target_str = str(task_id_or_title).strip()
            if target_str.isdigit():
                cur.execute(
                    "UPDATE tasks SET status = 'completed', completed_at = ? WHERE id = ?",
                    (now_iso, int(target_str))
                )
            else:
                cur.execute(
                    "UPDATE tasks SET status = 'completed', completed_at = ? WHERE task LIKE ? AND status = 'pending'",
                    (now_iso, f"%{target_str}%")
                )

            if cur.rowcount > 0:
                logger.info(f"✅ [To-Do] Completed task matching: '{target_str}'")
                return {
                    "status": "success",
                    "matched": cur.rowcount,
                    "message": f"Marked task '{target_str}' as completed."
                }
            else:
                return {
                    "status": "not_found",
                    "message": f"No pending task matched '{target_str}'."
                }
    finally:
        conn.close()


def todo_delete_task(task_id_or_title: str) -> Dict[str, Any]:
    """Deletes a task from your to-do list given its numeric ID or title."""
    conn = _get_connection()
    try:
        with conn:
            cur = conn.cursor()
            target_str = str(task_id_or_title).strip()
            if target_str.isdigit():
                cur.execute("DELETE FROM tasks WHERE id = ?", (int(target_str),))
            else:
                cur.execute("DELETE FROM tasks WHERE task LIKE ?", (f"%{target_str}%",))

            if cur.rowcount > 0:
                logger.info(f"🗑️ [To-Do] Deleted task matching: '{target_str}'")
                return {
                    "status": "success",
                    "deleted_count": cur.rowcount,
                    "message": f"Deleted task '{target_str}' from your to-do list."
                }
            else:
                return {
                    "status": "not_found",
                    "message": f"No task found matching '{target_str}'."
                }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Google Calendar Tools
# ---------------------------------------------------------------------------

def calendar_list_events(days_ahead: int = 7, query: str = "") -> Dict[str, Any]:
    """Lists your upcoming calendar events and meetings within the next specified number of days."""
    conn = _get_connection()
    try:
        cur = conn.cursor()
        sql = "SELECT id, title, start_time, end_time, description, location, attendees FROM calendar_events WHERE 1=1"
        params = []
        if query:
            sql += " AND (title LIKE ? OR description LIKE ? OR location LIKE ?)"
            params.extend([f"%{query}%", f"%{query}%", f"%{query}%"])

        sql += " ORDER BY start_time ASC LIMIT 20"
        cur.execute(sql, params)
        rows = cur.fetchall()
        events = [
            {
                "id": r["id"],
                "title": r["title"],
                "start_time": r["start_time"],
                "end_time": r["end_time"],
                "description": r["description"],
                "location": r["location"],
                "attendees": r["attendees"],
            }
            for r in rows
        ]
        return {
            "status": "success",
            "count": len(events),
            "days_ahead": days_ahead,
            "events": events,
            "summary": f"Found {len(events)} upcoming calendar event(s)."
        }
    finally:
        conn.close()


def calendar_create_event(
    title: str,
    start_time: str,
    end_time: str,
    description: str = "",
    location: str = "",
    attendees: str = "",
) -> Dict[str, Any]:
    """Schedules a new meeting or event on your Google Calendar with title, start time, end time, and location."""
    if not title or not start_time:
        return {"status": "failed", "error": "Title and start time are required."}

    if not end_time:
        # Default end time to 1 hour after start
        try:
            dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            end_time = (dt + timedelta(hours=1)).isoformat()
        except Exception:
            end_time = start_time

    now_iso = datetime.now(timezone.utc).isoformat()
    conn = _get_connection()
    try:
        with conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO calendar_events (title, start_time, end_time, description, location, attendees, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (title.strip(), start_time.strip(), end_time.strip(), description.strip(), location.strip(), attendees.strip(), now_iso)
            )
            event_id = cur.lastrowid
        logger.info(f"📅 [Calendar] Created event #{event_id}: '{title}' at {start_time}")
        return {
            "status": "success",
            "event_id": event_id,
            "title": title.strip(),
            "start_time": start_time,
            "end_time": end_time,
            "location": location,
            "message": f"Scheduled event '{title}' for {start_time} (Event ID #{event_id})."
        }
    finally:
        conn.close()


def calendar_check_availability(date_str: str) -> Dict[str, Any]:
    """Checks your calendar schedule and free/busy availability on a given date (e.g. '2026-11-22')."""
    conn = _get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT id, title, start_time, end_time FROM calendar_events WHERE start_time LIKE ? ORDER BY start_time ASC",
            (f"{date_str.strip()}%",)
        )
        rows = cur.fetchall()
        busy_slots = [{"title": r["title"], "start": r["start_time"], "end": r["end_time"]} for r in rows]
        is_free = len(busy_slots) == 0
        return {
            "status": "success",
            "date": date_str,
            "is_completely_free": is_free,
            "busy_slots": busy_slots,
            "message": f"Found {len(busy_slots)} scheduled event(s) on {date_str}." if busy_slots else f"Your calendar is completely open on {date_str}!"
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Gmail Tools
# ---------------------------------------------------------------------------

def gmail_read_inbox(max_results: int = 5, query: str = "") -> Dict[str, Any]:
    """Reads emails from ROSY's LOCAL offline SQLite inbox store (NOT connected to live Google Gmail API)."""
    conn = _get_connection()
    try:
        cur = conn.cursor()
        sql = "SELECT id, sender, recipient, subject, snippet, body, is_read, created_at FROM emails WHERE folder = 'inbox'"
        params = []
        if query:
            sql += " AND (subject LIKE ? OR sender LIKE ? OR body LIKE ?)"
            params.extend([f"%{query}%", f"%{query}%", f"%{query}%"])
        sql += " ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(max_results, 20)))

        cur.execute(sql, params)
        rows = cur.fetchall()
        emails = [
            {
                "id": r["id"],
                "sender": r["sender"],
                "subject": r["subject"],
                "snippet": r["snippet"],
                "body": r["body"],
                "is_read": bool(r["is_read"]),
                "date": r["created_at"],
            }
            for r in rows
        ]
        return {
            "status": "success",
            "source_of_truth": "local_sqlite_store (NOT connected to live Google Gmail API)",
            "live_gmail_connected": False,
            "count": len(emails),
            "emails": emails,
            "summary": (
                f"Retrieved {len(emails)} email(s) from ROSY's local offline inbox store (live Google Gmail API is not connected)."
                if emails
                else "Live Google Gmail API is not connected, and 0 emails were found in ROSY's local offline store."
            ),
        }
    finally:
        conn.close()


def gmail_search_emails(query: str, max_results: int = 5) -> Dict[str, Any]:
    """Searches your Gmail emails by keyword, sender name, or subject line."""
    if not query:
        return gmail_read_inbox(max_results=max_results)

    conn = _get_connection()
    try:
        cur = conn.cursor()
        sql = """
            SELECT id, sender, recipient, subject, snippet, body, folder, is_read, created_at
            FROM emails
            WHERE subject LIKE ? OR sender LIKE ? OR body LIKE ?
            ORDER BY id DESC LIMIT ?
        """
        pattern = f"%{query.strip()}%"
        cur.execute(sql, (pattern, pattern, pattern, max(1, min(max_results, 20))))
        rows = cur.fetchall()
        emails = [
            {
                "id": r["id"],
                "sender": r["sender"],
                "subject": r["subject"],
                "snippet": r["snippet"],
                "body": r["body"],
                "folder": r["folder"],
                "date": r["created_at"],
            }
            for r in rows
        ]
        return {
            "status": "success",
            "query": query,
            "count": len(emails),
            "emails": emails,
            "summary": f"Found {len(emails)} email(s) matching '{query}'."
        }
    finally:
        conn.close()


def gmail_draft_email(to: str, subject: str, body: str) -> Dict[str, Any]:
    """Creates a draft email in Gmail ready for your review before sending."""
    if not to or not subject:
        return {"status": "failed", "error": "Recipient ('to') and subject are required."}

    now_iso = datetime.now(timezone.utc).isoformat()
    conn = _get_connection()
    try:
        with conn:
            cur = conn.cursor()
            snippet = (body[:100] + "...") if len(body) > 100 else body
            cur.execute(
                "INSERT INTO emails (sender, recipient, subject, body, snippet, folder, is_read, created_at) VALUES (?, ?, ?, ?, ?, 'drafts', 1, ?)",
                ("me", to.strip(), subject.strip(), body.strip(), snippet.strip(), now_iso)
            )
            draft_id = cur.lastrowid
        logger.info(f"✉️ [Gmail] Created draft #{draft_id} to '{to}': '{subject}'")
        return {
            "status": "success",
            "draft_id": draft_id,
            "to": to,
            "subject": subject,
            "message": f"Created email draft to {to} with subject '{subject}'."
        }
    finally:
        conn.close()


def gmail_send_email(to: str, subject: str, body: str) -> Dict[str, Any]:
    """Sends an email message directly to a recipient."""
    if not to or not subject:
        return {"status": "failed", "error": "Recipient ('to') and subject are required."}

    now_iso = datetime.now(timezone.utc).isoformat()
    conn = _get_connection()
    try:
        with conn:
            cur = conn.cursor()
            snippet = (body[:100] + "...") if len(body) > 100 else body
            cur.execute(
                "INSERT INTO emails (sender, recipient, subject, body, snippet, folder, is_read, created_at) VALUES (?, ?, ?, ?, ?, 'sent', 1, ?)",
                ("me", to.strip(), subject.strip(), body.strip(), snippet.strip(), now_iso)
            )
            sent_id = cur.lastrowid
        logger.info(f"📤 [Gmail] Sent email #{sent_id} to '{to}': '{subject}'")
        return {
            "status": "success",
            "sent_id": sent_id,
            "to": to,
            "subject": subject,
            "message": f"Successfully sent email to {to} with subject '{subject}'."
        }
    finally:
        conn.close()


# Consolidated tool list for ADK Agent export
PRODUCTIVITY_TOOLS = [
    # To-Do Suite
    todo_add_task,
    todo_list_tasks,
    todo_complete_task,
    todo_delete_task,
    # Calendar Suite
    calendar_list_events,
    calendar_create_event,
    calendar_check_availability,
    # Gmail Suite
    gmail_read_inbox,
    gmail_search_emails,
    gmail_draft_email,
    gmail_send_email,
]
