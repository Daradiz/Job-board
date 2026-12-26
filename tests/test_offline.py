"""Offline test: fake feeds in, check the filters, scam screen, closed detection and page output."""
import json, os, shutil, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
now = datetime.now(timezone.utc)
iso = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
fx = tempfile.mkdtemp()
w = lambda n, o: open(os.path.join(fx, n + ".json"), "w").write(json.dumps(o))
w("remotive_qa", {"jobs": [
 {"id": 1, "url": "https://remotive.com/1", "title": "QA Tester", "company_name": "Acme", "candidate_required_location": "Worldwide", "publication_date": iso(now - timedelta(days=1)), "description": "<p>Manual testing, test cases, Postman and Jira.</p>", "tags": []},
 {"id": 2, "url": "https://remotive.com/2", "title": "Senior QA Engineer", "company_name": "Acme", "candidate_required_location": "Worldwide", "publication_date": iso(now), "description": "x"},
 {"id": 3, "url": "https://remotive.com/3", "title": "QA Analyst", "company_name": "UsCo", "candidate_required_location": "USA Only", "publication_date": iso(now), "description": "x"},
 {"id": 4, "url": "https://remotive.com/4", "title": "Customer Support Agent", "company_name": "OldCo", "candidate_required_location": "Worldwide", "publication_date": iso(now - timedelta(days=30)), "description": "x"},
 {"id": 5, "url": "https://remotive.com/5", "title": "QA tester work from home", "company_name": "ShadyCo", "candidate_required_location": "Worldwide", "publication_date": iso(now), "description": "Contact us on Telegram. Pay a small registration fee."}]})
w("remoteok", [{"legal": "attribution"}, {"id": 9, "position": "Customer Success Associate", "company": "Beta", "location": "Worldwide", "date": iso(now - timedelta(days=1)), "url": "https://remoteok.com/9", "description": "onboarding and CRM", "tags": ["saas"]}])
gh = {"jobs": [
 {"id": 11, "title": "Customer Care Associate", "location": {"name": "Remote - EMEA"}, "absolute_url": "https://boards.greenhouse.io/remotecom/jobs/11", "first_published": iso(now - timedelta(days=1))},
 {"id": 12, "title": "Implementation Consultant", "location": {"name": "Remote - Canada"}, "absolute_url": "https://boards.greenhouse.io/remotecom/jobs/12", "first_published": iso(now)}]}
w("greenhouse_remotecom", gh)

def run():
    env = dict(os.environ, JOBKIT_FIXTURES=fx)
    p = subprocess.run([sys.executable, os.path.join(ROOT, "fetch_jobs.py")], env=env, capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.load(open(os.path.join(ROOT, "docs", "jobs.json")))

seen = os.path.join(ROOT, "data", "seen.json")
if os.path.exists(seen): os.remove(seen)
out = run()
titles = {j["title"] for j in out["jobs"]}
assert "QA Tester" in titles and "Customer Success Associate" in titles and "Customer Care Associate" in titles, titles
assert "Senior QA Engineer" not in titles and "QA Analyst" not in titles and "Customer Support Agent" not in titles
assert not any("Shady" in j["company"] for j in out["jobs"]) and out["stats"]["scams"], out["stats"]
assert "Implementation Consultant" not in titles  # Canada only
emp = [j for j in out["jobs"] if j["title"] == "Customer Care Associate"][0]
assert emp["src_kind"] == "employer" and emp["elig"] == "yes"
assert [j for j in out["jobs"] if j["title"] == "QA Tester"][0]["match"] > 30
# second run: the employer removes the Customer Care Associate listing -> closed
gh["jobs"] = gh["jobs"][1:]; w("greenhouse_remotecom", gh)
out = run()
assert emp["id"] in out["closed_ids"], out["closed"]
assert "Customer Care Associate" not in {j["title"] for j in out["jobs"]}
html = open(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8").read()
assert "/*DATA*/null" not in html and "QA Tester" in html
shutil.rmtree(fx)
print("all offline checks passed")
