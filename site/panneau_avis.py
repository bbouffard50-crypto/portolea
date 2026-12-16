"""Panneau « Donnez votre avis » des fiches (D042, docs/AVIS.md §2) : le HTML du formulaire, assemblé au build.

Deux niveaux : l'essentiel (note, mois du séjour, texte, photos) dans la page, puis « Compléter la fiche » replié : conditions
du séjour, critères saisissables du référentiel (ceux qui manquent sur la fiche en tête), faits constatés, services vus à terre.
Pour garder les fiches légères, le niveau 2 et les boutons de connexion sont construits par avis.js à l'ouverture, depuis
`/assets/avis.json` (`donnees()`, un seul fichier pour toutes les fiches, en cache). Toutes les clés et valeurs viennent de
site/referentiel.py : la base les contrôle avec les mêmes (db/seeds/valeurs_permises.sql). avis.css habille le panneau.
Un port a sa grille depuis D052 : critères, poste et tension constatés, prix, services au ponton et autour (`criteres_port`…).
"""
import lieux_ids
import page_compte
import referentiel
from composants import e, icones

# Critères qu'un membre renseigne (referentiel.SAISIS + Débarquement), dans l'ordre et par groupe du référentiel.
CRITERES = [c for c in referentiel.CRITERES if not c[3] or c[0] == "debarquement"]
CONDITIONS = [("vent_de", "Vent de", [(s, s) for s in referentiel.SECTEURS]),
              ("force", "Force du vent", [("calme", "Calme"), ("modere", "Modéré, jusqu’à 15 nd"), ("fort", "Fort, 15 à 25 nd"), ("tres_fort", "Très fort, plus de 25 nd")]),
              ("houle", "Houle", [("nulle", "Nulle"), ("faible", "Faible"), ("forte", "Forte")])]
FAITS_CHOIX = ("amarrage", "fond", "tenue_experience", "trajet_annexe", "prix_devise")
CRITERES_PORT = [c for c in referentiel.CRITERES_PORT if not c[3]]  # D052 : les onze critères saisissables d'un port
FAITS_PORT = ("poste", "tension")
UNITES = [("nuit", "par nuit"), ("bateau", "par bateau"), ("metre", "par mètre")]
PHOTOS_MAX = 5


def donnees(config=None):
    """Ce qu'avis.js construit à l'ouverture : critères, conditions, faits, services « Autour », fournisseurs de connexion."""
    config = config or page_compte.configuration()
    faits = {c: valeurs for c, _, _, valeurs in referentiel.FAITS}
    return {
        "groupes": [[cle, libelle] for cle, libelle, _, _ in referentiel.GROUPES],
        "criteres": [{"cle": cle, "libelle": libelle, "groupe": groupe, "valeurs": [[v, l] for v, l, _ in valeurs]}
                     for cle, libelle, groupe, _, valeurs in CRITERES],
        "conditions": [[cle, libelle, [list(x) for x in valeurs]] for cle, libelle, valeurs in CONDITIONS],
        "faits": {c: [list(x) for x in faits[c]] for c in FAITS_CHOIX},
        "unites": [list(x) for x in UNITES],
        "autour": [[categorie, [list(x) for x in services]] for categorie, services in referentiel.AUTOUR],
        "fournisseurs": [[nom, libelle, logo, nom in config["fournisseurs"]] for nom, (libelle, logo) in page_compte.FOURNISSEURS.items()],
        "faits_libelles": {c: libelle for c, libelle, _, _ in referentiel.FAITS},  # « Proposer une modification » : l'information à corriger
        # Ports (D052) : même forme, grille port
        "groupes_port": [[cle, libelle] for cle, libelle, _, _ in referentiel.GROUPES_PORT],
        "criteres_port": [{"cle": cle, "libelle": libelle, "groupe": groupe, "valeurs": [[v, l] for v, l, _ in valeurs]}
                          for cle, libelle, groupe, _, valeurs in CRITERES_PORT],
        "faits_port": {c: [list(x) for x in dict((c_, v_) for c_, _, _, v_ in referentiel.FAITS_PORT)[c]] for c in FAITS_PORT},
        "autour_port": [[categorie, [list(x) for x in services]] for categorie, services in referentiel.AUTOUR_PORT],
        "faits_libelles_port": {c: libelle for c, libelle, _, _ in referentiel.FAITS_PORT},
    }


