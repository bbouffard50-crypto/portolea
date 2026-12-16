"""Bourse aux équipiers, lot 7 (D120, parcours P4, P5, M1, M2) : missions et emplois en mer, côté pro.

Trois pages par langue, pilotées par missions.js depuis la base (migration 034) :
- /{lg}/emplois-en-mer/ : les missions ouvertes (convoyages, skippers, emplois à bord), ouverte aux moteurs.
- /{lg}/emplois-en-mer/mission/{id}-{titre}/ : une page par langue sert toutes les missions (réécriture 200) ; le balisage
  JobPosting est écrit par missions.js ; hors moteurs jusqu'aux pages statiques (lot 8), comme les annonces.
- /{lg}/emplois-en-mer/publier/ : le formulaire ; compte exigé.
Portolea n'encaisse rien ; candidature réservée aux profils vérifiés qui ont les diplômes demandés, lus sur leur appareil.
"""
import page_compte
import page_equipiers
from composants import SITE_URL, e, icones, json_ld, noeuds_site, typo

LG = page_equipiers.LG
CHEMIN = f"/{LG}/emplois-en-mer/"
MISSION = f"{CHEMIN}mission/"
PUBLIER = f"{CHEMIN}publier/"
GENRES = (("convoyage", "Convoyage"), ("skipper", "Skipper pour une croisière"), ("emploi", "Emploi à bord"))
POSTES = (("skipper", "Skipper"), ("capitaine", "Capitaine"), ("second", "Second"), ("matelot", "Matelot"), ("hotesse", "Hôtesse ou steward"),
          ("cuisinier", "Cuisinier"), ("mecanicien", "Mécanicien"), ("moniteur", "Moniteur"), ("convoyeur", "Convoyeur"))
CONTRATS = (("mission", "Mission"), ("saison", "Saison"), ("cdd", "Contrat à durée déterminée"), ("cdi", "Contrat à durée indéterminée"))
UNITES = (("jour", "par jour"), ("semaine", "par semaine"), ("mois", "par mois"), ("mission", "pour la mission"))
DIPLOMES = (("permis_cotier", "Permis côtier"), ("permis_hauturier", "Permis hauturier"), ("crr", "CRR (radio)"), ("stcw", "STCW"),
            ("yachtmaster", "Yachtmaster"), ("premiers_secours", "Premiers secours"), ("plongee", "Niveau de plongée"))


def _racine(config, vue, contenu):
    """Même racine que la bourse : equipiers.js (chargé avant) prête l'index des lieux et ses outils à missions.js."""
    return (f'<link rel="stylesheet" href="/assets/equipiers.css?v={page_compte.VERSION}">'
            f'<div class="s-contenu q-bourse q-missions" data-vue="{vue}" data-supabase-url="{e(config["url"])}" data-supabase-cle="{e(config["cle"])}" '
            f'data-index="/assets/recherche.json">{contenu}</div>')


def _options(paires, vide=False):
    return ('<option value="">—</option>' if vide else "") + "".join(f'<option value="{v}">{e(t)}</option>' for v, t in paires)


def liste(config):
    filtre = f'<select class="n-champ__saisie" id="q-m-genre" name="genre">{_options(GENRES, True)}</select>'
    return _racine(config, "missions", "".join([
        '<h1 class="t-h1">Emplois en mer&nbsp;: convoyages, skippers, équipages</h1>',
        '<p class="t-lead">Missions payées publiées par des loueurs, des propriétaires et des chantiers. Postulez avec votre profil '
        'd’équipier&nbsp;: vos diplômes sont lus sur votre téléphone, Portolea ne garde que la date de lecture.</p>',
        f'<p class="k-actions"><a class="n-btn n-btn--primaire" href="{PUBLIER}">Publier une mission</a>'
        f'<a class="n-btn n-btn--secondaire" href="/{LG}/compte/#equipier">Mon profil d’équipier</a></p>',
        f'<form class="k-form q-filtres" data-filtres>{page_compte.champ("q-m-genre", "Type", filtre)}</form>',
        '<p class="t-petit" data-compte aria-live="polite"></p><ol class="q-liste" data-missions></ol>',
        f'<p class="t-petit">Pour embarquer en partageant les frais, sans salaire, voyez la <a href="{page_equipiers.CHEMIN}">bourse aux équipiers</a>.</p>',
        '<p class="t-petit q-avertissement">Missions publiées par leurs auteurs&nbsp;: Portolea ne vérifie ni l’employeur ni le contrat, '
        'et n’encaisse rien. Ne payez jamais pour obtenir un emploi.</p>']))


