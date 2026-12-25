"""Zlúči releases.atom všetkých repozitárov s hviezdičkou do site/rss.xml."""
import html, json, os, re, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import format_datetime

USER = os.environ["GH_USER"]
TOKEN = os.environ.get("GH_TOKEN")
LIMIT = 40  # počet položiek v zlúčenom kanáli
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

def text(e, tag):
    return e.findtext(f"{{{NS}}}{tag}", "")

def rfc822(value):
    return format_datetime(datetime.fromisoformat(value.replace("Z", "+00:00")))

feed = ET.Element("rss", version="2.0")
channel = ET.SubElement(feed, "channel")
ET.SubElement(channel, "title").text = "GitHub releases"
ET.SubElement(channel, "link").text = f"https://github.com/{USER}?tab=stars"
ET.SubElement(channel, "description").text = "Nové verzie repozitárov s hviezdičkou"
for e in entries[:LIMIT]:
    url = e.find(f"{{{NS}}}link").get("href")
    plain = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text(e, "content"))).split())
    item = ET.SubElement(channel, "item")
    ET.SubElement(item, "title").text = text(e, "title")
    ET.SubElement(item, "link").text = url
    ET.SubElement(item, "guid").text = url
    ET.SubElement(item, "pubDate").text = rfc822(text(e, "updated"))
    ET.SubElement(item, "description").text = plain[:300]

os.makedirs("site", exist_ok=True)
ET.ElementTree(feed).write("site/rss.xml", encoding="utf-8", xml_declaration=True)
print(f"{len(repos)} repozitárov, {len(entries[:LIMIT])} položiek, {failed} chýb")
