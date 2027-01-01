"""Page d'accueil (D060) : héros photo et recherche, destinations en cartes-photo, les cinq mouillages les mieux notés,
avant de partir, ce que dit une fiche, qui écrit Portolea, avertissement. Plus de carte interactive ici : elle aura sa page."""
import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import carte_affiche
import reperes  # noqa: E402
import classement  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_lieu  # noqa: E402
from page_lieu import b64  # noqa: E402
from composants import SITE_URL, e, icones, icones_du_modele, json_ld, noeuds_site, remplir, rose  # noqa: E402

# Portolea couvre plusieurs bassins (D109) : le titre et le H1 n'en nomment aucun, la description et le chapeau les nomment tous.
TITRE = "Guide nautique : mouillages, ports et marinas | Portolea"
DESCRIPTION = "Où mouiller ce soir ? {n} mouillages, ports et repères {ou} : fond, abri, règles et services de chaque escale. Gratuit."
CHOIX = ICI / "contenu/accueil-photos.json"  # photos choisies à l'œil ; à défaut, la règle automatique
COUVERTURES = ICI / "contenu/itineraire-couvertures.json"  # photos jugées à l'œil comme montrant vraiment l'escale
PORTRAIT = ICI / "assets/photos-fondateur/fondateur-2.webp"  # celui de qui-sommes-nous, licence Portolea
ILLUSTRATIONS = ICI / "contenu/illustrations"  # etl/illustrations.py : images générées par IA ou photos du fondateur, index.json
TOPS = 5  # mouillages les mieux notés du monde montrés en cartes, un par bassin, qui changent chaque jour (accueil.js)
VIVIER = 3  # les mieux notés de chaque bassin entre lesquels accueil.js tourne
PLANCHER = 7.5  # sous cette note, un autre pays ne passe pas devant un mouillage mieux noté
CARTES = 8  # destinations en cartes-photo, prises tour à tour dans chaque bassin publié (17/12)
TAILLES = {"grande": "(min-width: 900px) 440px, 100vw", "petite": "(min-width: 900px) 216px, 50vw",
           "carte": "(min-width: 900px) 270px, 72vw", "fiche": "(min-width: 900px) 460px, 100vw",
           "plein": "100vw"}  # une seule illustration : le héros en plein cadre


def ou(vues):
    """« aux Antilles et en Méditerranée » : les bassins publiés, dans leur ordre."""
    a = [donnees.libelles(v["bassin"])["au"] for v in vues]
    return a[0] if len(a) == 1 else f'{", ".join(a[:-1])} et {a[-1]}'


def lire(chemin):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}


def bloc_regions(d):
    """L'annuaire du bassin (/fr/<bassin>/, page_zone) : chaque région de donnees.REGIONS, sa présentation et ses destinations
    en pilules comptées. L'accueil ne l'affiche plus (D060) : il garde l'index « Toutes les destinations » sans texte ni compteur."""
    o = []
    for region, texte, destinations in donnees.destinations(d):
        liens = "".join(
            f'<li><a class="h-lien" href="{x["url"]}">{e(x["nom"])}<span class="h-lien__n">{x["n"]}'
            f'<span class="s-masque"> {"lieu" if x["n"] == 1 else "lieux"}</span></span></a></li>' for x in destinations)
        o.append(f'<section class="h-region"><h3 class="t-h3">{e(region)}</h3><p class="h-region__texte">{e(texte)}</p>'
                 f'<ul class="h-liens">{liens}</ul></section>')
    return "".join(o)


def contexte(d):
    """Ce qu'il faut pour choisir et dessiner les photos : {id : (photo, clé du lieu)} des photos préparées dont le lieu existe,
    photos validées par escale, couvertures, dimensions, choix du fondateur, lieux par clé."""
    valides = fiche_auto.photos_validees()
    par_id = {}
    for cle, liste in valides.items():
        for p in liste:
            par_id.setdefault(p["id"], (p, cle))
    for f in sorted((ICI / "contenu/lieux").glob("*.json")):
        fiche = json.loads(f.read_text(encoding="utf-8"))
        for p in fiche.get("photos", []):
            par_id.setdefault(p["id"], (p, fiche["lieu"]))
    dims = page_lieu.index_photos()
    lieux = {x["ext_key"]: x for x in d["lieux"]}
    return {"par_id": {i: v for i, v in par_id.items() if i in dims and v[1] in lieux}, "valides": valides,
            "couv": lire(COUVERTURES).get("escales", {}), "dims": dims, "choix": lire(CHOIX), "lieux": lieux}