def html(nom, ext_key, genre, manquants=(), config=None):
    """Le panneau, caché jusqu'au clic : en-tête, états (attente, démo, connexion, formulaire, merci), niveau 1 du formulaire.
    `manquants` : clés des critères encore vides sur la fiche, qu'avis.js place en tête du niveau 2."""
    config = config or page_compte.configuration()
    note = "".join(f'<input type="radio" name="note" value="{n}" id="v-note-{n}" required aria-label="{n} étoile{"s" if n > 1 else ""} de mer sur 5">'
                   f'<label for="v-note-{n}"></label>' for n in range(1, 6))
    mouillage = genre == "mouillage"
    objet = "ce mouillage" if mouillage else "ce port"
    connexion = (f'<div class="v-etat" data-etat="connexion" hidden><p>Connectez-vous pour donner votre avis sur <strong>{e(nom)}</strong>. '
                 f'Gratuit, sans mot de passe&nbsp;: votre pseudo signera votre avis.</p><ul class="k-fournisseurs" role="list" data-fournisseurs-liste></ul>'
                 f'<p class="t-petit v-legal">{icones.svg("lock")}<span>Nous ne recevons que votre e-mail et votre nom, pour vous joindre et proposer un pseudo. '
                 f'<a href="/fr/compte/inscription/">En savoir plus</a></span></p></div>')
    demo = ('<div class="v-etat" data-etat="demo" hidden><p>La connexion n’est pas encore activée sur ce site de test&nbsp;: les avis arrivent avec l’ouverture.</p></div>')
    attente = f'<div class="v-etat" data-etat="attente" hidden><p>{icones.svg("loader")} Un instant…</p></div>'
    photos = (f'<fieldset class="v-champ"><legend>Photos <span class="v-facultatif">facultatif, {PHOTOS_MAX} au plus</span></legend>'
              f'<ul class="v-photos" data-photos></ul>'
              f'<label class="n-btn n-btn--secondaire v-ajouter-photo">{icones.svg("camera")}Ajouter des photos'
              f'<input type="file" name="photos" accept="image/*" multiple hidden></label>'
              f'<p class="t-petit v-legal">{icones.svg("info")}<span>Réduites et débarrassées de leur position GPS avant l’envoi. Publiez seulement vos propres photos '
              f'(<a href="/fr/conditions/#licence">conditions</a>).</span></p></fieldset>')
    formulaire = (
        f'<form class="v-form" data-etat="formulaire" hidden novalidate>'
        f'<fieldset class="v-champ v-champ--note"><legend>Votre note</legend><div class="v-note" role="radiogroup">{note}</div>'
        f'<p class="v-note__libelle" data-note-libelle aria-live="polite"></p></fieldset>'
        f'<div class="n-champ"><label class="n-champ__label" for="v-visite">Mois du séjour</label>'
        f'<input class="n-champ__saisie" id="v-visite" name="visite" type="month" required></div>'
        f'<div class="n-champ"><label class="n-champ__label" for="v-texte">Votre avis <span class="v-facultatif">facultatif</span></label>'
        f'<textarea class="n-champ__saisie v-texte" id="v-texte" name="texte" maxlength="2000" rows="5" '
        f'placeholder="{"Ce qu’il faut savoir avant de jeter l’ancre ici : tenue, roulis, bruit, ce qu’on trouve à terre…" if mouillage else "Ce qu’il faut savoir avant d’y entrer : accueil, ressac, sanitaires, électricité, prix…"}"></textarea>'
        f'<p class="n-champ__aide t-petit"><span data-compteur>0</span> / 2000</p></div>'
        f'<div class="n-champ"><label class="n-champ__label" for="v-video">Lien vers une vidéo <span class="v-facultatif">facultatif</span></label>'
        f'<input class="n-champ__saisie" id="v-video" name="video" type="url" maxlength="300" placeholder="YouTube, Vimeo, Instagram, TikTok…"></div>'
        f'{photos}'
        f'<p class="t-petit v-bateau" data-bateau hidden>{icones.svg("sailboat")}<span>Joint à l’avis&nbsp;: <span data-bateau-texte></span>. '
        f'<a href="/fr/compte/#profil">Modifier dans mon profil</a></span></p>'
        f'<details class="v-plus v-plus--niveau2" data-niveau2><summary>{icones.svg("plus")}Compléter la fiche de {objet} '
        f'<span class="v-facultatif">2 minutes</span></summary>'
        f'<p class="t-petit v-aide">Chaque réponse compte dans le Portolea score. Rien n’est obligatoire&nbsp;: cliquez de nouveau une pastille pour l’effacer.</p>'
        f'<div data-niveau2-contenu></div></details>'
        f'<p class="k-erreur n-alerte n-alerte--danger" data-erreur hidden role="alert"></p>'
        f'<div class="v-actions"><button class="n-btn n-btn--primaire" type="submit" data-envoyer>{icones.svg("send")}<span data-envoyer-texte>Publier mon avis</span></button>'
        f'<button class="n-btn n-btn--discret" type="button" data-supprimer hidden>{icones.svg("trash-2")}Supprimer mon avis</button></div>'
        f'<p class="t-petit v-legal">{icones.svg("info")}<span>Relu avant publication, sous 48 h en général. Pas de publicité ni de coordonnées personnelles.</span></p>'
        f'<p class="t-petit v-legal" data-rappel-licence>{icones.svg("info")}<span>En publiant, vous confirmez être l’auteur de ces contenus et accordez '
        f'à Portolea la licence prévue aux <a href="/fr/conditions/#licence">Conditions d’utilisation</a>.</span></p>'
        f'</form>')
    suggestion = (
        f'<form class="v-form" data-etat="suggestion" data-form-suggestion hidden novalidate><input type="hidden" name="genre" value="modification">'
        f'<p class="v-aide" data-si-modification>Une profondeur, un prix, un service, un critère&nbsp;: dites ce que vous avez constaté, un modérateur corrige la fiche.</p>'
        f'<div class="n-champ" data-si-modification><label class="n-champ__label" for="v-sugg-champ">Information à corriger</label>'
        f'<select class="n-champ__saisie" id="v-sugg-champ" name="champ"><option value="">Choisir…</option></select></div>'
        f'<div class="n-champ" data-si-modification><label class="n-champ__label" for="v-sugg-valeur">Valeur proposée</label>'
        f'<input class="n-champ__saisie" id="v-sugg-valeur" name="valeur" type="text" maxlength="200" placeholder="Ex. 3 à 6 m, gratuit, bouées en mauvais état…"></div>'
        f'<div class="n-champ"><label class="n-champ__label" for="v-sugg-texte">Explication <span class="v-facultatif" data-si-modification>facultatif</span></label>'
        f'<textarea class="n-champ__saisie v-texte" id="v-sugg-texte" name="texte" maxlength="1000" rows="4" '
        f'placeholder="Ce que vous avez vu, quand, et ce qui ne correspond pas à la fiche."></textarea></div>'
        f'<p class="k-erreur n-alerte n-alerte--danger" data-erreur-suggestion hidden role="alert"></p>'
        f'<div class="v-actions"><button class="n-btn n-btn--primaire" type="submit">{icones.svg("send")}Envoyer</button></div></form>')
    merci = (f'<div class="v-etat" data-etat="merci" hidden><p class="v-merci">{icones.svg("circle-check")}<span data-merci-texte>Merci&nbsp;! Votre avis est en relecture, '
             f'il paraîtra sous 48 h.</span></p><p>Vous le retrouvez dans <a href="/fr/compte/#avis">Mes avis</a>.</p>'
             f'<button class="n-btn n-btn--secondaire" type="button" data-fermer>Fermer</button></div>')
    return ('<link rel="stylesheet" href="/assets/avis.css">'  # version et aperçu autonome : build.py
            f'<div class="v-avis" data-lieu="{e(ext_key)}" data-lieu-id="{lieux_ids.identifiant(ext_key)}" data-genre="{genre}" data-manque="{",".join(manquants)}" data-supabase-url="{e(config["url"])}" '
            f'data-supabase-cle="{e(config["cle"])}" data-photos-max="{PHOTOS_MAX}" hidden>'
            f'<div class="v-avis__fond" data-fermer></div>'
            f'<aside class="v-avis__volet" role="dialog" aria-modal="true" aria-labelledby="t-avis-panneau" tabindex="-1">'
            f'<header class="v-avis__tete"><div><p class="t-etiquette">{e(nom)}</p><h2 class="t-h2" id="t-avis-panneau" data-titre>Votre avis</h2></div>'
            f'<button class="n-btn n-btn--icone" type="button" data-fermer aria-label="Fermer">{icones.svg("x")}</button></header>'
            f'<div class="v-avis__corps">{attente}{demo}{connexion}{formulaire}{suggestion}{merci}</div></aside></div>')
