"""Annonces d'essai de la bourse aux équipiers (D126, retours du fondateur du 17/12/2026 : « une cinquantaine de fausses
annonces pour vérifier que le moteur de recherche marche bien »).

Écrit deux fichiers SQL, joués dans l'éditeur SQL de Supabase (rôle propriétaire : la colonne essai n'est jamais accordée
aux membres) :
- annonces_essai.sql : 6 membres d'essai (e-mail en .invalid, pseudo « Essai … »), leurs bateaux, 50 annonces marquées
  essai = true. Elles ne paraissent que sur les sites de test (vue annonces_essais, 035) ; ni alerte, ni Telegram, ni quota.
- annonces_essai_effacer.sql : tout effacer en une commande (les annonces, puis les membres d'essai et, en cascade, leurs bateaux).

Déterministe (graine fixe), sans réseau ni LLM : les lieux viennent des données du guide (site/donnees.py), les textes de
modèles de phrases. Les dates sont relatives au jour de l'exécution (current_date). Usage : python3 db/essais/annonces_essai.py
"""
import csv
import json
import random
import sys
import uuid
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402

GRAINE = 20261217
N_BATEAUX, N_EQUIPIERS, N_PROS = 27, 18, 5
DOMAINE = "portolea.invalid"
MEMBRES = ("Alizé", "Bosco", "Cabestan", "Drisse", "Écoute", "Foc")
# Îles et pays de la zone pilote où l'on embarque le plus ; une zone d'essai par code, son centre calculé sur ses lieux.
ILES = ("MQ", "GP", "VC", "LC", "GD", "VG", "AG", "MF", "SX", "DM", "BS", "US")
TYPES = (("cata", "Lagoon 42", 12.8, 4), ("cata", "Leopard 45", 13.7, 4), ("mono", "Oceanis 46.1", 14.6, 3), ("mono", "Sun Odyssey 410", 12.4, 3),
         ("trimaran", "Neel 47", 14.3, 3), ("mono", "Amel 54", 16.6, 3))
POSTES = (("Nourriture et eau", 12), ("Gasoil", 6), ("Bouées et mouillages payants", 3), ("Clearance et taxes de parc", 2))
LANGUES = (["fr"], ["fr", "en"], ["en"], ["fr", "es"], ["de", "en"], ["fr", "en", "de"])
EXPERIENCES = ("aucune", "navigue", "quarts", "confirme")


def uid(n):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"https://portolea.com/essai/membre/{n}"))


def sql(v):
    """Littéral SQL : chaînes entre apostrophes doublées, None en NULL."""
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return "'" + str(v).replace("'", "''") + "'"


def donnees_essai():
    d = donnees.charger()
    zones = {z["ext_key"]: z for z in d["zones"]}
    ports = [x for x in d["lieux_par_cle"].values() if x["type"] == "port_marina" and x.get("statut_publication") == "publie"
             and x.get("lat") not in (None, "", "None") and x["zone_key"].split("/")[0] in ILES]
    ports.sort(key=lambda x: x["ext_key"])
    centres = {}
    for x in d["lieux_par_cle"].values():
        if x.get("lat") in (None, "", "None"):
            continue
        pays = x["zone_key"].split("/")[0]
        if pays in ILES:
            centres.setdefault(pays, []).append((float(x["lat"]), float(x["lon"])))
    pays = [{"k": k, "n": zones[k]["nom"], "la": round(sum(p[0] for p in v) / len(v), 4), "lo": round(sum(p[1] for p in v) / len(v), 4)}
            for k, v in sorted(centres.items()) if k in zones]
    with open(RACINE / "data/review/evenements.csv", encoding="utf-8") as f:
        regates = [(r["id"], r["nom"]) for r in csv.DictReader(f) if r.get("genre") in ("regate", "course_au_large")]
    return ports, pays, regates[:8]