def illustrations():
    """{id : entrée de l'index} des illustrations dont tous les fichiers WebP existent (etl/illustrations.py)."""
    index = lire(ILLUSTRATIONS / "index.json")
    return {i: v for i, v in index.items() if v.get("largeurs") and all((ILLUSTRATIONS / f"{i}-{w}.webp").exists() for w in v["largeurs"])}


def mention_illustrations():
    """La phrase de la page Crédits sur les illustrations de l'accueil, selon leur origine ; rien s'il n'y en a pas."""
    origines = {v.get("origine") for v in illustrations().values()}
    if not origines:
        return ""
    if origines == {"fondateur"}:
        return "<p>Les images du haut de l’accueil sont des photos du fondateur (licence Portolea).</p>"
    return ("<p>Les images du haut de l’accueil sont des illustrations générées par une IA à partir de descriptions écrites par le "
            "fondateur" + (", ou ses propres photos" if "fondateur" in origines else "") + " (licence Portolea) ; elles ne sont pas des "
            "photographies des lieux.</p>")


def image_illustration(ident, v, apercu, tailles, prioritaire=False):
    """L'image d'une illustration (srcset sur ses largeurs ; dans l'aperçu, la plus petite intégrée) et son crédit."""
    largeurs = sorted(v["largeurs"])
    base = f"/assets/illustrations/{ident}"
    if apercu:
        octets = b64(ILLUSTRATIONS / f"{ident}-{largeurs[0]}.webp")
        src = f'src="data:image/webp;base64,{octets}"'
    else:
        affichee = max(w for w in largeurs if w <= 960) if any(w <= 960 for w in largeurs) else largeurs[0]
        srcset = ", ".join(f"{base}-{w}.webp {w}w" for w in largeurs)
        src = f'src="{base}-{affichee}.webp" srcset="{srcset}" sizes="{tailles}"'
    charge = 'fetchpriority="high"' if prioritaire else 'loading="lazy"'
    credit = "" if v.get("origine") == "fondateur" else '<p class="l-photo__credit">Illustration Portolea</p>'  # photo du fondateur : citée sur la page Crédits seulement
    return (f'<img {src} width="{v["largeur"]}" height="{v["hauteur"]}" alt="{e(v["alt"])}" {charge} decoding="async">', credit)


def lieux_de(d, cle_zone):
    return [x for x in d["lieux"] if any(z["ext_key"] == cle_zone for z in page_lieu.ancetres(d, x["zone_key"]))]


def photo_du_lieu(P, lieu, sauf=()):
    """La première photo de couverture du lieu, à défaut sa première photo validée, hors `sauf` ; None sans photo."""
    cle = lieu["ext_key"]
    ids = list(P["couv"].get(cle, [])) or [p["id"] for p in P["valides"].get(cle, [])]
    return next((i for i in ids if i in P["par_id"] and i not in sauf), None)


def meilleure_photo(d, c, P, lieux, sauf=()):
    """La photo du mouillage le mieux classé parmi `lieux` qui en a une ; sinon, du nord au sud, la première escale qui en a une."""
    rang = {k: i for i, k in enumerate(classement.classes(lieux, c))}
    for lieu in sorted(lieux, key=lambda x: (rang.get(x["ext_key"], len(rang)), -(x.get("lat") or -90))):
        i = photo_du_lieu(P, lieu, sauf)
        if i:
            return i
    return None


def choisie(P, ident, sauf=()):
    return ident if ident in P["par_id"] and ident not in sauf else None


def image(P, ident, apercu, tailles, prioritaire=False):
    """L'image (page_lieu.image : srcset 480/960, dimensions, lazy ou prioritaire) et son crédit, à poser où la page veut."""
    photo = P["par_id"][ident][0]
    return (page_lieu.image(photo, P["dims"][ident], apercu, tailles, prioritaire, taille_apercu=480),
            f'<p class="l-photo__credit">{page_lieu.credit(photo)}</p>')


