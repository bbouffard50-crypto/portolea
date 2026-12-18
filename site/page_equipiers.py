"""Bourse aux équipiers (D120, lot 2) : la recherche par trajet, la page d'une annonce, la publication.

Trois pages par langue, pilotées par equipiers.js depuis la base (migration 029) :
- /{lg}/equipiers/ : recherche par départ, arrivée et dates, liste et carte des trajets ; ouverte aux moteurs (texte d'accueil).
- /{lg}/equipiers/annonce/{id}-{trajet}/ : une seule page par langue sert toutes les annonces (réécriture 200, comme les
  itinéraires partagés, D048) ; hors moteurs jusqu'aux pages statiques par annonce (lot 8).
- /{lg}/equipiers/publier/ : le formulaire, pré-rempli depuis Mes bateaux (028) ou un itinéraire enregistré ; compte exigé.
Partage des frais sans bénéfice, rien n'est payé par Portolea ; contrôle des annonces par règles, sans IA (029).
"""
import csv
import json

import donnees
import i18n
import page_compte
from composants import SITE_URL, e, icones, json_ld, noeuds_site, typo

LG = donnees.LANGUE
CHEMIN = f"/{LG}/equipiers/"
ANNONCE = f"{CHEMIN}annonce/"
PUBLIER = f"{CHEMIN}publier/"
MEMBRE = f"{CHEMIN}membre/"
FOND = "/assets/carte/monde.pmtiles"
SENS = (("equipiers", "Un bateau cherche des équipiers"), ("embarquement", "Un équipier cherche un bateau"))
EXPERIENCES = (("aucune", "Aucune expérience demandée"), ("navigue", "A déjà navigué"), ("quarts", "Sait tenir un quart de nuit"),
               ("confirme", "Équipier confirmé"))
LANGUES_BORD = (("fr", "Français"), ("en", "Anglais"), ("es", "Espagnol"), ("de", "Allemand"), ("it", "Italien"), ("pl", "Polonais"),
                ("nl", "Néerlandais"), ("pt", "Portugais"))
DEVISES = ("EUR", "USD", "XCD", "GBP", "CHF", "PLN")
POSTES_REGATE = (("barreur", "Barreur"), ("tacticien", "Tacticien"), ("navigateur", "Navigateur"), ("regleur", "Régleur"), ("piano", "Piano"),
                 ("embraqueur", "Embraqueur"), ("numero_un", "Numéro un (avant)"), ("mat", "Mât"), ("equipier", "Équipier polyvalent"))  # 033
POSTES = ("Nourriture et eau", "Gasoil", "Bouées et mouillages payants", "Clearance et taxes de parc")
# Les règles de 029 (annonce_controle), dites au membre avant qu'il écrive : la base refuse, la page explique.
REGLES = ("Pas de critère d’âge ni de genre : vous choisissez ensuite qui vous rencontrez.",
          "Pas d’acompte : la caisse de bord se règle à bord, à la fin du voyage.",
          "Pas de numéro, d’e-mail ni de lien dans le texte : les membres s’écrivent par Portolea.",
          "Partage des frais sans bénéfice : la caisse couvre le voyage, pas une rémunération.")
CONSEILS = ("Rencontrez-vous avant de dire oui, en vrai ou en visio.",
            "Ne payez jamais d’acompte : une annonce qui en demande un est contraire aux règles de Portolea, signalez-la.",
            "Prévenez un proche du trajet, du nom du bateau et des dates.")


def _racine(config, vue, contenu):
    return (f'<link rel="stylesheet" href="/assets/equipiers.css?v={page_compte.VERSION}">'
            f'<div class="s-contenu q-bourse" data-vue="{vue}" data-supabase-url="{e(config["url"])}" data-supabase-cle="{e(config["cle"])}" '
            f'data-index="/assets/recherche.json" data-fond="{FOND}" data-polices="/assets/carte/polices/">{contenu}</div>')


def canaux():
    """assets/canaux-bourse.json : groupes et canaux d'équipiers par bassin (data/ref/canaux-bourse.csv, recensés le 15/12/2026),
    pour le partage fait par le membre lui-même (D120 lot 5 ; Portolea ne publie rien sur Facebook)."""
    with open(donnees.RACINE / "data/ref/canaux-bourse.csv", encoding="utf-8") as f:
        return json.dumps([{"b": x["bassin"], "z": x["sous_zone"], "c": x["canal"], "n": x["nom"], "u": x["url"], "l": x["langue"],
                            "p": x["visibilite"] == "Private"} for x in csv.DictReader(f)], ensure_ascii=False, separators=(",", ":"))


def partage():
    """Le bloc « Partager dans les groupes » : texte prêt à coller, groupes du bassin, canal Telegram (equipiers.js)."""
    return "".join([
        '<section class="q-partage" data-partage hidden><h2 class="t-h3">Partager dans les groupes de la zone</h2>',
        '<p class="t-petit">Portolea ne publie rien sur Facebook&nbsp;: copiez le texte, ouvrez le groupe, collez-le. '
        'Respectez les règles de chaque groupe. Votre annonce part aussi sur le canal Telegram de Portolea si votre profil est vérifié.</p>',
        '<textarea class="n-champ__saisie" rows="5" readonly data-partage-texte aria-label="Texte à coller"></textarea>',
        '<ul class="q-groupes" data-partage-groupes></ul></section>'])


