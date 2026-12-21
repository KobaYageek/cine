"""Génère sorties.ics à partir des sorties de Suisse romande sur movies.ch."""
import hashlib, re, urllib.request
from datetime import date, datetime, timedelta
from html.parser import HTMLParser

URL = "https://www.movies.ch/fr/filmstarts-chf/t/coming/"
INLINE = {"a", "span", "b", "i", "em", "strong", "font", "small"}

class Texte(HTMLParser):
    def __init__(self):
        super().__init__()
        self.morceaux, self.ignore = [], 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"): self.ignore += 1
        elif tag not in INLINE: self.morceaux.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style"): self.ignore -= 1
        elif tag not in INLINE: self.morceaux.append("\n")
    def handle_data(self, data):
        if not self.ignore: self.morceaux.append(data.replace("\n", " "))

def extraire(html):
    p = Texte(); p.feed(html)
    texte = "".join(p.morceaux)
    films = []
    for d, titre in re.findall(r"(\d{2}\.\d{2}\.\d{4})\s*:\s*([^\n]+)", texte):
        try: jour = datetime.strptime(d, "%d.%m.%Y").date()
        except ValueError: continue
        films.append((jour, " ".join(titre.split())))
    return sorted(set(films))

def plier(ligne):  # lignes de 75 octets maximum (norme iCalendar)
    out, cur = [], ""
    for c in ligne:
        if len((cur + c).encode()) > 74:
            out.append(cur); cur = " "
        cur += c
    return "\r\n".join(out + [cur])

def ics(films):
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//sorties-cine//FR",
         "X-WR-CALNAME:Sorties ciné (Suisse romande)",
         "REFRESH-INTERVAL;VALUE=DURATION:P1D", "X-PUBLISHED-TTL:P1D"]
    for jour, titre in films:
        t = titre.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
        L += ["BEGIN:VEVENT",
              f"UID:{hashlib.sha1(titre.encode()).hexdigest()}@sorties-cine",
              f"DTSTAMP:{jour:%Y%m%d}T000000Z",
              f"DTSTART;VALUE=DATE:{jour:%Y%m%d}",
              f"DTEND;VALUE=DATE:{jour + timedelta(days=1):%Y%m%d}",
              f"SUMMARY:🎬 {t}", f"URL:{URL}", "TRANSP:TRANSPARENT", "END:VEVENT"]
    L.append("END:VCALENDAR")
    return "\r\n".join(plier(l) for l in L) + "\r\n"

if __name__ == "__main__":
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (calendrier personnel)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        html = r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")
    films = extraire(html)
    # Si la page a changé, on garde l'ancien calendrier et GitHub signale l'erreur
    if not any(j >= date.today() for j, _ in films):
        raise SystemExit("Aucune sortie à venir trouvée : vérifier la page.")
    with open("sorties.ics", "w", encoding="utf-8", newline="") as f:
        f.write(ics(films))
    print(len(films), "films")