def figure(d, P, ident, apercu, tailles, prioritaire=False, classe="h-photo", lien=True):
    """Une photo créditée dans un <figure>, liée à la fiche de son escale."""
    img, credit = image(P, ident, apercu, tailles, prioritaire)
    url = d["chemins_lieux"].get(P["par_id"][ident][1], "") if lien else ""
    if url:
        img = f'<a href="{url}">{img}</a>'
    return f'<figure class="{classe}">{img}{credit}</figure>'


def bloc_heros(d, c, P, apercu, sauf):
    """Trois images, la première en grand : les illustrations d'etl/illustrations.py s'il y en a (dans l'ordre de accueil-photos.json
    « heros », sinon celui de l'index) ; à défaut, des photos de couverture de trois pays (celles de accueil-photos.json, complétées
    par les mouillages les mieux classés qui ont une couverture au format paysage).
    Une illustration seule occupe tout le héros (plein cadre, sizes 100vw).
    Renvoie (html, chemin de base de la première image sans largeur, ses largeurs, son attribut sizes)."""
    ill = illustrations()
    if ill:
        ordre = ([i for i in P["choix"].get("heros", []) if i in ill] or sorted(ill))[:3]
        o = []
        premiere_taille = TAILLES["plein" if len(ordre) == 1 else "grande"]
        for n, i in enumerate(ordre):
            img, credit = image_illustration(i, ill[i], apercu, premiere_taille if n == 0 else TAILLES["petite"], prioritaire=(n == 0))
            url = d["chemins_lieux"].get(ill[i].get("lieu", ""), "")
            if url:
                img = f'<a href="{url}">{img}</a>'
            o.append(f'<figure class="h-photo h-mosaique__photo{" h-mosaique__photo--grande" if n == 0 else ""}">{img}{credit}</figure>')
        return "".join(o), f"/assets/illustrations/{ordre[0]}", sorted(ill[ordre[0]]["largeurs"]), premiere_taille

    def pays(i):
        return P["lieux"][P["par_id"][i][1]]["zone_key"].split("/")[0]
    ids = []
    for i in P["choix"].get("heros", []):
        if choisie(P, i, ids) and pays(i) not in {pays(x) for x in ids}:
            ids.append(i)
    for k in c["par_zone"].get(None, []):
        if len(ids) >= 3:
            break
        lieu = P["lieux"].get(k)
        if not lieu or lieu["zone_key"].split("/")[0] in {pays(x) for x in ids}:
            continue
        i = photo_du_lieu(P, lieu, ids)
        if i and P["dims"][i]["largeur"] > P["dims"][i]["hauteur"]:
            ids.append(i)
    ids = ids[:3]
    sauf.update(ids)
    o = [figure(d, P, i, apercu, TAILLES["grande" if n == 0 else "petite"], prioritaire=(n == 0),
                classe="h-photo h-mosaique__photo" + (" h-mosaique__photo--grande" if n == 0 else "")) for n, i in enumerate(ids)]
    return "".join(o), (f"/assets/photos/{ids[0]}" if ids else None), [480, 960], TAILLES["grande"]


def destinations_accueil(vues):
    """[(vue du bassin, clé de zone)] : les destinations_accueil de chaque bassin publié, prises tour à tour (la 1re de chaque
    bassin, puis la 2e…), CARTES au plus. Retour du fondateur 17/12 : l'accueil ne met plus en avant les seules Antilles."""
    o, rang = [], 0
    while len(o) < CARTES and any(rang < len(v["bassin"]["destinations_accueil"]) for v in vues):
        o += [(v, v["bassin"]["destinations_accueil"][rang]) for v in vues if rang < len(v["bassin"]["destinations_accueil"])]
        rang += 1
    return o[:CARTES]