def _conseils():
    return ('<aside class="q-conseils"><h2 class="t-h3">' + icones.svg("shield-check") + 'Avant d’embarquer</h2><ul>'
            + "".join(f"<li>{t}</li>" for t in CONSEILS) + "</ul></aside>")


MAILLAGE = "<!--maillage-bourse-->"


def liste(config):
    sens = "".join(f'<label class="q-filtre"><input type="radio" name="sens" value="{v}"><span>{e(t)}</span></label>' for v, t in SENS)
    return _racine(config, "liste", "".join([
        '<header class="q-tete"><h1 class="t-h1">Bourse aux équipiers : trouver un bateau, un équipier</h1>',
        '<p class="t-lead">Cherchez par trajet complet&nbsp;: le port de départ, le port d’arrivée et vos dates.</p>',
        f'<p class="k-actions"><a class="n-btn n-btn--primaire" href="{PUBLIER}">{icones.svg("plus")}Publier une annonce</a></p></header>',
        '<form class="q-recherche" data-recherche role="search">',
        '<div class="n-champ"><label class="n-champ__label" for="q-depart">Départ</label>'
        '<input class="n-champ__saisie" id="q-depart" name="depart" type="search" list="q-lieux" autocomplete="off" placeholder="Port, mouillage ou île"></div>',
        '<div class="n-champ"><label class="n-champ__label" for="q-arrivee">Arrivée</label>'
        '<input class="n-champ__saisie" id="q-arrivee" name="arrivee" type="search" list="q-lieux" autocomplete="off" placeholder="Port, mouillage ou île"></div>',
        '<div class="n-champ"><label class="n-champ__label" for="q-du">Du</label><input class="n-champ__saisie" id="q-du" name="du" type="date"></div>',
        '<div class="n-champ"><label class="n-champ__label" for="q-au">Au</label><input class="n-champ__saisie" id="q-au" name="au" type="date"></div>',
        f'<button class="n-btn n-btn--primaire" type="submit">{icones.svg("search")}Chercher</button>',
        f'<fieldset class="q-filtres"><legend class="t-petit">Annonces</legend><label class="q-filtre"><input type="radio" name="sens" value="" checked><span>Toutes</span></label>{sens}</fieldset>',
        '<datalist id="q-lieux"></datalist></form>',
        '<p class="t-petit q-compte" data-compte aria-live="polite"></p>',
        f'<p class="q-alerte" data-alerte hidden><button class="n-btn n-btn--secondaire" type="button">{icones.svg("bell")}'
        '<span>M’alerter des nouvelles annonces sur ce trajet</span></button> <span class="t-petit" data-alerte-retour></span></p>',
        '<div class="q-resultats"><ol class="q-annonces" data-annonces></ol>',
        '<div class="q-carte" id="q-carte" aria-label="Carte des trajets"></div></div>',
        '<p class="t-petit q-note">Rond blanc&nbsp;: départ. Rond plein&nbsp;: arrivée. Les trajets sont tracés en ligne droite, '
        'd’un port à l’autre&nbsp;: ce n’est pas une route à suivre.</p>',
        '<p class="q-vide" data-vide hidden>Aucune annonce sur ce trajet pour l’instant. '
        f'<a href="{PUBLIER}">Publiez la vôtre</a>&nbsp;: les membres qui partent sur ce trajet la verront.</p>',
        f'<p class="q-lien-regates">{icones.svg("sailboat")} <a href="/{LG}/regates/">Courir une régate&nbsp;: les équipages régate par régate</a></p>',  # lot 6
        f'<p class="q-lien-regates">{icones.svg("ship")} <a href="/{LG}/emplois-en-mer/">Missions payées&nbsp;: convoyages, skippers, emplois à bord</a></p>',  # lot 7
        '<section class="q-bloc q-equipiers" data-bloc-equipiers hidden><h2 class="t-h2">Équipiers disponibles</h2>',
        '<p>Des membres qui ont ouvert leur profil à la bourse. Écrivez-leur quand votre trajet leur correspond.</p>',
        '<ul class="q-equipiers__liste" data-equipiers></ul></section>',
        MAILLAGE,  # D126 : « Trouver un embarquement », rempli par build.py une fois les pages de zone construites
        '<section class="q-bloc"><h2 class="t-h2">Comment ça marche</h2><ol class="q-etapes">',
        '<li><strong>Le skipper publie son trajet</strong>, ses dates, les places libres et la caisse de bord, poste par poste.</li>',
        '<li><strong>L’équipier publie ses disponibilités</strong>&nbsp;: les zones, les dates, son expérience.</li>',
        '<li><strong>Chacun écrit à l’autre par Portolea</strong>&nbsp;: les numéros et les e-mails restent cachés.</li>',
        '<li><strong>La caisse se règle à bord</strong>, à la fin du voyage&nbsp;: Portolea ne touche jamais l’argent des voyages.</li></ol></section>',
        '<section class="q-bloc"><h2 class="t-h2">Les règles des annonces</h2><ul>' + "".join(f"<li>{t}</li>" for t in REGLES) + "</ul></section>",
        _conseils()]))