def texte_bateau(r, dep, arr, modele, n, xp, caisse):
    phrases = ["[Annonce d’essai, ne pas répondre]",
               f"Je pars de {dep} pour {arr}." if dep != arr else f"Boucle au départ de {dep}.",
               f"Le bateau : {modele}.",
               "Je cherche 1 équipier." if n == 1 else f"Je cherche {n} équipiers.",
               {"aucune": "Aucune expérience n’est demandée : vous apprendrez à bord.", "navigue": "Il faut avoir déjà navigué.",
                "quarts": "Il faut savoir tenir un quart de nuit.", "confirme": "Je cherche des équipiers confirmés."}[xp]]
    if caisse:
        phrases.append(f"La caisse de bord est d’environ {sum(m for _, m in caisse)} euros par jour et par personne, réglée à bord.")
    if r.random() < 0.5:
        phrases.append("Ambiance calme, baignades et cuisine partagée.")
    return " ".join(phrases)


def texte_equipier(r, ou, pro, regate, xp):
    if pro:
        debut = f"Marin professionnel, je cherche un embarquement rémunéré au départ de {ou}."
    elif regate:
        debut = f"Je cherche une place à bord pour {regate}."
    else:
        debut = f"Je cherche un bateau au départ de {ou}."
    fin = {"aucune": "Je débute et j’ai envie d’apprendre.", "navigue": "J’ai déjà navigué.", "quarts": "Je sais tenir un quart de nuit.",
           "confirme": "Je suis un marin confirmé."}[xp]
    return " ".join(["[Annonce d’essai, ne pas répondre]", debut, fin, "Je participe à la vie du bord." if not pro else "Diplômes à jour."])


