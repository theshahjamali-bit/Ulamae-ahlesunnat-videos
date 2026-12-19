#!/usr/bin/env python3
"""Fetch videos of every channel in channels.json and write the data/*.json files.

Needs the environment variable YT_API_KEY (YouTube Data API v3 key).
Safe to run often: it only fetches new videos, backfills old ones a few pages per run,
and stops quietly when the daily API quota is used up.
Use `--init` to rebuild data/index.json without calling the API.
"""
import json, os, re, sys, urllib.error, urllib.parse, urllib.request, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
os.makedirs(os.path.join(DATA, "channels"), exist_ok=True)
KEY = os.environ.get("YT_API_KEY", "")
RESOLVE = int(os.environ.get("RESOLVE_PER_RUN", "60"))    # channel-name lookups per run (100 quota each)
BACKFILL = int(os.environ.get("BACKFILL_PAGES", "2"))      # old pages (50 videos each) per channel per run
LATEST = 400

# Topic name -> lowercase keywords found in the title. First match wins, so specific topics come first.
TOPICS = [
 ("Refuting deviant sects", ["radd", "refut", "wahabi", "deobandi", "qadiani", "rafzi", "fitna", "fitnah", "deviant", "gustakh", "رد ", "فتنہ", "فتنة"]),
 ("Nikah, Talaq & Family", ["nikah", "talaq", "divorce", "shadi", "marriage", "walidain", "family", "طلاق", "نکاح", "نكاح"]),
 ("Hajj, Umrah & Qurbani", ["hajj", "umrah", "qurbani", "zil hajj", "حج", "عمرہ", "قربانی"]),
 ("Roza & Ramadan", ["roza", "rozay", "ramadan", "ramzan", "taraweeh", "روزہ", "رمضان"]),
 ("Namaz", ["namaz", "salah", "salat", "azan", "jamaat", "نماز", "الصلاة", "اذان"]),
 ("Taharat", ["taharat", "wudu", "wazu", "ghusl", "najasat", "طہارت", "وضو"]),
 ("Business & Interest", ["business", "interest", "sood", "loan", "trade", "tijarat", "bank", "crypto", "coin", "paisa", "سود", "تجارت", "بیوع"]),
 ("Halal, Haram & Dress", ["halal", "haram", "libaas", "dress", "mannat", "حلال", "حرام"]),
 ("Zikr & Awrad", ["zikr", "dhikr", "wazifa", "awrad", "durood", "darood", "istighfar", "ذکر", "وظیفہ", "درود"]),
 ("Grave, Qiyamat & Akhirat", ["qabr", "grave", "qiyamat", "akhirat", "hashr", "jannat", "jahannam", "death", "قبر", "قیامت", "آخرت"]),
 ("Sahaba & Ahl-e-Bait", ["sahaba", "sahabi", "ahl-e-bait", "ahle bait", "ahlebait", "karbala", "imam hussain", "siddiq", "farooq", "usman", "صحابہ", "اہل بیت"]),
 ("Status of the Prophet ﷺ", ["ilm-e-ghaib", "ilm e ghaib", "hazir nazir", "noor", "shan-e-mustafa", "shan e mustafa", "milad", "meelad", "mawlid", "میلاد", "علم غیب"]),
 ("Awliya, Wasila & Isal-e-Sawab", ["wali", "awliya", "wasila", "tawassul", "isal-e-sawab", "isale sawab", "urs", "mazar", "fateha", "ایصال ثواب", "وسیلہ", "اولیاء"]),
 ("Tawheed & Risalat", ["tawheed", "tauheed", "risalat", "nubuwwat", "aqeeda", "aqaid", "aqida", "توحید", "رسالت", "عقیدہ", "عقائد"]),
 ("Tafseer", ["tafseer", "tafsir", "surah", "soorah", "تفسير", "تفسیر", "سورة", "سورہ"]),
 ("Hadith", ["hadith", "hadees", "mishkat", "bukhari", "muslim shareef", "حديث", "حدیث"]),
 ("Seerah & History", ["seerah", "seeratun", "sirat", "history", "tareekh", "سيرة", "سیرت", "تاریخ"]),
 ("Tazkiya & Akhlaq", ["akhlaq", "tazkiya", "adab", "tasawwuf", "sufi", "sufiyaana", "اخلاق", "تزکیہ", "تصوف"]),
 ("Darsiyat", ["dars-e-nizami", "dars e nizami", "darsenizami", "kanzul", "hidaya", "sharh", "nahw", "sarf", "mantiq", "الدرالمختار", "درس نظامی", "lecture", "lesson"]),
 ("Fiqh", ["fiqh", "masail", "masla", "fatwa", "fatawa", "ruling", "ifta", "فقہ", "فتوی", "فقه"]),
 ("General Q&A", ["q&a", "q & a", "sawal", "jawab", "muzakarah", "mazakara", "سوال", "جواب", "مذاکرہ"]),
]
DEFAULT_TOPIC = "General talks"
# Sidebar sections: key, label, topics inside it
SECTIONS = [
 ("aqaid", "Aqaid (Beliefs)", ["Tawheed & Risalat", "Sahaba & Ahl-e-Bait", "Status of the Prophet ﷺ", "Awliya, Wasila & Isal-e-Sawab", "Grave, Qiyamat & Akhirat"]),
 ("radd", "ردِّ فتن · Refuting fitnas", ["Refuting deviant sects"]),
 ("masail", "Masail (Rulings)", ["Namaz", "Roza & Ramadan", "Fiqh", "Nikah, Talaq & Family", "Business & Interest", "Halal, Haram & Dress", "Hajj, Umrah & Qurbani", "Taharat", "General Q&A"]),
 ("tasawwuf", "Tasawwuf", ["Zikr & Awrad", "Tazkiya & Akhlaq"]),
 ("lessons", "Lessons by subject", ["Tafseer", "Hadith", "Seerah & History"]),
 ("darsiyat", "Darsiyat (Book lessons)", ["Darsiyat"]),
 ("other", "Other talks", [DEFAULT_TOPIC]),
]