def annonce(config):
    return _racine(config, "annonce", "".join([
        f'<p class="q-retour"><a href="{CHEMIN}">{icones.svg("arrow-left")}Toutes les annonces</a></p>',
        '<p class="p-attente" data-etat="attente">Chargement de l’annonce…</p>',
        '<section data-etat="introuvable" hidden><h1 class="t-h1">Cette annonce n’existe plus</h1>',
        '<p class="t-lead">Elle a été retirée par son auteur, ou elle est passée depuis plus de trois mois.</p>',
        f'<p><a class="n-btn n-btn--secondaire" href="{CHEMIN}">Voir les annonces ouvertes</a></p></section>',
        '<article class="q-annonce" data-etat="annonce" hidden>',
        '<header class="q-annonce__tete"><p class="q-sens" data-sens></p><p class="t-petit" data-publiee></p>',
        '<h1 class="t-h1" data-titre></h1><p class="t-lead" data-dates></p><p class="q-regate-annonce" data-regate hidden></p>'
        '<p class="n-alerte" data-pourvue hidden></p></header>',
        '<div class="q-annonce__corps"><div class="q-annonce__principal">',
        '<section class="q-bloc" data-bloc-texte hidden><h2 class="t-h2">Le mot de l’auteur</h2><p class="q-texte" data-texte></p></section>',
        '<section class="q-bloc"><h2 class="t-h2">Le trajet</h2><ol class="q-trajet" data-trajet></ol>',
        '<p class="t-petit">Chaque escale ouvre sa fiche Portolea. Le skipper peut changer le programme selon la météo.</p>',
        '<div class="q-carte q-carte--annonce" id="q-carte" aria-label="Carte du trajet"></div></section>',
        '<section class="q-bloc" data-bloc-caisse hidden><h2 class="t-h2">La caisse de bord</h2>',
        '<p>Chacun paie sa part des frais du voyage, rien de plus. Le propriétaire ne gagne pas d’argent sur la caisse.</p>',
        '<table class="q-caisse"><thead><tr><th scope="col">Poste</th><th scope="col">Par jour et par personne</th></tr></thead>'
        '<tbody data-caisse></tbody><tfoot><tr><th scope="row">Total</th><td data-caisse-total></td></tr></tfoot></table>',
        '<p class="t-petit">Pas dans la caisse&nbsp;: votre vol, vos repas au restaurant, votre assurance. Réglée à bord, à la fin du voyage.</p>',
        f'<p class="n-alerte n-alerte--attention">{icones.svg("triangle-alert")}<span>Ne payez jamais d’acompte avant d’avoir rencontré le skipper. '
        'Une annonce qui en demande un est contraire aux règles de Portolea&nbsp;: signalez-la.</span></p></section>',
        '<section class="q-bloc"><h2 class="t-h2">Le bateau et l’équipage</h2><dl class="q-fiche" data-fiche></dl></section>',
        "</div>",
        '<aside class="q-annonce__cote"><section class="q-auteur"><p class="q-auteur__nom" data-auteur></p><p class="t-petit" data-auteur-depuis></p>',
        '<p class="t-petit" data-auteur-note hidden></p><ul class="q-badges" data-auteur-papiers></ul>',
        '<p class="t-petit" data-auteur-declare>Expérience déclarée par le membre, non vérifiée par Portolea. Papiers lus sur l’appareil '
        'du membre, sans contrôle du document par Portolea.</p>',
        '<p class="t-petit"><a data-auteur-profil hidden href="#">Voir son profil d’équipier</a></p>',
        f'<button class="n-btn n-btn--primaire n-btn--large" type="button" data-ecrire>{icones.svg("message-circle")}<span data-ecrire-texte>Écrire</span></button>',
        '<p class="t-petit">Votre numéro et votre e-mail restent cachés. Seuls les profils vérifiés écrivent.</p></section>',
        f'<div class="k-actions q-annonce__actions"><button class="n-btn n-btn--secondaire" type="button" data-partager>{icones.svg("share-2")}Partager l’annonce</button>',
        f'<button class="n-btn n-btn--discret" type="button" data-signaler>{icones.svg("flag")}Signaler l’annonce</button></div>',
        partage(), _conseils(), "</aside></div>",
        f'<p class="t-petit q-avertissement">{icones.svg("triangle-alert")}<span>Annonce publiée par un membre&nbsp;: Portolea ne vérifie ni le '
        'bateau ni le programme. Distances et escales sont indicatives, non destinées à la navigation&nbsp;; consultez toujours '
        'les cartes et les bulletins officiels.</span></p>',
        "</article>",
        signalement("Signaler cette annonce"),
        dialogue_ecrire()]))


