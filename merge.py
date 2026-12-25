"""Zlúči releases.atom všetkých repozitárov s hviezdičkou do site/feed.xml."""
import json, os, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

USER = os.environ["GH_USER"]
TOKEN = os.environ.get("GH_TOKEN")
LIMIT = 100  # počet položiek v zlúčenom kanáli
NS = "http://www.w3.org/2005/Atom"
ET.register_namespace("", NS)

def get(url, token=None):
    headers = {"User-Agent": "stars-feed"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read()

repos, page = [], 1
while True:
    data = json.loads(get(f"https://api.github.com/users/{USER}/starred?per_page=100&page={page}", TOKEN))
    if not data:
        break
    repos += data
    page += 1

entries, failed = [], 0
for repo in repos:
    name = repo["full_name"]
    try:
        root = ET.fromstring(get(repo["html_url"] + "/releases.atom"))
    except Exception as e:
        failed += 1
        print(f"Preskakujem {name}: {e}")
        continue
    for entry in root.findall(f"{{{NS}}}entry"):
        title = entry.find(f"{{{NS}}}title")
        title.text = f"{name}: {title.text or ''}"
        entries.append(entry)

# Pri výpadku nezverejni prázdny kanál, ostane predošlá verzia.
if not repos or failed > len(repos) / 2:
    raise SystemExit("Príliš veľa chýb, kanál neaktualizujem.")

entries.sort(key=lambda e: e.findtext(f"{{{NS}}}updated", ""), reverse=True)

feed = ET.Element(f"{{{NS}}}feed")
ET.SubElement(feed, f"{{{NS}}}title").text = "GitHub releases"
ET.SubElement(feed, f"{{{NS}}}id").text = f"urn:stars-feed:{USER}"
ET.SubElement(feed, f"{{{NS}}}updated").text = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
feed.extend(entries[:LIMIT])

os.makedirs("site", exist_ok=True)
ET.ElementTree(feed).write("site/feed.xml", encoding="utf-8", xml_declaration=True)
print(f"{len(repos)} repozitárov, {len(entries[:LIMIT])} položiek, {failed} chýb")