class Quota(Exception):
    pass


def api(path, **p):
    p["key"] = KEY
    url = "https://www.googleapis.com/youtube/v3/%s?%s" % (path, urllib.parse.urlencode(p))
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:300]
        if "quotaExceeded" in body or "dailyLimitExceeded" in body or "rateLimitExceeded" in body:
            raise Quota(body)
        if e.code in (400, 401, 403):   # wrong key, API not enabled, key restricted: stop and say why
            sys.exit("YOUTUBE API ERROR %s (%s): %s" % (e.code, path, body))
        print("API error", e.code, path, body)
        return {}


def classify(title):
    t = title.lower()
    for name, words in TOPICS:
        if any(w in t for w in words):
            return name
    return DEFAULT_TOPIC


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(path, obj, pretty=False):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1 if pretty else None, separators=None if pretty else (",", ":"))


def secs(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    h, mi, s = [int(x or 0) for x in m.groups()] if m else (0, 0, 0)
    return h * 3600 + mi * 60 + s


def fetch_page(cid, token=""):
    p = dict(part="snippet,contentDetails", playlistId="UU" + cid[2:], maxResults=50)
    if token:
        p["pageToken"] = token
    r = api("playlistItems", **p)
    out = []
    for it in r.get("items", []):
        sn = it["snippet"]
        if sn["title"] in ("Private video", "Deleted video"):
            continue
        out.append({"i": sn["resourceId"]["videoId"], "t": sn["title"],
                    "p": it["contentDetails"].get("videoPublishedAt") or sn["publishedAt"], "h": cid})
    return out, r.get("nextPageToken", "")


def add_durations(vs):
    for k in range(0, len(vs), 50):
        chunk = vs[k:k + 50]
        r = api("videos", part="contentDetails", id=",".join(v["i"] for v in chunk))
        d = {x["id"]: secs(x["contentDetails"]["duration"]) for x in r.get("items", [])}
        for v in chunk:
            v["d"] = d.get(v["i"], 0)
            v["c"] = classify(v["t"])


def run(chs):
    left = RESOLVE
    for c in chs:                                     # 1) find channel ids from names
        if not c.get("id") and left > 0:
            left -= 1
            r = api("search", part="snippet", type="channel", q=c["name"], maxResults=1)
            if r.get("items"):
                c["id"] = r["items"][0]["snippet"]["channelId"]
    have = [c for c in chs if c.get("id")]
    for k in range(0, len(have), 50):                 # 2) avatars and video counts
        chunk = have[k:k + 50]
        r = api("channels", part="snippet,statistics", id=",".join(c["id"] for c in chunk))
        info = {x["id"]: x for x in r.get("items", [])}
        for c in chunk:
            x = info.get(c["id"])
            if x:
                th = x["snippet"]["thumbnails"]
                c["avatar"] = (th.get("default") or th.get("medium") or {}).get("url", "")
                c["count"] = int(x["statistics"].get("videoCount", 0))
    for c in have:                                    # 3) videos
        f = os.path.join(DATA, "channels", c["id"] + ".json")
        st = load(f, {"videos": [], "next": "", "fresh": True})
        known = {v["i"] for v in st["videos"]}
        new, nxt = fetch_page(c["id"])
        if st.get("fresh"):
            st["next"], st["fresh"] = nxt, False
        new = [v for v in new if v["i"] not in known]
        pages = 0
        while st["next"] and pages < BACKFILL:
            more, st["next"] = fetch_page(c["id"], st["next"])
            new += [v for v in more if v["i"] not in known]
            pages += 1
        add_durations(new)
        st["videos"] = sorted(st["videos"] + new, key=lambda v: v["p"], reverse=True)
        save(f, st)
        print(c["name"], "+%d" % len(new), "total", len(st["videos"]))


def build(chs):
    topic_names = [n for n, _ in TOPICS] + [DEFAULT_TOPIC]
    allv, tcount = [], {}
    for c in chs:
        if c.get("id"):
            allv += load(os.path.join(DATA, "channels", c["id"] + ".json"), {"videos": []})["videos"]
    allv.sort(key=lambda v: v["p"], reverse=True)
    for v in allv:
        tcount[v["c"]] = tcount.get(v["c"], 0) + 1
    secs_out = []
    for key, label, tops in SECTIONS:
        vs = [v for v in allv if v["c"] in tops]
        secs_out.append({"k": key, "l": label, "t": tops, "n": sum(tcount.get(t, 0) for t in tops)})
        save(os.path.join(DATA, "section-%s.json" % key), {"videos": vs[:LATEST]})
    save(os.path.join(DATA, "latest.json"), {"videos": allv[:LATEST]})
    save(os.path.join(DATA, "index.json"), {
        "updated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "total": len(allv), "topics": topic_names, "sections": secs_out,
        "channels": [{"id": c.get("id", ""), "n": c["name"], "a": c.get("avatar", ""), "c": c.get("count", 0)} for c in chs]})


def main():
    chs = load(os.path.join(ROOT, "channels.json"), [])
    if "--init" not in sys.argv:
        if not KEY:
            sys.exit("Set YT_API_KEY first.")
        try:
            run(chs)
        except Quota as e:
            print("Daily quota reached, stopping for now:", e)
        save(os.path.join(ROOT, "channels.json"), chs, pretty=True)
    build(chs)


if __name__ == "__main__":
    main()