def signalement(titre):
    """Signaler une annonce ou un profil (DSA) : la file des signalements de 004, objet annonce ou equipier (029, 030)."""
    return "".join([
        '<dialog class="q-dialogue" data-dialogue-signaler aria-labelledby="q-t-signaler"><form method="dialog" class="k-form" data-form-signaler>',
        f'<h2 class="t-h2" id="q-t-signaler">{titre}</h2>',
        page_compte.champ("q-motif", "Ce qui ne va pas", '<select class="n-champ__saisie" id="q-motif" name="motif" required>'
                          '<option value="illegal">Contenu illégal ou contraire aux règles (acompte, critère d’âge ou de genre)</option>'
                          '<option value="faux">Faux ou trompeur</option><option value="publicite">Publicité ou annonce commerciale</option>'
                          '<option value="injurieux">Propos injurieux</option><option value="donnees_personnelles">Données personnelles</option>'
                          '<option value="autre">Autre</option></select>'),
        page_compte.champ("q-signal-texte", "Précisions <span class=\"t-petit\">(facultatif)</span>",
                          '<textarea class="n-champ__saisie" id="q-signal-texte" name="texte" maxlength="1000" rows="3"></textarea>'),
        '<div class="n-champ" data-signal-email hidden><label class="n-champ__label" for="q-signal-email">Votre e-mail, pour la réponse</label>'
        '<input class="n-champ__saisie" id="q-signal-email" name="email" type="email" maxlength="200"></div>',
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit" value="envoyer">Envoyer le signalement</button>'
        '<button class="n-btn n-btn--discret" type="button" data-fermer>Annuler</button></div></form></dialog>'])


def dialogue_ecrire():
    """Écrire à l'auteur d'une annonce ou à un équipier (D120 lot 3, migration 030 : ecrire_a). Compte et profil vérifié exigés."""
    lg = donnees.LANGUE
    return "".join([
        '<dialog class="q-dialogue" data-dialogue-ecrire aria-labelledby="q-t-ecrire"><form method="dialog" class="k-form" data-form-ecrire>',
        '<h2 class="t-h2" id="q-t-ecrire">Écrire à <span data-ecrire-a></span></h2>',
        f'<p data-ecrire-etat="connexion" hidden>Connectez-vous pour écrire&nbsp;: <a href="/{lg}/compte/connexion/" data-connexion>se connecter ou créer un compte</a>.</p>',
        f'<p data-ecrire-etat="verifier" hidden>Seuls les profils vérifiés écrivent aux membres. Faites lire votre pièce d’identité dans '
        f'<a href="/{lg}/compte/#equipier">Mon profil d’équipier</a>&nbsp;: la photo est lue sur votre téléphone, rien n’est envoyé.</p>',
        '<div data-ecrire-etat="formulaire" hidden>',
        page_compte.champ("q-ecrire-texte", "Votre message", '<textarea class="n-champ__saisie" id="q-ecrire-texte" name="texte" maxlength="2000" rows="6" required></textarea>',
                          "Présentez-vous, dites ce que vous savez faire à bord et vos questions. La réponse arrive dans vos messages."),
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit" value="envoyer">Envoyer</button>'
        '<button class="n-btn n-btn--discret" type="button" data-fermer>Annuler</button></div></div>',
        '<p data-ecrire-etat="envoye" hidden>Message envoyé. La réponse arrivera dans <a href="#" data-ecrire-fil>vos messages</a>, '
        'et par e-mail si vous l’avez demandé.</p>',
        '</form></dialog>'])


def membre(config):
    """Profil public d'un équipier (A3) : une page par langue sert tous les profils (réécriture 200), hors moteurs (§ 6 Q3)."""
    return _racine(config, "membre", "".join([
        f'<p class="q-retour"><a href="{CHEMIN}">{icones.svg("arrow-left")}Bourse aux équipiers</a></p>',
        '<p class="p-attente" data-etat="attente">Chargement du profil…</p>',
        '<section data-etat="introuvable" hidden><h1 class="t-h1">Ce profil n’est pas public</h1>',
        '<p class="t-lead">Le membre l’a masqué, ou il a supprimé son compte.</p></section>',
        '<article class="q-annonce" data-etat="membre" hidden><header class="q-annonce__tete"><h1 class="t-h1" data-pseudo></h1>',
        '<p class="t-petit" data-depuis></p><p data-note hidden></p></header>',
        '<div class="q-annonce__corps"><div class="q-annonce__principal">',
        '<section class="q-bloc" data-bloc-presentation hidden><h2 class="t-h2">Présentation</h2><p class="q-texte" data-presentation></p></section>',
        '<section class="q-bloc"><h2 class="t-h2">À bord</h2><dl class="q-fiche" data-fiche></dl></section>',
        '<section class="q-bloc"><h2 class="t-h2">Avis croisés</h2><ol class="q-avis" data-avis></ol>',
        '<p class="t-petit">Donnés par les skippers et les équipiers qui ont navigué avec ce membre, en double aveugle&nbsp;: '
        'chacun écrit le sien sans lire celui de l’autre.</p></section>',
        '<section class="q-bloc" data-bloc-annonces hidden><h2 class="t-h2">Ses annonces ouvertes</h2><ul data-annonces-membre></ul></section>',
        '</div><aside class="q-annonce__cote"><section class="q-auteur"><h2 class="t-h3">Papiers lus sur l’appareil</h2>',
        '<ul class="q-badges" data-papiers></ul>',
        '<p class="t-petit">Lus sur le téléphone du membre, qui ne les a jamais envoyés. Portolea ne contrôle pas le document lui-même.</p>',
        f'<button class="n-btn n-btn--primaire n-btn--large" type="button" data-ecrire>{icones.svg("message-circle")}<span data-ecrire-texte>Écrire</span></button></section>',
        f'<button class="n-btn n-btn--discret" type="button" data-signaler>{icones.svg("flag")}Signaler ce profil</button>',
        _conseils(), "</aside></div></article>", signalement("Signaler ce profil"), dialogue_ecrire()]))


