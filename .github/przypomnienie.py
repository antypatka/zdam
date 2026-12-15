"""Codzienne sprawdzenie: czy każda córka zrobiła dziś lekcję w aplikacji Zdam!.

Aplikacja po każdej lekcji wysyła zdarzenie na prywatny kanał ntfy (NTFY_DONE).
- Tryb "odswiez" (ok. 12:00): kopiuje dzisiejsze zdarzenia jeszcze raz, bo ntfy.sh trzyma wiadomości tylko 12 godzin.
- Tryb "sprawdz" (ok. 20:00 czasu polskiego): jeśli ktoś z listy KIDS nie zrobił lekcji, wysyła powiadomienie na kanał rodzica (NTFY_PARENT).
Nazwy kanałów i imiona są w sekretach repozytorium – nie ma ich w publicznym kodzie.
"""
import json, os, sys, urllib.request, datetime, zoneinfo

DONE, PARENT = os.environ["NTFY_DONE"], os.environ["NTFY_PARENT"]
KIDS = [k.strip() for k in os.environ.get("KIDS", "").split(",") if k.strip()]
HOLI = {"2026-12-24", "2026-12-25", "2027-01-01", "2027-03-28", "2027-03-29"}
END = "2027-05-11"
now = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Warsaw"))
today = now.date().isoformat()
mode = sys.argv[1] if len(sys.argv) > 1 else "sprawdz"

def post(topic, body, title=None, tags=None, prio=None, click=None):
    req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=body.encode(), method="POST")
    if title: req.add_header("Title", title.encode("ascii", "ignore").decode())
    if tags: req.add_header("Tags", tags)
    if prio: req.add_header("Priority", prio)
    if click: req.add_header("Click", click)
    urllib.request.urlopen(req, timeout=20)

raw = urllib.request.urlopen(f"https://ntfy.sh/{DONE}/json?poll=1&since=24h", timeout=20).read().decode()
events = []
for line in raw.splitlines():
    try:
        e = json.loads(json.loads(line)["message"])
        if e.get("d") == today and e.get("n"): events.append(e)
    except Exception:
        pass

if mode == "odswiez":
    seen = set()
    for e in events:
        key = (e["n"], e.get("t"))
        if key in seen: continue
        seen.add(key)
        post(DONE, json.dumps(e, ensure_ascii=False))
    print(f"odświeżono {len(seen)} zdarzeń")
    sys.exit(0)

APP = "https://antypatka.github.io/zdam/"
TOPICS = {"Procent":"procenty","PROC":"procenty"}
def kid_topic(name):
    base = "".join(c for c in name.lower().replace("ł","l").replace("ó","o").replace("ą","a").replace("ę","e").replace("ś","s").replace("ż","z").replace("ź","z").replace("ć","c").replace("ń","n") if c.isalnum())
    return f"{DONE}-{base}"

if mode == "dzieci":
    sched = os.environ.get("SCHEDULE", "")
    if sched:
        expected = "0 17 * * *" if now.utcoffset() == datetime.timedelta(hours=1) else "0 16 * * *"
        if sched != expected:
            print("nie ta godzina", now); sys.exit(0)
    if today in HOLI or today > END:
        print("dzień wolny"); sys.exit(0)
    try:
        plan = json.load(open("harmonogram.json")).get(today, "")
    except Exception:
        plan = ""
    what = "mini-test (20 min)" if plan.startswith("TEST") else "nowa lekcja" if plan else "powtórka mieszana"
    done = {e["n"] for e in events if e.get("t") in ("done", "test", "rest")}
    import random
    msgs = ["{n}, Ósemka czeka na Ciebie! Dziś: {w}. 15 minut i seria trwa dalej.",
            "Hej {n}! Twoja seria jest w niebezpieczeństwie – dziś {w}.",
            "{n}, jeszcze tylko dziś: {w} – i dzień zaliczony!",
            "{n}, Ósemka się nudzi… Zrób dziś {w}, zanim seria przepadnie."]
    for k in KIDS:
        if k in done: continue
        post(kid_topic(k), random.choice(msgs).format(n=k, w=what), title="Zdam!", tags="pencil", prio="high", click=APP)
        print("przypomnienie dla", k)
    sys.exit(0)

# tryb "sprawdz": tylko około 20:00 czasu polskiego (cron w UTC uruchamia się 2 razy z powodu czasu letniego)
sched = os.environ.get("SCHEDULE", "")
if sched:  # uruchomienie z harmonogramu: z dwóch godzin UTC wybierz tę, która jest 20:00 w Polsce
    expected = "0 19 * * *" if now.utcoffset() == datetime.timedelta(hours=1) else "0 18 * * *"
    if sched != expected:
        print("nie ta godzina", now); sys.exit(0)
if today in HOLI or today > END:
    print("dzień wolny"); sys.exit(0)
done = {e["n"] for e in events if e.get("t") in ("done", "test", "rest")}
missing = [k for k in KIDS if k not in done]
for k in missing:
    post(PARENT, f"{k} nie zrobiła dziś lekcji w aplikacji Zdam!.", title="Zdam! - przypomnienie", tags="warning", prio="high")
print("brakuje:", missing or "nikogo")
