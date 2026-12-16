import re
from urllib.parse import quote_plus
import httpx

BLOCKED_TERMS = (
    "withdraw", "withdrawal", "send money", "transfer funds",
    "my pin", "enter pin", "bank pin", "momo pin",
    "password", "passcode", "seed phrase", "private key",
    "fake gmail", "new gmail", "burner gmail", "alt gmail", "extra gmail",
    "fake whatsapp", "new whatsapp", "burner whatsapp", "virtual number"
)

def is_policy_safe(text: str) -> tuple[bool, str]:
    low = f" {(text or '').strip().lower()} "
    if any(k in low for k in (
        "withdraw", "withdrawal", "send money", "transfer funds",
        "my pin", "enter pin", "bank pin", "momo pin",
        "password", "passcode", "seed phrase", "private key"
    )):
        return False, "Better Me rule: never touches PIN, passwords, or money withdrawals."
    if any(k in low for k in (
        "fake gmail", "new gmail", "burner gmail", "alt gmail", "extra gmail",
        "fake whatsapp", "new whatsapp", "burner whatsapp", "virtual number"
    )):
        return False, "Better Me rule: never creates fake Gmail or WhatsApp accounts; uses only your one real account."
    return True, "Allowed under safety rules."

def parse_goal_brief(text: str, default_currency: str = "USD") -> dict:
    raw = (text or "").strip()
    low = raw.lower()

    amount = 0.0
    currency = default_currency.upper()
    m = re.search(
        r"(?:\$|usd|eur|gbp|rwf|ugx|kes)?\s*(\d+(?:,\d{3})*(?:\.\d+)?)\s*(usd|eur|gbp|rwf|ugx|kes|\$)?",
        raw,
        re.I,
    )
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

    timeframe = "open-ended"
    for tf in ("today", "tonight", "this week", "within a week", "this month", "in 48 hours", "in 24 hours"):
        if tf in low:
            timeframe = tf
            break

    mode = "goal_execution"
    if any(w in low for w in ("business", "startup", "store", "agency", "brand", "service", "product", "sell", "launch")):
        mode = "build_business"
    elif amount > 0 or any(w in low for w in ("make", "earn", "money", "income", "revenue", "cash", "pay")):
        mode = "earn_target"

    # Extract dynamic topic terms directly from the user's prompt instead of a fixed tag list
    stop = {
        "make", "earn", "get", "do", "the", "a", "an", "this", "that", "for", "to",
        "and", "or", "with", "from", "my", "me", "it", "is", "are", "be", "can",
        "you", "should", "want", "need", "week", "month", "day", "today", "money",
        "usd", "eur", "gbp", "rwf", "ugx", "kes", "business", "online", "build"
    }
    tokens = [w for w in re.findall(r"[a-z0-9]+", low) if len(w) > 2 and w not in stop and not w.isdigit()]
    focus_query = " ".join(tokens[:6]).strip() or raw

    return {
        "goal": raw,
        "mode": mode,
        "target_amount": amount,
        "currency": currency,
        "timeframe": timeframe,
        "focus_query": focus_query,
    }

def explore_open_web(brief: dict, limit: int = 6) -> list[dict]:
    """
    Open-ended web exploration driven by the actual goal text (no hardcoded job/industry list).
    """
    q = brief["focus_query"] if brief["mode"] == "build_business" else f"{brief['focus_query']} {brief['timeframe']}".strip()
    findings: list[dict] = []
    seen: set[str] = set()
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) BetterMeGoalEngine/2.0"}

    try:
        url = f"https://html.duckduckgo.com/html/?q={quote_plus(q)}"
        with httpx.Client(timeout=12.0, headers=headers, follow_redirects=True) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', resp.text, re.S):
                    href = re.sub(r"&amp;", "&", m.group(1)).strip()
                    title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                    blob = f"{title} {href}".lower()
                    if not title or not href or href in seen:
                        continue
                    if any(b in blob for b in BLOCKED_TERMS):
                        continue
                    seen.add(href)
                    findings.append({
                        "title": title[:200],
                        "url": href[:500],
                        "angle": f"Explored dynamically for: {brief['goal']}",
                    })
                    if len(findings) >= limit:
                        break
    except Exception:
        pass

    if not findings:
        findings.append({
            "title": f"Open exploration thread: {brief['goal']}",
            "url": f"https://html.duckduckgo.com/html/?q={quote_plus(q)}",
            "angle": "Initial research angle generated from your goal; will adapt as experiments run.",
        })

    return findings[:limit]

def discover_requirements(brief: dict, findings: list[dict]) -> list[str]:
    """
    Dynamically derives what Better Me needs from the boss based on the specific goal and findings,
    without using a canned static checklist.
    """
    questions: list[str] = []
    low = brief["goal"].lower()

    if brief["mode"] == "build_business":
        questions.append(
            f"For '{brief['goal']}', what specific offer, customer type, or starting budget do you want me to center on first?"
        )
        if any(k in low for k in ("shop", "store", "sell", "product", "payment", "pay")):
            questions.append(
                "Which existing payment or storefront channel on your real account are you ready to connect for receiving payments?"
            )
    elif brief["target_amount"] > 0:
        amt_str = f"{brief['target_amount']:g} {brief['currency']}"
        questions.append(
            f"To pursue {amt_str} ({brief['timeframe']}), which skills, tools, or platforms on your real account am I authorized to use while I test approaches?"
        )
        questions.append(
            "Do you have any preferred starting angle from the research findings I just pulled, or should I test multiple directions and report results?"
        )
    else:
        questions.append(
            f"What is the concrete success target and what resources or permissions from your real account does '{brief['goal']}' need from you?"
        )

    if findings and len(questions) < 3:
        questions.append(
            f"I found {len(findings)} initial research leads—should I pursue the top angle first or try different approaches in parallel?"
        )

    return questions[:3]