def _postes():
    ligne = ('<li class="q-poste"><input class="n-champ__saisie" name="poste_l" type="text" maxlength="40" value="{0}" aria-label="Poste">'
             '<input class="n-champ__saisie" name="poste_m" type="number" min="0" max="300" step="0.5" inputmode="decimal" aria-label="Montant par jour et par personne">'
             '<button class="n-btn n-btn--discret" type="button" data-poste-retirer aria-label="Retirer ce poste">' + icones.svg("x") + "</button></li>")
    return "".join(ligne.format(e(p)) for p in POSTES)


def _bloc_regate():
    """Lot 6 (033) : la régate visée (calendrier relu), les postes à bord, le poids d'équipage de la jauge ; montré seulement
    quand le membre a choisi une annonce de régate (D126)."""
    import evenements  # noqa: PLC0415
    regates = sorted((x for x in evenements.lire() if x["genre"] in ("regate", "course_au_large")), key=lambda x: (x["mois"][0], x["nom"]))
    options = "".join(f'<option value="{e(x["id"])}">{e(x["nom"])}</option>' for x in regates)
    postes = "".join(page_compte.case(f"poste_{k}", v) for k, v in POSTES_REGATE)
    return "".join([
        '<fieldset class="k-groupe q-regate" data-si="regate equipage-regate"><legend class="t-h3">La régate</legend>',
        page_compte.champ("q-regate", "Régate", f'<select class="n-champ__saisie" id="q-regate" name="regate"><option value="">—</option>{options}</select>',
                          "L’annonce paraît aussi sur la page de la régate."),
        f'<fieldset class="q-postes-regate"><legend class="n-champ__label">Postes à bord</legend>{postes}</fieldset>',
        '<div data-si="equipage-regate">',
        page_compte.champ("q-jauge", "Poids d’équipage autorisé par la jauge (kg, total)",
                          '<input class="n-champ__saisie" id="q-jauge" name="jauge_kg" type="number" min="100" max="2000" step="1" inputmode="numeric">',
                          "Une règle de la classe, jamais un critère sur la personne."),
        "</div></fieldset>"])


# Que cherchez-vous ? (D126, 17/12/2026) : six cartes en deux colonnes ; le choix décide du formulaire. Le marin pro rémunéré
# (loueur ou propriétaire qui paie) passe par les missions (034), où un compte entreprise distingue le loueur.
CHOIX = (
    ("Je cherche un bateau", "sailboat", (
        ("equipier", "user", "Embarquer comme équipier", "Je partage les frais du voyage&nbsp;: la caisse de bord."),
        ("pro", "banknote", "Un embarquement payé", "Je suis marin professionnel&nbsp;: skipper, hôte·sse, cuisinier, convoyeur."),
        ("regate", "flag", "Un bateau pour régater", "Je cherche une place à bord pour une régate."))),
    ("Je cherche quelqu’un pour mon bateau", "anchor", (
        ("equipiers", "users", "Des équipiers", "Ils partagent les frais du voyage avec moi."),
        ("marin-pro", "ship-wheel", "Un marin pro rémunéré", "Skipper, hôte·sse, convoyeur&nbsp;: je paie la mission."),
        ("equipage-regate", "flag", "Un équipage pour une régate", "Je complète mon équipage pour une régate."))))
TYPES_BATEAU = (("mono", "Monocoque"), ("cata", "Catamaran"), ("trimaran", "Trimaran"), ("moteur_lent", "Bateau à moteur"))


def _choix():
    colonnes = []
    for titre, icone, cartes in CHOIX:
        liens = "".join(
            f'<li><a class="q-choix__carte" href="{"/" + LG + "/emplois-en-mer/publier/" if v == "marin-pro" else "?pour=" + v}" data-pour="{v}">'
            f'<span class="q-choix__icone">{icones.svg(i)}</span><span class="q-choix__texte"><strong>{t}</strong><span>{d}</span></span>'
            f'{icones.svg("chevron-right")}</a></li>' for v, i, t, d in cartes)
        colonnes.append(f'<section class="q-choix__colonne"><div class="q-choix__illus" aria-hidden="true">{icones.svg(icone)}</div>'
                        f'<h2 class="t-h3">{titre}</h2><ul class="q-choix__cartes">{liens}</ul></section>')
    return ('<div class="q-choix" data-etat="choix"><p class="t-lead">Que cherchez-vous&nbsp;?</p>'
            f'<div class="q-choix__colonnes">{"".join(colonnes)}</div></div>')


