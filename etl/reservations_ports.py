"""Formulaires de réservation des ports et marinas (D061) : la page de l'exploitant où réserver sa place en ligne.

Les adresses viennent d'une recherche (agents : site officiel, page « Reservations », ou plateforme que la marina utilise,
Dockwa ou Snag-A-Slip), déposée en JSON (lot-*.resultat.json : lieu, nom, site, reservation, via, note). Ce script les vérifie
(robots.txt du site respecté, page qui répond, pas un renvoi vers l'accueil) et écrit data/review/reservations-ports.csv,
que la fiche lit (page_lieu.reservations_ports). Lien seulement : rien n'est copié. Une ligne `via = fondateur` n'est jamais remplacée.

    python3 etl/reservations_ports.py <dossier des lot-*.resultat.json>
"""
import csv
import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "data/review/reservations-ports.csv"
COLONNES = ["lieu", "nom", "site", "url", "via", "verifie_le", "note"]
ROBOT = "PortoleaBot"
AGENT = f"{ROBOT}/1.0 (+https://portolea.com/fr/contact/ ; vérification d'un lien de réservation)"
PLATEFORMES = {"dockwa.com": "dockwa", "snagaslip.com": "snagaslip"}
# Annuaires et réseaux (domaines) : jamais une page de réservation (CLAUDE.md §6 ; Navily est un concurrent).
ECARTES = ("navily.com", "noonsite.com", "waterwayguide.com", "marinas.com", "activecaptain.com", "cruiserswiki.org", "tripadvisor.com",
           "facebook.com", "google.com", "yelp.com")
PAUSE = 1.0  # secondes entre deux requêtes


def lire(url):
    """(code, adresse finale, corps) par curl ; code 0 si le serveur ne répond pas."""
    r = subprocess.run(["curl", "-s", "-L", "--max-redirs", "4", "-m", "20", "--max-filesize", "2000000", "-A", AGENT,
                        "-w", "\n%{http_code} %{url_effective}", url], capture_output=True)
    corps, _, fin = r.stdout.rpartition(b"\n")
    code, _, finale = fin.decode("utf-8", "replace").partition(" ")
    return (int(code) if code.isdigit() else 0), finale or url, corps.decode("utf-8", "replace")


def hote(url):
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def via_de(url):
    """« dockwa », « snagaslip » ou « site » (page de l'exploitant)."""
    h = hote(url)
    return next((v for d, v in PLATEFORMES.items() if h == d or h.endswith("." + d)), "site")


def verifier(url, lire=lire, robots=None):
    """(état, adresse finale) : « ok » (la page répond), « morte » (404, serveur muet, renvoi vers l'accueil),
    « non_verifiee » (le robots.txt l'interdit ou le serveur refuse les robots : on garde l'adresse sans l'avoir vue), « ecartee » (annuaire, réseau)."""
    if not url.startswith(("http://", "https://")) or any(hote(url) == d or hote(url).endswith("." + d) for d in ECARTES):
        return "ecartee", url  # igymarinas.com ou cnmarinas.com ne sont pas marinas.com
    robots = {} if robots is None else robots
    h = urlparse(url).netloc.lower()
    if h not in robots:
        rp = RobotFileParser()
        code, _, corps = lire(urljoin(url, "/robots.txt"))
        rp.parse(corps.splitlines() if code == 200 else [])
        robots[h] = rp
    if not robots[h].can_fetch(ROBOT, url):
        return "non_verifiee", url
    code, finale, _ = lire(url)
    if code in (401, 403, 429, 503):
        return "non_verifiee", url  # Dockwa et d'autres refusent les robots : la page existe sans qu'on l'ait vue
    if code != 200:
        return "morte", url
    if urlparse(url).path.strip("/") and not urlparse(finale).path.strip("/"):
        return "morte", url  # la page a disparu et le site renvoie à l'accueil
    return "ok", finale


def lire_csv(chemin=SORTIE):
    with chemin.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ecrire(lignes, chemin=SORTIE):
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows({c: l.get(c, "") for c in COLONNES} for l in lignes)


def fusionner(resultats, existantes):
    """Les lignes du CSV, par lieu : celles du fondateur (via = fondateur) restent, les autres prennent la recherche."""
    lignes = {l["lieu"]: l for l in existantes}
    for r in resultats:
        if lignes.get(r["lieu"], {}).get("via") == "fondateur":
            continue
        url = (r.get("reservation") or "").strip()
        lignes[r["lieu"]] = {"lieu": r["lieu"], "nom": r["nom"], "site": (r.get("site") or "").strip(), "url": url,
                             "via": (r.get("via") or "").strip() or (via_de(url) if url else ""), "verifie_le": "",
                             "note": (r.get("note") or "").strip()}
    return [lignes[k] for k in sorted(lignes)]


def controler(lignes, lire=lire, jour=None, pause=PAUSE):
    """Vérifie chaque adresse de réservation ; une page morte ou écartée perd son adresse, la note dit laquelle."""
    robots, jour = {}, jour or date.today().isoformat()
    for l in lignes:
        if not l["url"] or l["via"] == "fondateur":
            continue
        etat, finale = verifier(l["url"], lire, robots)
        if etat == "ok":
            l["url"], l["via"], l["verifie_le"] = finale, l["via"] or via_de(finale), jour
        elif etat == "non_verifiee":
            l["note"] = " · ".join(x for x in (l["note"], "page non vérifiée (refusée aux robots)") if x)
        else:
            l["note"] = " · ".join(x for x in (l["note"], f"{'lien mort' if etat == 'morte' else 'adresse écartée'} : {l['url']}") if x)
            l["url"], l["via"] = "", ""
        time.sleep(pause)
    return lignes


def run(dossier, lire=lire, sortie=SORTIE, pause=PAUSE):
    resultats = [r for f in sorted(Path(dossier).glob("lot-*.resultat.json")) for r in json.loads(f.read_text(encoding="utf-8"))]
    existantes = lire_csv(sortie) if sortie.exists() else []
    lignes = controler(fusionner(resultats, existantes), lire, pause=pause)
    ecrire(lignes, sortie)
    n = sum(1 for l in lignes if l["url"])
    print(f"{len(resultats)} résultats de recherche, {len(lignes)} ports dans le CSV, {n} avec formulaire de réservation "
          f"({sum(1 for l in lignes if l['url'] and l['via'] != 'site')} par plateforme) → {sortie.relative_to(RACINE)}")
    return lignes


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else RACINE / "data/raw/reservations")