def bloc_destinations(d, c, P, apercu, sauf, vues):
    """Une carte-photo par destination de destinations_accueil(vues) : nom, mouillages et ports, photo choisie ou celle du
    mouillage le mieux classé de la zone dans son bassin. Le nom et les nombres sont des blocs à part (traduction stable)."""
    o = []
    for v, k in destinations_accueil(vues):
        z = d["par_cle"][k]
        i = choisie(P, P["choix"].get("destinations", {}).get(k), sauf) or meilleure_photo(d, c, P, lieux_de(v, k), sauf)
        if i:
            sauf.add(i)
            img, credit = image(P, i, apercu, TAILLES["carte"])
        else:
            img, credit = '<span class="h-carte__vide" aria-hidden="true"></span>', ""
        faits = "".join(f"<span>{donnees.nombre(d['par_type'][(k, t)], t)}</span>" for t in donnees.COMPTES if d["par_type"][(k, t)])
        o.append(f'<li class="h-carte"><a class="h-carte__lien" href="{d["chemins"][k]}"><div class="h-carte__visuel">{img}</div>'
                 f'<div class="h-carte__corps"><div class="h-carte__nom">{e(donnees.nom_zone(z))}</div>'
                 f'<div class="h-carte__faits">{faits}</div></div></a>{credit}</li>')
    return "".join(o)


def bloc_index(vues):
    """L'index « Toutes les destinations » : chaque bassin publié et les destinations de ses régions, un lien par page
    (maillage), sans compteur."""
    o = []
    for v in vues:
        urls = {}
        for _, _, destinations in donnees.destinations(v):
            urls.update((x["url"], x["nom"]) for x in destinations if x["url"] not in urls)
        liens = "".join(f'<li><a href="{u}">{e(nom)}</a></li>' for u, nom in urls.items())
        o.append(f'<div class="h-index__region"><h3 class="t-etiquette h-index__titre">{e(donnees.libelles(v["bassin"])["nom"])}</h3>'
                 f'<ul class="h-index__liens">{liens}</ul></div>')
    return "".join(o)


def vivier(palmares, notes, pays, n=VIVIER):
    """Pour chaque bassin, ses `n` premiers du palmarès (classés avant estimés), d'un pays différent tant que la note reste
    au moins à PLANCHER. `palmares` : liste par bassin ; `pays` : clé -> pays. -> liste par bassin, dans l'ordre du palmarès."""
    res = []
    for p in palmares:
        choix, vus = [], set()
        for k in p:
            if len(choix) < n and pays(k) not in vus and notes[k] >= PLANCHER:
                choix.append(k)
                vus.add(pays(k))
        choix += [k for k in p if k not in choix][:n - len(choix)]
        res.append(sorted(choix, key=p.index))
    return [v for v in res if v]


def bloc_tops(d, c, P, apercu, sauf, palmares):
    """Les mouillages du monde en cartes : le vivier de chaque bassin (photo de couverture ou planche de carte, position, note,
    nom, zone, badge : top de sa zone, ou note estimée). Sans JavaScript, le premier de chaque bassin (TOPS au plus, du mieux noté
    au moins bien) ; accueil.js en montre chaque jour un autre par bassin (data-b : le bassin, data-n : la note).
    `c` : le classement de tous les bassins. Renvoie (html, éléments de l'ItemList)."""
    o, liste = [], []
    pays = lambda k: d["par_cle"][P["lieux"][k]["zone_key"]]["pays"]  # noqa: E731
    groupes = vivier(palmares, c["notes"], pays)
    bassin = {k: b for b, g in enumerate(groupes) for k in g}
    visibles = sorted((g[0] for g in groupes), key=lambda k: -c["notes"][k])[:TOPS]
    autres = [k for g in groupes for k in g if k not in visibles]
    rang = {k: n for n, k in enumerate(sorted(bassin, key=lambda k: -c["notes"][k]), 1)}
    for n, k in enumerate(visibles + autres, 1):
        lieu, r = P["lieux"][k], c["rangs"].get(k)
        zone = d["par_cle"][lieu["zone_key"]]
        ou = donnees.nom_zone(zone) if zone["niveau"] == "pays" else f'{zone["nom"]}, {donnees.nom_zone(d["par_cle"][zone["pays"]])}'
        i = photo_du_lieu(P, lieu, sauf)
        if i:
            sauf.add(i)
            img, credit = image(P, i, apercu, TAILLES["carte"])
        else:
            planche = carte_affiche.planche(lieu["lat"], lieu["lon"], reperes.cle(lieu)) if lieu.get("lat") is not None else ""
            img, credit = planche or '<span class="h-carte__vide" aria-hidden="true"></span>', ""
        badge = ('<span class="n-badge">Note estimée</span>' if not r else
                 f'<span class="n-badge n-badge--top">{icones.svg("star")}{classement.top(r)} · {e(r["zone_nom"])}</span>' if r["top"] else "")
        nom = donnees.nom_court(lieu["nom"])
        cache = "" if k in visibles else " hidden"
        o.append(f'<li class="h-carte h-score" data-b="{bassin[k]}" data-n="{c["notes"][k]}"{cache}><a class="h-carte__lien" href="{d["chemins_lieux"][k]}">'
                 f'<div class="h-carte__visuel">{img}<span class="h-score__rang">{n}</span></div>'
                 f'<div class="h-score__corps"><div class="h-score__note">{page_lieu._dec(c["notes"][k])}<small>/10</small></div>'
                 f'<div class="h-carte__nom">{e(nom)}</div><div class="h-score__ou">{e(ou)}</div>{badge}</div></a>{credit}</li>')
        liste.append({"@type": "ListItem", "position": rang[k], "name": nom, "url": f"{SITE_URL}{d['chemins_lieux'][k]}"})
    return "".join(o), sorted(liste, key=lambda x: x["position"])