def generer():
    r = random.Random(GRAINE)
    ports, pays, regates = donnees_essai()
    assert len(ports) >= 20 and len(pays) >= 6, (len(ports), len(pays))
    l = ["-- Annonces d'essai de la bourse aux équipiers (D126), écrites par db/essais/annonces_essai.py : ne pas modifier à la main.",
         "-- À jouer dans l'éditeur SQL de Supabase après 035. Effacer : db/essais/annonces_essai_effacer.sql.", "BEGIN;"]
    for i, nom in enumerate(MEMBRES):
        l.append("INSERT INTO auth.users (id, instance_id, aud, role, email, raw_app_meta_data, raw_user_meta_data, created_at, updated_at) VALUES "
                 f"({sql(uid(i))}, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', {sql(f'essai-{i + 1}@{DOMAINE}')}, "
                 "'{}', '{}', now(), now());")
        l.append(f"INSERT INTO profils (id, pseudo, cgu_version) VALUES ({sql(uid(i))}, {sql('Essai ' + nom)}, 'essai');")  # cgu_version : NOT NULL (002)
    # Un bateau par membre d'essai (Mes bateaux, 028) : l'annonce d'un bateau le montre.
    for i, (t, modele, longueur, cabines) in enumerate(TYPES):
        l.append(f"INSERT INTO flotte (membre_id, modele, type, longueur_m, annee, fiche) VALUES ({sql(uid(i))}, {sql(modele)}, {sql(t)}, {longueur}, "
                 f"{2012 + i * 2}, '{{\"cabines\": {cabines}}}');")
    colonnes = ("membre_id, sens, bateau_id, depart_cle, arrivee_cle, zone_depart, zone_arrivee, escales, date_debut, date_fin, dates_souples, "
                "periode, places, experience, caisse, langues, texte, langue, regate, postes, pro, essai")
    for n in range(N_BATEAUX):
        m = n % len(MEMBRES)
        dep = r.choice(ports)
        arr = dep if n % 9 == 4 else r.choice([p for p in ports if p["ext_key"] != dep["ext_key"]])
        escale = r.choice([p for p in ports if p["ext_key"] not in (dep["ext_key"], arr["ext_key"])])
        escales = [{"k": escale["ext_key"], "n": escale["nom"]}] if dep is arr or r.random() < 0.4 else []
        debut, duree = r.randint(3, 170), r.choice((5, 7, 10, 14, 21))
        caisse = [p for p in POSTES if r.random() < 0.7]
        xp, places, regate = r.choice(EXPERIENCES), r.randint(1, 4), (regates[n % len(regates)] if n % 7 == 3 and regates else None)
        corps = {"devise": "EUR", "postes": [{"l": a, "m": b} for a, b in caisse]} if caisse else {}
        modele = f"{TYPES[m][1]}, {str(TYPES[m][2]).replace('.', ',')} m"
        l.append(f"INSERT INTO annonces ({colonnes}) VALUES ({sql(uid(m))}, 'equipiers', (SELECT id FROM flotte WHERE membre_id = {sql(uid(m))} LIMIT 1), "
                 f"{sql(dep['ext_key'])}, {sql(arr['ext_key'])}, NULL, NULL, {sql(json.dumps(escales, ensure_ascii=False))}, "
                 f"current_date + {debut}, current_date + {debut + duree}, {sql(r.random() < 0.3)}, 'dates', {places}, {sql(xp)}, "
                 f"{sql(json.dumps(corps, ensure_ascii=False))}, {sql('{' + ','.join(r.choice(LANGUES)) + '}')}, "
                 f"{sql(texte_bateau(r, donnees.nom_court(dep['nom']), donnees.nom_court(arr['nom']), modele, places, xp, caisse))}, 'fr', "
                 f"{sql(regate[0] if regate else None)}, {sql('{barreur,regleur}' if regate else '{}')}, false, true);")
    for n in range(N_EQUIPIERS + N_PROS):
        m, pro = n % len(MEMBRES), n >= N_EQUIPIERS
        zone = r.choice(pays) if r.random() < 0.7 else None
        port = None if zone else r.choice(ports)
        za = r.choice([p for p in pays if not zone or p["k"] != zone["k"]]) if r.random() < 0.4 else None
        periode = ("mois", "saison", "dates")[n % 3]
        mois = r.randint(0, 5)
        if periode == "mois":
            du = f"greatest(current_date, date_trunc('month', current_date + interval '{mois} months')::date)"
            au = f"(date_trunc('month', current_date + interval '{mois} months') + interval '1 month - 1 day')::date"
        elif periode == "saison":
            du = f"greatest(current_date, date_trunc('month', current_date + interval '{mois} months')::date)"
            au = f"(date_trunc('month', current_date + interval '{mois + 3} months') + interval '1 month - 1 day')::date"
        else:
            j = r.randint(5, 150)
            du, au = f"current_date + {j}", f"current_date + {j + r.choice((7, 14, 30))}"
        regate = regates[n % len(regates)] if not pro and n % 6 == 1 and regates else None
        ou = zone["n"] if zone else donnees.nom_court(port["nom"])
        xp = "confirme" if pro else r.choice(EXPERIENCES)
        l.append(f"INSERT INTO annonces ({colonnes}) VALUES ({sql(uid(m))}, 'embarquement', NULL, {sql(port['ext_key'] if port else None)}, NULL, "
                 f"{sql(json.dumps(zone, ensure_ascii=False) if zone else None)}, {sql(json.dumps(za, ensure_ascii=False) if za else None)}, '[]', "
                 f"{du}, {au}, {sql(periode != 'dates')}, {sql(periode)}, {r.choice((1, 1, 1, 2))}, {sql(xp)}, '{{}}', "
                 f"{sql('{' + ','.join(r.choice(LANGUES)) + '}')}, {sql(texte_equipier(r, ou, pro, regate[1] if regate else None, xp))}, 'fr', "
                 f"{sql(regate[0] if regate else None)}, {sql('{equipier}' if regate else '{}')}, {sql(pro)}, true);")
    l += ["-- Contrôle : 50 annonces d'essai, aucune dans la vue publique.",
          "DO $$ BEGIN",
          "  IF (SELECT count(*) FROM annonces WHERE essai) <> 50 THEN RAISE EXCEPTION 'essai : % annonces au lieu de 50', (SELECT count(*) FROM annonces WHERE essai); END IF;",
          "  IF EXISTS (SELECT 1 FROM annonces_publiques p JOIN annonces a USING (id) WHERE a.essai) THEN RAISE EXCEPTION 'essai visible en production'; END IF;",
          "END $$;", "COMMIT;", ""]
    (ICI / "annonces_essai.sql").write_text("\n".join(l), encoding="utf-8")
    (ICI / "annonces_essai_effacer.sql").write_text("\n".join([
        "-- Efface les annonces d'essai de la bourse (D126) et les membres d'essai, avec leurs bateaux (cascade). Une commande.",
        f"BEGIN; DELETE FROM annonces WHERE essai; DELETE FROM auth.users WHERE email LIKE 'essai-%@{DOMAINE}'; COMMIT;", ""]), encoding="utf-8")
    return len(l)


if __name__ == "__main__":
    print(generer(), "lignes")
