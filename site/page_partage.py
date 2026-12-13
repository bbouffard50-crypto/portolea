"""Page d'un itinéraire partagé (D048, docs/COMPTE-ENTREPRISE.md) : /{lg}/i/{jeton}/, lue sans compte.

Une seule page par langue sert tous les jetons (réécriture 200 de _redirects, `regles_hebergeur`) ; partage.js la remplit
depuis la fonction itineraire_partage(jeton) de la base (migration 006), qui ne renvoie que les champs publics.
Aux couleurs et au logo de l'entreprise si sa marque est vérifiée ; l'avertissement de navigation et « Réalisé avec Portolea »
sont écrits ici et ne dépendent d'aucune donnée de l'entreprise. Hors moteurs : robots.txt, X-Robots-Tag, aucun référent transmis.
"""
import donnees
import i18n
import page_compte
from composants import SITE_URL, e, icones, json_ld, noeuds_site, typo

CHEMIN = f"/{donnees.LANGUE}/i/"
SYMBOLES = ("sailboat", "anchor", "moon", "clock", "route", "stamp", "map-pin", "phone", "radio", "lock")  # dessinées par partage.js


def contenu(config):
    lg = donnees.LANGUE
    symboles = ('<svg class="s-symboles" aria-hidden="true" focusable="false">'
                + "".join(f'<symbol id="i-{n}" viewBox="0 0 24 24">{icones.chemins(n)}</symbol>' for n in SYMBOLES) + "</svg>")
    avantages = [("bookmark", "Gardez cet itinéraire et retrouvez-le sur tous vos appareils."),
                 ("wind", "Suivez la météo marine de chaque escale à l’approche du départ."),
                 ("message-circle", "Lisez les avis des équipages et donnez le vôtre au retour."),
                 ("route", "Composez vos propres croisières, à la mesure de votre bateau.")]
    return "".join([
        f'<link rel="stylesheet" href="/assets/partage.css?v={page_compte.VERSION}">',
        f'<div class="s-contenu p-partage" data-supabase-url="{e(config["url"])}" data-supabase-cle="{e(config["cle"])}" '
        'data-fond="/assets/carte/antilles.pmtiles" data-polices="/assets/carte/polices/">',
        '<p class="p-attente" data-etat="attente">Chargement de l’itinéraire…</p>',
        '<section class="p-introuvable" data-etat="introuvable" hidden><h1 class="t-h1">Ce lien n’est plus valable</h1>',
        '<p class="t-lead" data-introuvable>Il a expiré ou son auteur l’a révoqué. Demandez un nouveau lien à la personne qui vous l’a envoyé.</p>',
        f'<a class="n-btn n-btn--secondaire" href="/{lg}/">Découvrir Portolea</a></section>',
        '<article class="p-doc" data-etat="itineraire" hidden>',
        '<header class="p-marque" data-marque></header>',
        '<div class="p-tete"><p class="p-surtitre">Itinéraire de croisière</p><h1 class="t-h1" data-titre></h1>',
        '<p class="t-lead" data-resume></p></div>',
        '<blockquote class="p-message" data-message hidden><p data-message-texte></p><footer class="t-petit" data-message-auteur></footer></blockquote>',
        # Sans compte, un aperçu (D089) : l'invitation vient en tête, avant le bateau et les jours.
        '<aside class="p-compte" data-apercu hidden><h2 class="t-h2">Vous voyez un aperçu de cette croisière</h2>',
        '<p>Créez votre compte gratuit pour lire le détail de chaque jour, afficher la carte et télécharger le PDF et le GPX.</p>',
        f'<button class="n-btn n-btn--primaire n-btn--large" type="button" data-voir-tout>{icones.svg("eye")}Voir tout l’itinéraire</button></aside>',
        '<section class="p-bateau" data-bateau hidden><h2 class="t-h2">Votre bateau</h2><p class="p-bateau__modele" data-bateau-modele></p>'
        '<dl class="p-bateau__fiche" data-bateau-fiche></dl><p class="t-petit p-bateau__note">Caractéristiques du modèle, indiquées par '
        'le loueur ou le chantier : à confirmer avec le loueur avant le départ.</p></section>',
        '<div class="k-actions p-actions">',
        f'<button class="n-btn n-btn--primaire" type="button" data-imprimer>{icones.svg("download")}Télécharger en PDF</button>',
        f'<button class="n-btn n-btn--secondaire" type="button" data-gpx>{icones.svg("map-pin")}Étapes en GPX</button>',
        f'<button class="n-btn n-btn--secondaire" type="button" data-partager>{icones.svg("share-2")}Partager</button>',
        f'<button class="n-btn n-btn--discret" type="button" data-carte>{icones.svg("map")}Afficher la carte</button></div>',
        '<div class="p-carte" id="p-carte" aria-label="Carte du tracé" hidden></div>',
        '<ol class="p-jours" data-jours></ol>',
        f'<p class="t-petit p-avertissement">{icones.svg("triangle-alert")}<span>Informations indicatives, non destinées à la navigation. '
        'Durées, heures, formalités et services sont des estimations ; les escales sont des repères, pas des points d’approche. '
        'Consultez toujours les cartes et les bulletins officiels, et vérifiez les formalités auprès des autorités.</span></p>',
        f'<footer class="p-pied t-petit"><span>Réalisé avec <a href="/{lg}/">Portolea</a>, le guide nautique {donnees.DU_BASSIN}</span>'
        f'<a href="/{lg}/contact/" data-imprimer-non>Signaler cette page</a></footer>',
        "</article>",
        # Ouverte par « Voir tout l'itinéraire », la carte, le PDF, le GPX ou un jour fermé ; partage.js ramène ici après l'inscription.
        f'<dialog class="l-invite p-invite" aria-labelledby="t-invite"><button class="l-invite__fermer" type="button" data-invite-fermer '
        f'aria-label="Fermer">{icones.svg("x")}</button><h2 class="t-h2" id="t-invite">Créez votre compte gratuit pour voir toute la croisière</h2>',
        '<p>Le détail de chaque jour, la carte du tracé, le PDF et les étapes en GPX sont réservés aux membres. Le compte est gratuit, '
        'sans mot de passe : vous vous connectez avec un compte que vous avez déjà.</p>',
        '<ul class="p-avantages">' + "".join(f'<li>{icones.svg(i)}<span>{t}</span></li>' for i, t in avantages) + "</ul>",
        f'<a class="n-btn n-btn--primaire n-btn--large" href="/{lg}/compte/inscription/" data-invite-compte>Créer mon compte gratuit</a>',
        f'<p class="t-petit">Déjà membre ? <a href="/{lg}/compte/connexion/" data-invite-compte>Se connecter</a> · '
        '<button class="l-invite__plus-tard" type="button" data-invite-fermer>Plus tard</button></p></dialog>',
        symboles, "</div>"])


