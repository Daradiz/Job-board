#!/usr/bin/env python3
"""Daily free remote-job board builder. No dependencies (Python 3.9+).

Reads config.json, pulls free public job feeds and employer hiring pages,
filters them to roles you can realistically get, drops anything that looks like
a scam, and writes docs/index.html (your board) plus docs/jobs.json.
"""
import hashlib, html, json, os, re, sys, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (compatible; PersonalJobBoard/1.0)"
FIX = os.environ.get("JOBKIT_FIXTURES")  # test mode: read saved files, not the network
NOW = datetime.now(timezone.utc)
ERRORS = []

KINDS = [
    ("QA", r"\b(qa|quality assurance|tester|testing|test engineer)\b"),
    ("Tech support", r"(technical support|support engineer|helpdesk|help desk|it support|support specialist|support agent|support associate|service desk)"),
    ("Customer success", r"(customer success|customer care|customer support|customer service|onboarding|client success)"),
    ("Implementation", r"(implementation|business analyst|\buat\b|solutions? consultant|product operations|integration specialist)"),
    ("Compliance", r"\b(kyc|aml|compliance|fraud|trust (and|&) safety)\b"),
]
NO = re.compile(
    r"(\b(us|u\.s\.|usa|united states|uk|u\.k\.|united kingdom|canada|eu|europe)\b[ ,/-]*(only|residents?|citizens?|based candidates)"
    r"|(must|should|need to) (be|reside|live|work) (located |based )?(in|from|within) (the )?(us|u\.s\.|united states|uk|united kingdom|canada|eu|european union)\b"
    r"|authori[sz]ed to work in (the )?(us|u\.s\.|united states|uk|canada|eu)\b"
    r"|right to work in (the )?(uk|eu)\b|us time ?zones? only|must be a (us|uk|canadian) (citizen|resident))", re.I)
SCAM = [
    (r"telegram|whats ?app|signal app", "asks you to chat on a messaging app"),
    (r"(registration|training|application|processing|equipment|starter kit) fee|pay (a |an )?(deposit|fee)|(buy|purchase) (your own )?(equipment|laptop)|send (money|funds)|check deposit|wire transfer", "asks for money"),
    (r"gift ?cards?|crypto ?(wallet|currency)? payment", "unusual payment method"),
    (r"\b[\w.+-]+@(gmail|yahoo|outlook|hotmail|aol)\.com\b", "personal email address"),
    (r"no experience (needed|required).{0,80}\$\s?\d{3,}|earn \$?\d{3,} (per|a) (day|hour)", "too good to be true"),
]
TAG = re.compile(r"<[^>]+>")