def mission(config):
    return _racine(config, "mission", "".join([
        f'<p class="q-retour"><a href="{CHEMIN}">{icones.svg("arrow-left")}Toutes les missions</a></p>',
        '<p class="p-attente" data-etat="attente">Chargement de la mission…</p>',
        '<section data-etat="introuvable" hidden><h1 class="t-h1">Cette mission n’existe plus</h1>',
        f'<p class="t-lead">Elle a été pourvue ou retirée.</p><p><a class="n-btn n-btn--secondaire" href="{CHEMIN}">Voir les missions ouvertes</a></p></section>',
        '<article class="q-annonce" data-etat="mission" hidden><header class="q-annonce__tete"><p class="t-petit" data-genre></p>',
        '<h1 class="t-h1" data-titre></h1><p class="t-lead" data-resume></p><p class="n-alerte" data-pourvue hidden></p></header>',
        '<dl class="q-fiche" data-fiche></dl><section class="q-bloc" data-bloc-texte hidden><h2 class="t-h2">La mission</h2><p class="q-texte" data-texte></p></section>',
        '<section class="q-auteur"><p class="q-auteur__nom" data-employeur></p>',
        f'<button class="n-btn n-btn--primaire n-btn--large" type="button" data-postuler>{icones.svg("send")}<span>Postuler</span></button>',
        '<p class="t-petit">Gratuit. Votre profil d’équipier accompagne la candidature&nbsp;; votre e-mail reste caché.</p></section>',
        f'<p><button class="n-btn n-btn--discret" type="button" data-signaler>{icones.svg("flag")}Signaler la mission</button></p></article>',
        '<dialog class="q-dialogue" data-dialogue-postuler aria-labelledby="q-t-postuler"><form method="dialog" class="k-form" data-form-postuler>',
        '<h2 class="t-h2" id="q-t-postuler">Postuler</h2>',
        f'<p data-postuler-etat="connexion" hidden>Connectez-vous pour postuler&nbsp;: <a href="/{LG}/compte/connexion/">se connecter ou créer un compte</a>.</p>',
        f'<p data-postuler-etat="verifier" hidden>Faites d’abord lire votre pièce d’identité et les diplômes demandés dans '
        f'<a href="/{LG}/compte/#equipier">Mon profil d’équipier</a>&nbsp;: la photo est lue sur votre téléphone, rien n’est envoyé.</p>',
        '<div data-postuler-etat="formulaire" hidden>',
        page_compte.champ("q-postuler-texte", "Votre message", '<textarea class="n-champ__saisie" id="q-postuler-texte" name="message" maxlength="1000" rows="6" required></textarea>',
                          "Vos expériences utiles pour cette mission, vos disponibilités."),
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit" value="envoyer">Envoyer ma candidature</button>'
        '<button class="n-btn n-btn--discret" type="button" data-fermer>Annuler</button></div></div>',
        f'<p data-postuler-etat="envoye" hidden>Candidature envoyée. Suivez-la dans <a href="/{LG}/compte/#annonces">Mes annonces</a>&nbsp;; '
        'l’auteur vous écrit par la messagerie s’il la retient.</p></form></dialog>',
        page_equipiers.signalement("Signaler cette mission")]))