def connexion_bourse(quoi):
    """La demande de connexion des pages de la bourse (publier une annonce, une mission) : un encadré, les boutons des
    fournisseurs (avis.js), et la promesse de revenir sur le formulaire."""
    return ('<div class="v-etat q-connexion" data-etat="connexion" hidden>'
            f'<h2 class="t-h3">{icones.svg("log-in")}Connectez-vous pour {quoi}</h2>'
            '<p>Un clic, sans mot de passe&nbsp;: vous revenez ensuite sur ce formulaire. Votre pseudo signe l’annonce, '
            'votre e-mail reste caché.</p><ul class="k-fournisseurs" role="list" data-fournisseurs-liste></ul></div>')


def publier(config):
    experience = "".join(f'<option value="{v}">{e(t)}</option>' for v, t in EXPERIENCES)
    langues = "".join(page_compte.case(f"langue_{v}", e(t)) for v, t in LANGUES_BORD)
    devises = "".join(f'<option value="{d}">{d}</option>' for d in DEVISES)
    types = "".join(f'<option value="{v}">{e(t)}</option>' for v, t in TYPES_BATEAU)
    port = '<input class="n-champ__saisie" id="{0}" name="{1}" type="text" list="q-lieux" autocomplete="off" maxlength="160"{2} placeholder="Port ou mouillage">'
    zone = '<input class="n-champ__saisie" id="{0}" name="{1}" type="text" list="q-zones" autocomplete="off" maxlength="160"{2} placeholder="{3}">'
    demo = '<div class="v-etat" data-etat="demo" hidden><p>La connexion n’est pas encore activée sur ce site de test&nbsp;: les annonces arrivent avec l’ouverture.</p></div>'
    attente = f'<div class="v-etat" data-etat="attente" hidden><p>{icones.svg("loader")} Un instant…</p></div>'
    return _racine(config, "publier", "".join([
        f'<p class="q-retour"><a href="{CHEMIN}">{icones.svg("arrow-left")}Toutes les annonces</a></p>',
        '<h1 class="t-h1" data-titre-page>Publier une annonce</h1>',
        _choix(), attente, demo, connexion_bourse("publier votre annonce"),
        '<form class="k-form q-form" data-etat="formulaire" data-form-annonce hidden novalidate>',
        '<input type="hidden" name="sens" value="equipiers">',
        '<p class="q-pour"><span class="n-badge" data-pour-nom></span> '
        f'<a class="t-petit" href="{PUBLIER}" data-changer>Changer</a></p>',
        # D120 lot 4, rendu visible (D126) : un post déjà écrit remplit le formulaire.
        '<div class="q-import"><p>Votre annonce est déjà écrite sur Facebook, un forum ou un autre site&nbsp;?</p>'
        f'<button class="n-btn n-btn--secondaire" type="button" data-import-ouvrir aria-expanded="false">{icones.svg("download")}Importer son texte</button>',
        '<div class="q-import__corps" data-import hidden>',
        '<p class="t-petit">Collez le texte&nbsp;: Portolea en tire le trajet, les dates et les places. Rien n’est lu sur Facebook&nbsp;; '
        'les numéros, e-mails et liens sont retirés, les membres vous écrivent par Portolea.</p>',
        '<textarea class="n-champ__saisie" name="post" rows="5" maxlength="5000" aria-label="Texte de votre annonce"></textarea>',
        '<p class="k-actions"><button class="n-btn n-btn--primaire" type="button" data-lire-post>Remplir le formulaire</button></p>',
        '<p class="n-alerte" role="status" data-post-retour hidden></p></div></div>',
        _bloc_regate(),
        # Le bateau : saisi ici, enregistré dans Mes bateaux (D126) ; ou un bateau déjà enregistré.
        '<fieldset class="k-groupe" data-si="equipiers equipage-regate"><legend class="t-h3">Le bateau</legend>',
        '<div data-bateaux-existants hidden>',
        page_compte.champ("q-bateau", "Votre bateau", '<select class="n-champ__saisie" id="q-bateau" name="bateau_id"></select>'),
        "</div>",
        '<div data-bateau-nouveau><div class="k-grille">',
        page_compte.champ("q-b-type", "Type", f'<select class="n-champ__saisie" id="q-b-type" name="b_type">{types}</select>'),
        page_compte.champ("q-b-modele", "Modèle", '<input class="n-champ__saisie" id="q-b-modele" name="b_modele" type="text" minlength="2" maxlength="80" '
                          'placeholder="Lagoon 42, Oceanis 46.1…">'),
        page_compte.champ("q-b-longueur", "Longueur (m)", '<input class="n-champ__saisie" id="q-b-longueur" name="b_longueur" type="number" min="4" max="60" step="0.1" inputmode="decimal">'),
        page_compte.champ("q-b-cabines", "Cabines", '<input class="n-champ__saisie" id="q-b-cabines" name="b_cabines" type="number" min="0" max="30" step="1" inputmode="numeric">'),
        page_compte.champ("q-b-annee", "Année", '<input class="n-champ__saisie" id="q-b-annee" name="b_annee" type="number" min="1970" max="2100" step="1" inputmode="numeric">'),
        "</div>",
        page_compte.champ("q-b-photos", "Photos <span class=\"t-petit\">(1 à 5)</span>",
                          '<input class="n-champ__saisie" id="q-b-photos" name="b_photos" type="file" accept="image/*" multiple>',
                          "Allégées dans votre navigateur avant l’envoi. En les publiant, vous en cédez l’usage à Portolea (CGU)."),
        '<ul class="q-photos" data-photos></ul>',
        '<p class="t-petit">Enregistré dans <a href="/fr/compte/#bateaux">Mes bateaux</a>&nbsp;: vous le retrouverez pour vos prochaines annonces.</p>',
        "</div></fieldset>",
        # Le trajet du bateau : ports et dates ; l'itinéraire est facultatif et replié (D126).
        '<fieldset class="k-groupe" data-si="equipiers equipage-regate"><legend class="t-h3">Le trajet</legend><div class="k-grille">',
        page_compte.champ("q-p-depart", "Port de départ", port.format("q-p-depart", "depart", " required")),
        page_compte.champ("q-p-arrivee", "Port d’arrivée", port.format("q-p-arrivee", "arrivee", " required")),
        page_compte.champ("q-p-debut", "Départ le", '<input class="n-champ__saisie" id="q-p-debut" name="date_debut" type="date">'),
        page_compte.champ("q-p-fin", "Arrivée le", '<input class="n-champ__saisie" id="q-p-fin" name="date_fin" type="date">'),
        "</div>",
        page_compte.case("dates_souples", "Dates souples, à quelques jours près"),
        '<details class="q-plus"><summary>Itinéraire et escales <span class="t-petit">(facultatif)</span></summary>',
        '<div class="k-grille q-itineraire" data-itineraires hidden>',
        page_compte.champ("q-itin", "Reprendre un de mes itinéraires", '<select class="n-champ__saisie" id="q-itin" name="itineraire_id"><option value="">—</option></select>',
                          "Départ, arrivée, escales et dates sont remplis depuis l’itinéraire."),
        "</div>",
        '<div class="q-escales"><p class="n-champ__label">Escales</p><ol data-escales></ol>',
        '<div class="q-escale-ajout"><input class="n-champ__saisie" name="escale" type="text" list="q-lieux" autocomplete="off" maxlength="160" '
        'placeholder="Ajouter une escale" aria-label="Ajouter une escale">',
        f'<button class="n-btn n-btn--secondaire" type="button" data-escale-ajouter>{icones.svg("plus")}Ajouter</button></div></div></details>',
        "</fieldset>",
        # L'équipier : une île ou une zone suffit, une période floue aussi (D126).
        '<fieldset class="k-groupe" data-si="equipier pro regate"><legend class="t-h3">Où et quand</legend><div class="k-grille">',
        page_compte.champ("q-z-depart", "Où embarquer", zone.format("q-z-depart", "z_depart", " required", "Une île, une zone ou un port"),
                          "« Martinique » suffit."),
        page_compte.champ("q-z-arrivee", "Où aller <span class=\"t-petit\">(facultatif)</span>", zone.format("q-z-arrivee", "z_arrivee", "", "Peu importe")),
        "</div>",
        '<fieldset class="q-quand"><legend class="n-champ__label">Quand</legend><div class="q-quand__choix" role="radiogroup">',
        '<label class="q-filtre"><input type="radio" name="quand" value="mois" checked><span>Un mois</span></label>',
        '<label class="q-filtre"><input type="radio" name="quand" value="saison"><span>Une saison</span></label>',
        '<label class="q-filtre"><input type="radio" name="quand" value="dates"><span>Des dates précises</span></label></div>',
        '<div class="k-grille">',
        '<div data-quand="mois">' + page_compte.champ("q-q-mois", "Mois", '<input class="n-champ__saisie" id="q-q-mois" name="mois" type="month">') + "</div>",
        '<div data-quand="saison" hidden>' + page_compte.champ("q-q-saison", "Saison", '<select class="n-champ__saisie" id="q-q-saison" name="saison"></select>') + "</div>",
        '<div data-quand="dates" hidden>' + page_compte.champ("q-q-du", "Du", '<input class="n-champ__saisie" id="q-q-du" name="q_du" type="date">') + "</div>",
        '<div data-quand="dates" hidden>' + page_compte.champ("q-q-au", "Au", '<input class="n-champ__saisie" id="q-q-au" name="q_au" type="date">') + "</div>",
        "</div></fieldset></fieldset>",
        '<datalist id="q-lieux"></datalist><datalist id="q-zones"></datalist>',
        '<fieldset class="k-groupe"><legend class="t-h3">L’équipage</legend><div class="k-grille">',
        page_compte.champ("q-places", "Places libres", '<input class="n-champ__saisie" id="q-places" name="places" type="number" min="1" max="20" value="1" required inputmode="numeric">'),
        page_compte.champ("q-experience", "Expérience demandée", f'<select class="n-champ__saisie" id="q-experience" name="experience">{experience}</select>'),
        "</div>",
        f'<fieldset class="q-langues"><legend class="n-champ__label">Langues à bord</legend>{langues}</fieldset>',
        '<p class="t-petit" data-si="pro">Vos diplômes sont lus sur votre téléphone, dans <a href="/fr/compte/#equipier">Mon profil d’équipier</a>&nbsp;: '
        'ils accompagnent votre annonce.</p>',
        "</fieldset>",
        '<details class="k-groupe q-plus" data-si="equipiers equipage-regate"><summary class="t-h3">La caisse de bord <span class="t-petit">(facultatif)</span></summary>',
        '<p class="t-petit">Par jour et par personne. Partage des frais sans bénéfice&nbsp;: les montants s’additionnent tout seuls.</p>',
        f'<ul class="q-postes" data-postes>{_postes()}</ul>',
        f'<p class="k-actions"><button class="n-btn n-btn--discret" type="button" data-poste-ajouter>{icones.svg("plus")}Ajouter un poste</button>',
        f'<label class="q-devise">Devise <select class="n-champ__saisie" name="devise">{devises}</select></label></p>',
        '<p class="q-total" data-total aria-live="polite"></p></details>',
        '<fieldset class="k-groupe"><legend class="t-h3">Votre mot</legend>',
        '<p class="t-petit">Un texte est proposé à partir de vos réponses&nbsp;: adaptez-le, il est à vous.</p>',
        page_compte.champ("q-texte", "Présentez le voyage et ce que vous attendez",
                          '<textarea class="n-champ__saisie" id="q-texte" name="texte" maxlength="2000" rows="7"></textarea>',
                          '<span data-compteur>0</span> / 2000'),
        f'<p class="k-actions"><button class="n-btn n-btn--discret" type="button" data-rediger>{icones.svg("refresh-cw")}Reprendre le texte proposé</button></p>',
        '<ul class="t-petit q-regles">' + "".join(f"<li>{t}</li>" for t in REGLES) + "</ul></fieldset>",
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire n-btn--large" type="submit" data-publier>Publier l’annonce</button></div></form>',
        '<div class="v-etat" data-etat="publiee" hidden><p class="v-merci">' + icones.svg("circle-check") + '<span>Votre annonce est publiée.</span></p>',
        '<p class="k-actions"><a class="n-btn n-btn--primaire" data-voir href="#">Voir l’annonce</a>'
        '<a class="n-btn n-btn--secondaire" href="/fr/compte/#annonces">Mes annonces</a></p>', partage(), '</div>']))