def bloc_classements(vues):
    """Sous les cartes : le classement complet de chaque bassin publié (sa page mouillages)."""
    liens = "".join(f'<li><a class="h-lien" href="{donnees.libelles(v["bassin"])["url"]}mouillages/">{e(donnees.libelles(v["bassin"])["nom"])}</a></li>'
                    for v in vues)
    return f'<ul class="h-liens">{liens}</ul>'


def bloc_fiche(d, P, apercu):
    """La photo du bloc « Ce que vous dit chaque fiche » (clé « fiche » du choix), créditée, sans lien : le bouton y mène."""
    i = choisie(P, P["choix"].get("fiche"))
    return figure(d, P, i, apercu, TAILLES["fiche"], classe="h-photo h-sombre__photo", lien=False) if i else ""


def portrait(apercu):
    src = f"data:image/webp;base64,{b64(PORTRAIT)}" if apercu else "/assets/photos-fondateur/fondateur-2.webp"
    return (f'<img src="{src}" width="414" height="414" alt="Benoit en haut du mât d’un catamaran, le pont vu de dessus" '
            'loading="lazy" decoding="async">')


def bloc_bassins(bassins):
    """D109 : à partir de deux bassins publiés, l'accueil les présente avant les destinations du bassin courant ; un seul, rien.
    `bassins` : donnees.vue de chaque bassin publié."""
    if len(bassins) < 2:
        return ""
    import page_carte
    o = []
    for v in bassins:
        mots, t = donnees.libelles(v["bassin"]), donnees.totaux(v)
        bouees = f'{donnees.nombre(t["bouees"], donnees.BOUEES)}, ' if t["bouees"] else ""
        o.append(f'<section class="h-region"><h3 class="t-h3"><a href="{mots["url"]}">{e(mots["nom"])}</a></h3>'
                 f'<p class="h-region__texte">{e(mots["etendue_maj"])} : {t["mouillages"]} mouillages, {bouees}{t["ports"]} ports et marinas.</p>'
                 f'<ul class="h-liens"><li><a class="h-lien" href="{mots["url"]}">Destinations</a></li>'
                 f'<li><a class="h-lien" href="{page_carte.chemin(v["bassin"])}">Carte</a></li></ul></section>')
    return ('\n<section class="h-section" id="bassins" aria-labelledby="t-bassins"><div class="s-contenu">'
            '<div class="s-section__tete h-section__tete"><h2 class="t-h2 h-h2" id="t-bassins">Nos bassins de navigation</h2></div>'
            f'<div class="h-regions">{"".join(o)}</div></div></section>\n')