def load(path, default):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def fetch(name, url, kind="json"):
    """Return parsed JSON (or raw XML text). Never raises; problems go to ERRORS."""
    try:
        if FIX:
            with open(os.path.join(FIX, name + (".json" if kind == "json" else ".xml")), encoding="utf-8") as f:
                raw = f.read()
        else:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, application/xml, */*"})
            with urllib.request.urlopen(req, timeout=30) as r:
                raw = r.read().decode("utf-8", "replace")
        return json.loads(raw) if kind == "json" else raw
    except Exception as e:  # noqa: BLE001
        ERRORS.append(f"{name}: {type(e).__name__}: {e}")
        return None


def text(s):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", s or ""))).strip()


def to_dt(v):
    if v in (None, ""):
        return None
    try:
        if isinstance(v, (int, float)) or re.fullmatch(r"\d{9,13}", str(v)):
            n = float(v)
            return datetime.fromtimestamp(n / 1000 if n > 1e11 else n, timezone.utc)
        s = str(v).strip()
        try:
            return parsedate_to_datetime(s).astimezone(timezone.utc)
        except Exception:  # noqa: BLE001
            pass
        s = s.replace("Z", "+00:00")
        if re.match(r"\d{4}-\d\d-\d\d \d", s):
            s = s.replace(" ", "T", 1)
        d = datetime.fromisoformat(s)
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:  # noqa: BLE001
        return None


def job(source, kind, jid, title, company, location, url, posted, desc="", remote=True, tags=None, key=""):
    return {"id": hashlib.sha1(f"{source}:{jid}".encode()).hexdigest()[:12], "source": source, "src_kind": kind, "key": key,
            "title": text(title), "company": text(company), "location": text(location), "url": url or "",
            "posted": posted, "desc": text(desc)[:3000], "remote": bool(remote), "tags": tags or []}


# ---------- free public feeds ----------
def src_remotive(cfg):
    out = []
    for cat in cfg["sources"].get("remotive_categories") or [None]:
        name = f"remotive_{cat}" if cat else "remotive_all"
        url = f"https://remotive.com/api/remote-jobs?category={cat}&limit=100" if cat else "https://remotive.com/api/remote-jobs?limit=500"
        d = fetch(name, url) or {}
        for j in d.get("jobs", []):
            out.append(job("Remotive", "board", j["id"], j["title"], j["company_name"], j.get("candidate_required_location", ""),
                           j["url"], to_dt(j.get("publication_date")), j.get("description", ""), True, j.get("tags")))
    return out


def src_remoteok(cfg):
    out = []
    for j in fetch("remoteok", "https://remoteok.com/api") or []:
        if isinstance(j, dict) and "position" in j:
            out.append(job("Remote OK", "board", j.get("id"), j["position"], j.get("company", ""), j.get("location", ""),
                           j.get("url") or j.get("apply_url", ""), to_dt(j.get("date") or j.get("epoch")), j.get("description", ""), True, j.get("tags")))
    return out


def src_wwr(cfg):
    out = []
    for i, u in enumerate(cfg["sources"].get("wwr_feeds", [])):
        raw = fetch(f"wwr_{i}", u, "xml")
        if not raw:
            continue
        try:
            root = ET.fromstring(raw)
        except ET.ParseError as e:
            ERRORS.append(f"wwr_{i}: {e}")
            continue
        for it in root.iter("item"):
            company, _, t = (it.findtext("title") or "").partition(": ")
            if not t:
                company, t = "", company
            out.append(job("We Work Remotely", "board", it.findtext("guid") or it.findtext("link"), t, company, it.findtext("region") or "",
                           it.findtext("link"), to_dt(it.findtext("pubDate")), it.findtext("description") or ""))
    return out


def src_arbeitnow(cfg):
    out = []
    for j in (fetch("arbeitnow", "https://www.arbeitnow.com/api/job-board-api") or {}).get("data", []):
        loc = ("Remote, " if j.get("remote") else "") + j.get("location", "")
        out.append(job("Arbeitnow", "board", j["slug"], j["title"], j["company_name"], loc, j["url"], to_dt(j.get("created_at")),
                       j.get("description", ""), bool(j.get("remote")), j.get("tags")))
    return out


def src_jobicy(cfg):
    out = []
    for tag in cfg["sources"].get("jobicy_tags", []):
        d = fetch(f"jobicy_{tag}", f"https://jobicy.com/api/v2/remote-jobs?count=50&tag={urllib.parse.quote(tag)}") or {}
        for j in d.get("jobs", []):
            out.append(job("Jobicy", "board", j["id"], j["jobTitle"], j["companyName"], j.get("jobGeo", ""), j["url"],
                           to_dt(j.get("pubDate")), (j.get("jobExcerpt") or "") + " " + (j.get("jobDescription") or "")))
    return out


def src_himalayas(cfg):
    out = []
    for p in range(cfg["sources"].get("himalayas_pages", 3)):
        d = fetch(f"himalayas_{p}", f"https://himalayas.app/jobs/api?limit=20&offset={p * 20}") or {}
        for j in d.get("jobs", []):
            loc = ", ".join(j.get("locationRestrictions") or []) or "Worldwide"
            out.append(job("Himalayas", "board", j.get("guid") or j.get("applicationLink"), j["title"], j.get("companyName", ""), loc,
                           j.get("applicationLink") or j.get("guid", ""), to_dt(j.get("pubDate")), j.get("description") or j.get("excerpt", "")))
    return out


FEEDS = {"remotive": src_remotive, "remoteok": src_remoteok, "wwr": src_wwr, "arbeitnow": src_arbeitnow,
         "jobicy": src_jobicy, "himalayas": src_himalayas}


# ---------- employers' own hiring systems (most credible) ----------
def src_employers(cfg):
    out, ok = [], set()
    c = cfg.get("companies", {})
    for t in c.get("greenhouse", []):
        d = fetch(f"greenhouse_{t}", f"https://boards-api.greenhouse.io/v1/boards/{t}/jobs")
        if d is None:
            continue
        ok.add(f"greenhouse:{t}")
        for j in d.get("jobs", []):
            out.append(job("Greenhouse", "employer", j["id"], j["title"], t.title(), (j.get("location") or {}).get("name", ""),
                           j["absolute_url"], to_dt(j.get("first_published") or j.get("updated_at")), "", "remote" in (j.get("location") or {}).get("name", "").lower(), key=f"greenhouse:{t}"))
    for t in c.get("lever", []):
        d = fetch(f"lever_{t}", f"https://api.lever.co/v0/postings/{t}?mode=json")
        if not isinstance(d, list):
            continue
        ok.add(f"lever:{t}")
        for j in d:
            cats = j.get("categories") or {}
            loc = f'{cats.get("location", "")} {j.get("workplaceType", "")}'.strip()
            out.append(job("Lever", "employer", j["id"], j["text"], t.title(), loc, j["hostedUrl"], to_dt(j.get("createdAt")),
                           j.get("descriptionPlain", ""), "remote" in loc.lower(), key=f"lever:{t}"))
    for t in c.get("ashby", []):
        d = fetch(f"ashby_{t}", f"https://api.ashbyhq.com/posting-api/job-board/{t}")
        if d is None:
            continue
        ok.add(f"ashby:{t}")
        for j in d.get("jobs", []):
            loc = f'{j.get("location", "")} {"Remote" if j.get("isRemote") else ""}'.strip()
            out.append(job("Ashby", "employer", j["id"], j["title"], t.title(), loc, j.get("jobUrl") or j.get("applyUrl"), to_dt(j.get("publishedAt")),
                           j.get("descriptionPlain", ""), bool(j.get("isRemote")) or "remote" in loc.lower(), key=f"ashby:{t}"))
    for t in c.get("workable", []):
        d = fetch(f"workable_{t}", f"https://apply.workable.com/api/v1/widget/accounts/{t}")
        if d is None:
            continue
        ok.add(f"workable:{t}")
        for j in d.get("jobs", []):
            loc = ", ".join(x for x in (j.get("city"), j.get("state"), j.get("country")) if x)
            if j.get("telecommuting"):
                loc = ("Remote " + loc).strip()
            out.append(job("Workable", "employer", j["shortcode"], j["title"], d.get("name") or t.title(), loc,
                           j.get("url") or f"https://apply.workable.com/{t}/j/{j['shortcode']}/", to_dt(j.get("published_on") or j.get("created_at")),
                           j.get("description", ""), bool(j.get("telecommuting")), key=f"workable:{t}"))
    return out, ok


# ---------- filtering ----------
def kind_of(title):
    for name, pat in KINDS:
        if re.search(pat, title, re.I):
            return name
    return "Other"


def eligibility(j, cfg):
    loc = j["location"].lower()
    blob = j["desc"][:2500]
    pos = any(re.search(r"\b" + re.escape(t) + r"\b", loc) for t in cfg["eligible_terms"])
    neg = bool(NO.search(j["location"]) or NO.search(blob))
    parts = [p.strip() for p in re.split(r"[,/;|()\u2013-]| or | and ", loc) if p.strip() and p.strip() not in ("remote", "hybrid", "anywhere")]
    bad = bool(parts) and all(p in cfg["non_eligible_locations"] for p in parts)
    if (neg or bad) and not pos:
        return "no"
    return "yes" if pos and not neg else "check"


def scam_reason(j):
    blob = f'{j["title"]} {j["desc"]}'
    for pat, why in SCAM:
        if re.search(pat, blob, re.I):
            return why
    return None


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def main():
    cfg = load("config.json", {})
    seen = load("data/seen.json", {})
    today = NOW.strftime("%Y-%m-%d")
    raw = []
    for name, fn in FEEDS.items():
        if name in cfg["sources"].get("enabled", []):
            raw += fn(cfg)
    emp, ok_keys = src_employers(cfg)
    raw += emp
    employer_ids = {j["id"] for j in emp}
    inc = [re.compile(p, re.I) for p in cfg["titles_include"]]
    exc = [re.compile(p, re.I) for p in cfg["titles_exclude"]]
    blocked = {norm(c) for c in cfg.get("blocked_companies", [])}
    counts, kept, scams = {}, {}, []

    def drop(why):
        counts[why] = counts.get(why, 0) + 1

    for j in raw:
        if not j["remote"]:
            drop("not remote"); continue
        if not any(p.search(j["title"]) for p in inc):
            drop("not a role you want"); continue
        if any(p.search(j["title"]) for p in exc):
            drop("too senior or wrong field"); continue
        if norm(j["company"]) in blocked:
            drop("blocked company"); continue
        why = scam_reason(j)
        if why:
            drop("looks like a scam"); scams.append(f'{j["title"]} at {j["company"]} ({why})'); continue
        s = seen.get(j["id"])
        d = j["posted"] or (to_dt(s["first_seen"]) if s else NOW)
        age = max(0, (NOW - d).days)
        if age > cfg["max_age_days"]:
            drop("too old"); continue
        elig = eligibility(j, cfg)
        if elig == "no":
            drop("restricted to other countries"); continue
        blob = f'{j["title"]} {j["desc"]} {" ".join(j["tags"] or [])}'.lower()
        hits = [k for k in cfg["skills"] if re.search(r"(?<![a-z])" + re.escape(k.lower()) + r"(?![a-z])", blob)]
        j.update(age=age, kind=kind_of(j["title"]), elig=elig, hits=hits[:8], match=min(100, 30 + 10 * len(hits)),
                 excerpt=j["desc"][:360], posted=d.strftime("%Y-%m-%dT%H:%M:%SZ"))
        k = (norm(j["company"]), norm(j["title"]))
        if k not in kept or (j["src_kind"] == "employer" and kept[k]["src_kind"] != "employer"):
            kept[k] = j
    jobs = list(kept.values())
    yday = (NOW - timedelta(days=1)).strftime("%Y-%m-%d")
    for j in jobs:
        s = seen.setdefault(j["id"], {"first_seen": today})
        j["new"] = s["first_seen"] >= yday
    for jid, s in seen.items():  # employer listings that vanished are closed
        if jid not in employer_ids and s.get("key") in ok_keys and "closed_on" not in s:
            s["closed_on"] = today
    for j in raw:
        if j["id"] in seen and j["src_kind"] == "employer":
            seen[j["id"]].update(key=j["key"], last_seen=today, title=j["title"], company=j["company"], url=j["url"])
            seen[j["id"]].pop("closed_on", None)
    cutoff = (NOW - timedelta(days=45)).strftime("%Y-%m-%d")
    seen = {k: v for k, v in seen.items() if v.get("last_seen", v["first_seen"]) >= cutoff}
    closed = [{"id": k, "title": v.get("title"), "company": v.get("company"), "url": v.get("url"), "closed_on": v["closed_on"]}
              for k, v in seen.items() if "closed_on" in v and v["closed_on"] >= (NOW - timedelta(days=30)).strftime("%Y-%m-%d")]
    jobs.sort(key=lambda j: (-j["match"], j["age"]))
    for j in jobs:
        for f in ("desc", "remote", "key", "tags"):
            j.pop(f, None)
    out = {"generated": NOW.strftime("%Y-%m-%dT%H:%M:%SZ"), "jobs": jobs, "closed": closed, "closed_ids": [c["id"] for c in closed],
           "stats": {"fetched": len(raw), "kept": len(jobs), "dropped": counts, "scams": scams[:15]}, "errors": ERRORS,
           "profile": cfg["profile"], "skills": cfg["skills"], "max_age_days": cfg["max_age_days"]}
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "docs", "jobs.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    with open(os.path.join(ROOT, "template.html"), encoding="utf-8") as f:
        page = f.read().replace("/*DATA*/null", json.dumps(out, ensure_ascii=False).replace("</", "<\\/"))
    with open(os.path.join(ROOT, "docs", "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    fresh = [j for j in jobs if j["elig"] == "yes" and not seen[j["id"]].get("notified")]
    md = os.path.join(ROOT, "new_jobs.md")
    if fresh and not FIX:
        with open(md, "w", encoding="utf-8") as f:
            f.write(f"{len(fresh)} new remote jobs that look open to Nigeria.\n\n")
            for j in fresh[:25]:
                f.write(f'- **{j["title"]}**, {j["company"]} ({j["location"] or "remote"}), match {j["match"]}%, via {j["source"]}: {j["url"]}\n')
    elif os.path.exists(md):
        os.remove(md)
    topic = os.environ.get("NTFY_TOPIC")
    if topic and fresh and not FIX:
        try:
            body = "\n".join(f'{j["title"]} - {j["company"]}' for j in fresh[:5])
            req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode("utf-8"),
                                         headers={"Title": f"{len(fresh)} new remote jobs", "Click": os.environ.get("PAGES_URL", "https://ntfy.sh"), "Tags": "briefcase"})
            urllib.request.urlopen(req, timeout=20)
        except Exception as e:  # noqa: BLE001
            print("ntfy failed:", e)
    if not FIX:
        for j in fresh:
            seen[j["id"]]["notified"] = True
    with open(os.path.join(ROOT, "data", "seen.json"), "w", encoding="utf-8") as f:
        json.dump(seen, f, ensure_ascii=False, indent=1)
    print(f"fetched {len(raw)}, kept {len(jobs)} ({len(fresh)} new and likely open to you), closed {len(closed)}")
    for e in ERRORS:
        print("  problem:", e)
    return out


if __name__ == "__main__":
    main()
