import os, re, sqlite3, time

BLOCKED_MONEY_PIN_PASS = (
    "withdraw", "withdrawal", "send money", "transfer funds",
    "my pin", "enter pin", "bank pin", "momo pin",
    "password", "passcode", "seed phrase", "private key"
)
BLOCKED_FAKE_ACCOUNTS = (
    "fake gmail", "new gmail", "burner gmail", "alt gmail", "extra gmail",
    "fake whatsapp", "new whatsapp", "burner whatsapp", "virtual number"
)

def parse_money_goal(text: str, default_currency: str = "USD"):
    raw = text or ""
    m = re.search(r"(?:\$|usd|eur|gbp|rwf|ugx|kes)?\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(usd|eur|gbp|rwf|ugx|kes|\$)?", raw, re.I)
    amount = 0.0
    currency = default_currency.upper()
    if m:
        try:
            amount = float(m.group(1).replace(",", ""))
        except ValueError:
            amount = 0.0
        sym = (m.group(2) or "").strip()
        if sym == "$":
            currency = "USD"
        elif sym:
            currency = sym.upper()
    return amount, currency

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
            CREATE TABLE IF NOT EXISTS income_goals(
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              command_text TEXT NOT NULL,
              target_amount REAL NOT NULL,
              currency TEXT NOT NULL,
              worldwide INTEGER NOT NULL DEFAULT 1,
              status TEXT NOT NULL DEFAULT 'active',
              created_at REAL NOT NULL
            )
        """)
        self.conn.commit()

    def evaluate_request(self, text: str):
        low = f" {(text or '').strip().lower()} "
        if any(k in low for k in BLOCKED_MONEY_PIN_PASS):
            return {
                "allowed": False,
                "requires_approval": False,
                "reason": "Better Me rule: never touches PIN, passwords, or money withdrawals."
            }
        if any(k in low for k in BLOCKED_FAKE_ACCOUNTS):
            return {
                "allowed": False,
                "requires_approval": False,
                "reason": "Better Me rule: never creates fake Gmail or WhatsApp accounts; uses only your one real account."
            }
        return {
            "allowed": True,
            "requires_approval": True,
            "reason": "Allowed under safety rules; requires boss approval before accepting or executing."
        }

    def set_income_goal(self, command_text: str, target_amount: float, currency: str = "USD", worldwide: bool = True) -> int:
        now = time.time()
        cur = self.conn.execute(
            "INSERT INTO income_goals(command_text, target_amount, currency, worldwide, status, created_at) VALUES(?,?,?,?, 'active', ?)",
            (command_text[:400], float(target_amount), currency.upper()[:8], 1 if worldwide else 0, now)
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def active_goal(self):
        row = self.conn.execute("SELECT * FROM income_goals ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    def queue_approval(self, title: str, details: str = "", kind: str = "job") -> int:
        now = time.time()
        cur = self.conn.execute(
            "INSERT INTO approvals(title, details, kind, status, created_at) VALUES(?,?,?,'pending',?)",
            (title[:300], details[:2000], kind, now)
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
            (status, time.time(), int(approval_id))
        )
        self.conn.commit()
        row = self.conn.execute("SELECT * FROM approvals WHERE id=?", (int(approval_id),)).fetchone()
        return dict(row) if row else {"id": approval_id, "status": status}

    def status_summary(self):
        pending = self.conn.execute("SELECT COUNT(*) FROM approvals WHERE status='pending'").fetchone()[0]
        accepted = self.conn.execute("SELECT COUNT(*) FROM approvals WHERE status='accepted'").fetchone()[0]
        goal = self.active_goal()
        return {
            "employee": "Better Me",
            "role": "24-hour digital employee",
            "worldwide_search_enabled": True,
            "real_account_only": True,
            "no_fake_gmail_whatsapp": True,
            "no_pin_password_withdrawal": True,
            "asks_before_accepting_job": True,
            "active_income_goal": goal,
            "pending_jobs": pending,
            "accepted_jobs": accepted,
        }