def construire():
    config = page_compte.configuration()
    graphe = noeuds_site()
    page = lambda nom, chemin, titre, description, contenu, index, scripts: {  # noqa: E731
        "nom": nom, "chemin": chemin.strip("/") + "/index.html", "url": f"{SITE_URL}{chemin}", "titre": titre, "description": description,
        "json_ld": json_ld(graphe), "contenu": typo(contenu), "contenu_apercu": None, "symboles": "", "scripts": scripts,
        "index": False, "noindex": not index}
    scripts = ["site.js", "carte.js", "equipiers.js"]
    return [
        page("equipiers", CHEMIN, "Bourse aux équipiers : trouver un bateau ou un équipier | Portolea",
             "Équipier ou skipper, cherchez par trajet : port de départ, port d’arrivée et dates. Partage des "
             "frais sans bénéfice, caisse de bord détaillée.", liste(config), True, scripts),
        page("equipiers-annonce", ANNONCE, "Annonce d’équipier | Portolea", "Une annonce de la bourse aux équipiers de Portolea.",
             annonce(config), False, scripts),
        page("equipiers-membre", MEMBRE, "Profil d’équipier | Portolea", "Un équipier de la bourse aux équipiers de Portolea.",
             membre(config), False, scripts),
        page("equipiers-publier", PUBLIER, "Publier une annonce | Portolea", "Publiez votre trajet, vos dates et vos places libres, "
             "ou vos disponibilités d’équipier.", publier(config), False, ["site.js", "avis.js", "carte.js", "equipiers.js"])]  # avis.js : boutons de connexion


def regles_hebergeur(fichiers):
    """Une page d'annonce (et de profil) par langue sert toutes les annonces (tous les profils) : réécriture 200, hors moteurs."""
    redirections, entetes = [], []
    for lg in i18n.LANGUES:
        base = i18n.prefixe("equipiers", lg)  # lot 8 : segment traduit (/en/crew/…)
        for sorte in ("annonce", "membre"):
            cible = f"{base}{sorte}/" if f"{base[1:]}{sorte}/index.html" in fichiers else f"{CHEMIN}{sorte}/"
            redirections.append(f"{base}{sorte}/* {cible} 200")
            entetes.append(f"{base}{sorte}/*\n  X-Robots-Tag: noindex")
    return "\n".join(redirections) + "\n", "\n".join(entetes) + "\n"