def construire(d, url_exemple, c=None, bassins=(), meilleurs=None):
    """La page d'accueil. `url_exemple` : la fiche que montre « Ce que vous dit chaque fiche » ; `c` : classement.calculer (D045) ;
    `bassins` : donnees.vue de chaque bassin publié (D109) ; `meilleurs` : (classement fusionné, palmarès de chaque bassin publié),
    pour les meilleurs mouillages du monde (à défaut, ceux de `c`)."""
    c = c or classement.VIDE
    cm, palmares = meilleurs or (c, [c.get("palmares", [])])
    modele = (ICI / "pages/accueil.html").read_text(encoding="utf-8")
    icones.ensure_files(icones_du_modele(modele) | {"star", "anchor"})
    relatif = f"/{donnees.LANGUE}/"
    url = f"{SITE_URL}{relatif}"
    vues = list(bassins) or [dict(d, bassin=d.get("bassin") or donnees.B)]
    P = contexte(dict(d, lieux=[x for v in vues for x in v["lieux"]]))  # les photos des escales de tous les bassins publiés
    monde = {k: sum(donnees.totaux(v)[k] for v in vues) for k in ("mouillages", "bouees", "ports")}  # tous les bassins, sans compter les pays
    description = DESCRIPTION.format(n=sum(donnees.totaux(v)["lieux"] for v in vues), ou=ou(vues))

    def page(apercu):
        sauf = set()
        mosaique, premiere, largeurs, taille = bloc_heros(d, c, P, apercu, sauf)
        destinations = bloc_destinations(d, c, P, apercu, sauf, vues)
        tops, liste = bloc_tops(d, cm, P, apercu, sauf, palmares)
        valeurs = {"bassins_ou": ou(vues), "n_mouillages": monde["mouillages"], "n_ports": monde["ports"],
                   "bouees": f'\n        <li>{donnees.nombre(monde["bouees"], donnees.BOUEES)}</li>' if monde["bouees"] else "",
                   "mosaique": mosaique, "destinations": destinations, "bassins": bloc_bassins(bassins), "index_regions": bloc_index(vues), "tops": tops, "classements": bloc_classements(vues),
                   "photo_fiche": bloc_fiche(d, P, apercu), "portrait": portrait(apercu), "url_exemple": url_exemple,
                   "rose": rose(set(donnees.B["textes"]["rose_exemple"]["secteurs"]), donnees.B["textes"]["rose_exemple"]["texte"])}
        return remplir(modele, valeurs), premiere, largeurs, taille, liste

    contenu, premiere, largeurs, taille, liste = page(False)
    contenu_apercu = page(True)[0]
    page_web = {"@type": "WebPage", "@id": url, "url": url, "name": TITRE, "description": description, "inLanguage": donnees.LANGUE,
                "isPartOf": {"@id": f"{SITE_URL}/#site"}, "about": {"@type": "Place", "name": donnees.NOM_BASSIN, "description": donnees.ETENDUE_MAJ}}
    graphe = noeuds_site() + [page_web]
    if liste:
        graphe.append({"@type": "ItemList", "@id": f"{url}#mieux-notes", "name": "Les mouillages les mieux notés du monde",
                       "itemListOrder": "https://schema.org/ItemListOrderDescending", "numberOfItems": len(liste), "itemListElement": liste})
    meta_image = ""
    if premiere:
        partage = max(w for w in largeurs if w <= 1440)  # l'image de partage et le préchargement du héros (LCP)
        page_web["primaryImageOfPage"] = f"{SITE_URL}{premiere}-{partage}.webp"
        srcset = ", ".join(f"{premiere}-{w}.webp {w}w" for w in largeurs)
        meta_image = (f'<meta property="og:image" content="{SITE_URL}{premiere}-{partage}.webp">\n<meta name="twitter:card" content="summary_large_image">\n'
                      f'<link rel="preload" as="image" href="{premiere}-{partage}.webp" imagesrcset="{srcset}" imagesizes="{taille}">')
    return {
        "nom": "accueil", "chemin": f"{donnees.LANGUE}/index.html", "url": url, "relatif": relatif,
        "titre": TITRE, "titre_apercu": "Accueil Portolea", "description": description, "json_ld": json_ld(graphe),
        "meta_image": meta_image, "contenu": contenu, "contenu_apercu": contenu_apercu, "symboles": "",
        "scripts": ["site.js", "accueil.js"], "index": True,
    }
