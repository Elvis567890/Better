import os, sqlite3, time
from .goal_engine import is_policy_safe

class BetterMe:
    def __init__(self, db_path=None):
        self.db_path = db_path or os.environ.get("BOAT_DB", "boat.db")
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS approvals(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              title TEXT NOT NULL,
              details TEXT DEFAULT '',
              kind TEXT DEFAULT 'job',
              status TEXT DEFAULT 'pending',
              created_at REAL NOT NULL,
              decided_at REAL
            )
        """)
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS goal_runs(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              goal_text TEXT NOT NULL,
              mode TEXT NOT NULL,
              target_amount REAL NOT NULL DEFAULT 0,
              currency TEXT NOT NULL DEFAULT 'USD',
              timeframe TEXT NOT NULL DEFAULT 'open-ended',
              questions_json TEXT NOT NULL DEFAULT '[]',
              findings_json TEXT NOT NULL DEFAULT '[]',
              status TEXT NOT NULL DEFAULT 'exploring',
              created_at REAL NOT NULL
            )
        """)
        self.conn.commit()

    def evaluate_request(self, text: str):
        allowed, reason = is_policy_safe(text)
        if not allowed:
            return {
                "allowed": False,
                "requires_approval": False,
                "reason": reason,
            }
        return {
            "allowed": True,
            "requires_approval": True,
            "reason": "Allowed under safety rules; requires your approval before taking action.",
        }

    def record_goal_run(
        self,
        goal_text: str,
        mode: str,
        target_amount: float,
        currency: str,
        timeframe: str,
        questions_json: str,
        findings_json: str,
    ) -> int:
        now = time.time()
        cur = self.conn.execute(
            """
            INSERT INTO goal_runs(
              goal_text, mode, target_amount, currency, timeframe,
              questions_json, findings_json, status, created_at
            ) VALUES(?,?,?,?,?,?,?,'exploring',?)
            """,
            (goal_text[:500], mode, float(target_amount), currency[:8], timeframe[:64], questions_json, findings_json, now),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def latest_goal_run(self):
        row = self.conn.execute("SELECT * FROM goal_runs ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    def queue_approval(self, title: str, details: str = "", kind: str = "goal_action") -> int:
        now = time.time()
        cur = self.conn.execute(
            "INSERT INTO approvals(title, details, kind, status, created_at) VALUES(?,?,?,'pending',?)",
            (title[:300], details[:2000], kind, now),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_approvals(self, status: str = None):
        if status:
            rows = self.conn.execute(
                "SELECT * FROM approvals WHERE status=? ORDER BY id DESC", (status,)
            ).fetchall()
        else:
            rows = self.conn.execute("SELECT * FROM approvals ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    def decide_approval(self, approval_id: int, accept: bool):
        status = "accepted" if accept else "declined"
        self.conn.execute(
            "UPDATE approvals SET status=?, decided_at=? WHERE id=?",
            (status, time.time(), int(approval_id)),
        )
        self.conn.commit()
        row = self.conn.execute("SELECT * FROM approvals WHERE id=?", (int(approval_id),)).fetchone()
        return dict(row) if row else {"id": approval_id, "status": status}

    def status_summary(self):
        pending = self.conn.execute("SELECT COUNT(*) FROM approvals WHERE status='pending'").fetchone()[0]
        accepted = self.conn.execute("SELECT COUNT(*) FROM approvals WHERE status='accepted'").fetchone()[0]
        latest = self.latest_goal_run()
        return {
            "employee": "Better Me",
            "role": "24-hour goal-driven digital employee",
            "mode": "dynamic_goal_and_experimentation",
            "real_account_only": True,
            "no_fake_gmail_whatsapp": True,
            "no_pin_password_withdrawal": True,
            "asks_before_accepting_job": True,
            "latest_goal": latest,
            "pending_jobs": pending,
            "accepted_jobs": accepted,
        }