def publier(config):
    texte = '<input class="n-champ__saisie" id="{0}" name="{1}" type="text" list="q-lieux" autocomplete="off" maxlength="160" placeholder="Port ou mouillage"{2}>'
    diplomes = "".join(page_compte.case(f"diplome_{k}", e(v)) for k, v in DIPLOMES)
    return _racine(config, "publier-mission", "".join([
        f'<p class="q-retour"><a href="{CHEMIN}">{icones.svg("arrow-left")}Toutes les missions</a></p>',
        '<h1 class="t-h1" data-titre-page>Publier une mission</h1>',
        '<p class="t-lead">Un convoyage, une croisière avec skipper, un poste à bord&nbsp;: les marins vérifiés postulent avec leur profil.</p>',
        f'<div class="v-etat" data-etat="attente" hidden><p>{icones.svg("loader")} Un instant…</p></div>',
        '<div class="v-etat" data-etat="demo" hidden><p>La connexion n’est pas encore activée sur ce site de test.</p></div>',
        '<div class="v-etat" data-etat="connexion" hidden><p>Connectez-vous pour publier une mission.</p><ul class="k-fournisseurs" role="list" data-fournisseurs-liste></ul></div>',
        '<form class="k-form q-form" data-etat="formulaire" data-form-mission hidden novalidate>',
        '<fieldset class="k-groupe"><legend class="t-h3">La mission</legend><div class="k-grille">',
        page_compte.champ("q-m-g", "Type", f'<select class="n-champ__saisie" id="q-m-g" name="genre">{_options(GENRES)}</select>'),
        page_compte.champ("q-m-p", "Poste", f'<select class="n-champ__saisie" id="q-m-p" name="poste">{_options(POSTES)}</select>'),
        "</div>",
        page_compte.champ("q-m-t", "Titre", '<input class="n-champ__saisie" id="q-m-t" name="titre" type="text" minlength="5" maxlength="120" required>',
                          "Par exemple&nbsp;: « Convoyage d’un catamaran de 45 pieds, Le Marin → Grenade »."),
        '<div data-entreprise hidden>' + page_compte.case("pour_entreprise", "Publier au nom de mon entreprise") + "</div></fieldset>",
        '<fieldset class="k-groupe"><legend class="t-h3">Où et quand</legend><div class="k-grille">',
        page_compte.champ("q-m-d", "Port de départ ou d’embarquement", texte.format("q-m-d", "depart", " required")),
        page_compte.champ("q-m-a", "Port d’arrivée <span class=\"t-petit\">(convoyage)</span>", texte.format("q-m-a", "arrivee", "")),
        page_compte.champ("q-m-debut", "Début", '<input class="n-champ__saisie" id="q-m-debut" name="date_debut" type="date" required>'),
        page_compte.champ("q-m-fin", "Fin <span class=\"t-petit\">(facultatif)</span>", '<input class="n-champ__saisie" id="q-m-fin" name="date_fin" type="date">'),
        page_compte.champ("q-m-v", "Candidatures jusqu’au", '<input class="n-champ__saisie" id="q-m-v" name="valide_jusqu" type="date" required>',
                          "Au plus tard le jour du début, dans quatre mois au plus."),
        '</div><datalist id="q-lieux"></datalist></fieldset>',
        '<fieldset class="k-groupe"><legend class="t-h3">Rémunération et contrat</legend><div class="k-grille">',
        page_compte.champ("q-m-min", "De", '<input class="n-champ__saisie" id="q-m-min" name="remuneration_min" type="number" min="0" step="1" inputmode="numeric">'),
        page_compte.champ("q-m-max", "À", '<input class="n-champ__saisie" id="q-m-max" name="remuneration_max" type="number" min="0" step="1" inputmode="numeric">'),
        page_compte.champ("q-m-dev", "Devise", f'<select class="n-champ__saisie" id="q-m-dev" name="devise">{"".join(f"<option>{d}</option>" for d in page_equipiers.DEVISES)}</select>'),
        page_compte.champ("q-m-u", "Unité", f'<select class="n-champ__saisie" id="q-m-u" name="unite">{_options(UNITES)}</select>'),
        page_compte.champ("q-m-c", "Contrat", f'<select class="n-champ__saisie" id="q-m-c" name="contrat">{_options(CONTRATS)}</select>'),
        "</div></fieldset>",
        f'<fieldset class="k-groupe q-postes-regate"><legend class="t-h3">Diplômes demandés</legend>{diplomes}'
        '<p class="t-petit">Seuls les marins dont ces diplômes ont été lus sur leur appareil, et pas expirés, peuvent postuler.</p></fieldset>',
        page_compte.champ("q-m-texte", "Description", '<textarea class="n-champ__saisie" id="q-m-texte" name="texte" maxlength="3000" rows="8"></textarea>',
                          "Bateau, programme, conditions (vol retour, repas, logement). Pas de numéro ni d’e-mail&nbsp;: les marins postulent par Portolea. "
                          "Pas de critère d’âge ni de genre."),
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<p class="k-actions"><button class="n-btn n-btn--primaire n-btn--large" type="submit" data-publier>Publier la mission</button></p></form>',
        '<div class="v-etat" data-etat="publiee" hidden><p class="n-alerte n-alerte--succes">Mission publiée.</p>',
        f'<p class="k-actions"><a class="n-btn n-btn--primaire" data-voir href="#">Voir la mission</a>'
        f'<a class="n-btn n-btn--secondaire" href="/{LG}/compte/#annonces">Mes missions et candidatures</a></p></div>']))


def construire():
    config = page_compte.configuration()
    graphe = noeuds_site()
    scripts = ["site.js", "carte.js", "equipiers.js", "missions.js"]

    def page(nom, chemin, titre, description, contenu, index, sc=scripts):
        return {"nom": nom, "chemin": chemin.strip("/") + "/index.html", "url": f"{SITE_URL}{chemin}", "titre": titre, "description": description,
                "json_ld": json_ld(graphe), "contenu": typo(contenu), "contenu_apercu": None, "symboles": "", "scripts": sc,
                "index": False, "noindex": not index}
    return [
        page("missions", CHEMIN, "Emplois en mer : convoyages, skippers, équipages | Portolea",
             "Missions payées de convoyage, de skipper et emplois à bord, publiées par des loueurs et des propriétaires. "
             "Postulez avec votre profil d’équipier vérifié.", liste(config), True),
        page("missions-mission", MISSION, "Mission | Portolea", "Une mission de la bourse aux équipiers de Portolea.", mission(config), False),
        page("missions-publier", PUBLIER, "Publier une mission | Portolea", "Publiez un convoyage, une croisière avec skipper ou un poste à bord.",
             publier(config), False, ["site.js", "avis.js", "carte.js", "equipiers.js", "missions.js"])]


def regles_hebergeur(fichiers):
    """Une page de mission par langue sert toutes les missions : réécriture 200, hors moteurs (comme les annonces)."""
    import i18n  # noqa: PLC0415
    redirections, entetes = [], []
    for lg in i18n.LANGUES:
        base = i18n.prefixe("emplois-en-mer", lg)  # lot 8 : segment traduit (/en/yacht-crew-jobs/…)
        cible = f"{base}mission/" if f"{base[1:]}mission/index.html" in fichiers else MISSION
        redirections.append(f"{base}mission/* {cible} 200")
        entetes.append(f"{base}mission/*\n  X-Robots-Tag: noindex")
    return "\n".join(redirections) + "\n", "\n".join(entetes) + "\n"