def construire():
    config = page_compte.configuration()
    return [{"nom": "partage", "chemin": CHEMIN.strip("/") + "/index.html", "url": f"{SITE_URL}{CHEMIN}",
             "titre": "Itinéraire de croisière | Portolea",
             "description": f"Un itinéraire de croisière {donnees.AU_BASSIN} préparé avec Portolea.",
             "json_ld": json_ld(noeuds_site()), "contenu": typo(contenu(config)), "contenu_apercu": None, "symboles": "",
             "scripts": ["site.js", "carte.js", "partage.js"], "index": False}]


def regles_hebergeur(fichiers):
    """Lignes de _redirects (en tête : la première règle qui correspond gagne) et de _headers des pages de partage.
    Une langue dont la page n'est pas traduite sert la page française, à la même adresse.
    Cible en adresse propre (`/fr/i/`) : Pages renvoie `…/index.html` vers `…/` et la réécriture finissait en 404 (recette D087)."""
    redirections, entetes = [], []
    for lg in i18n.LANGUES:
        cible = f"/{lg}/i/" if f"{lg}/i/index.html" in fichiers else f"/{donnees.LANGUE}/i/"
        redirections.append(f"/{lg}/i/* {cible} 200")
        entetes.append(f"/{lg}/i/*\n  X-Robots-Tag: noindex\n  Referrer-Policy: no-referrer\n  Cache-Control: no-store")
    return "\n".join(redirections) + "\n", "\n".join(entetes) + "\n"
