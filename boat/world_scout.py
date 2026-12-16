import re
from urllib.parse import quote_plus
import httpx

BLOCKED_TERMS = (
    "withdraw", "withdrawal", "send money", "transfer funds",
    "my pin", "enter pin", "bank pin", "momo pin",
    "password", "passcode", "seed phrase", "private key",
    "fake gmail", "new gmail", "burner gmail", "alt gmail",
    "fake whatsapp", "new whatsapp", "burner whatsapp", "virtual number"
)

def _is_safe_lead(text: str) -> bool:
    low = f" {(text or '').lower()} "
    return not any(b in low for b in BLOCKED_TERMS)

def search_worldwide_opportunities(goal_text: str, target_amount: float = 0.0, currency: str = "USD", limit: int = 8) -> list[dict]:
    query = f"{goal_text} remote freelance contract paid".strip()
    leads: list[dict] = []
    seen: set[str] = set()

    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) BetterMeBot/1.0"
    }

    # 1. RemoteOK public JSON feed (worldwide remote jobs/gigs)
    try:
        with httpx.Client(timeout=12.0, headers=headers, follow_redirects=True) as client:
            resp = client.get("https://remoteok.com/api")
            if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("application/json"):
                data = resp.json()
                keywords = [w for w in re.findall(r"[a-z0-9]+", goal_text.lower()) if len(w) > 2]
                for item in data[1:40] if isinstance(data, list) else []:
                    title = str(item.get("position") or "").strip()
                    company = str(item.get("company") or "").strip()
                    url = str(item.get("url") or "").strip()
                    tags = " ".join(item.get("tags") or [])
                    blob = f"{title} {company} {tags}"
                    if not title or not url or url in seen or not _is_safe_lead(blob):
                        continue
                    if not keywords or any(k in blob.lower() for k in keywords) or any(t in blob.lower() for t in ("python", "ai", "bot", "data", "writing", "design", "support")):
                        seen.add(url)
                        leads.append({
                            "source": "remoteok_worldwide",
                            "title": f"{title} ({company})" if company else title,
                            "url": url,
                            "target_amount": target_amount,
                            "currency": currency,
                            "notes": f"Worldwide remote lead matching '{goal_text}'"
                        })
                        if len(leads) >= limit:
                            break
    except Exception:
        pass

    # 2. DuckDuckGo HTML fallback for worldwide queries
    if len(leads) < limit:
        try:
            url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
            with httpx.Client(timeout=12.0, headers=headers, follow_redirects=True) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    for m in re.finditer(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', resp.text, re.S):
                        href = re.sub(r"&amp;", "&", m.group(1)).strip()
                        title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                        if not title or not href or href in seen or not _is_safe_lead(title):
                            continue
                        seen.add(href)
                        leads.append({
                            "source": "web_worldwide",
                            "title": title[:200],
                            "url": href[:500],
                            "target_amount": target_amount,
                            "currency": currency,
                            "notes": f"Worldwide search result for '{goal_text}'"
                        })
                        if len(leads) >= limit:
                            break
        except Exception:
            pass

    if not leads:
        leads.append({
            "source": "search_plan",
            "title": f"Worldwide opportunity scan: {goal_text or 'online work'}",
            "url": f"https://html.duckduckgo.com/html/?q={quote_plus(query)}",
            "target_amount": target_amount,
            "currency": currency,
            "notes": "Queued worldwide search target; live external feed had no immediate match."
        })

    return leads[:limit]
