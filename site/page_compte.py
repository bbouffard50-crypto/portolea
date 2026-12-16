"""Pages du compte membre (D038, docs/ESPACE-USER.md) : connexion, inscription, espace membre.

Connexion uniquement par un fournisseur tiers (Google, Facebook, LinkedIn) : aucun mot de passe.
Le HTML est assemblé ici ; compte.js parle à Supabase (adresse et clé publique lues sur l'élément racine, posées au build par
PORTOLEA_SUPABASE_URL, PORTOLEA_SUPABASE_CLE, PORTOLEA_FOURNISSEURS, lues dans l'environnement puis dans .env, docs/SUPABASE.md).
Sans elles : pages en démo, boutons explicatifs.
Hors moteurs de recherche (robots.txt).
"""
import os
from pathlib import Path

import donnees
import page_papiers
import page_bourse_compte  # D120 lot 3 : profil d'équipier, messages
import i18n
from composants import SITE_URL, e, icones, json_ld, noeuds_site, typo

CGU_VERSION = "2026-11"  # à changer quand les CGU changent : la case réapparaît aux membres
# nom Supabase → libellé, logo (chemins SVG, viewBox 0 0 24 24, marques simplifiées en une couleur ou leurs couleurs d'origine)
FOURNISSEURS = {
    "google": ("Google", '<path fill="#4285F4" d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"/><path fill="#34A853" d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09C3.26 21.3 7.31 24 12 24z"/><path fill="#FBBC05" d="M5.27 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.98-3.09z"/><path fill="#EA4335" d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.98 3.09C6.22 6.86 8.87 4.75 12 4.75z"/>'),
    "facebook": ("Facebook", '<path fill="#1877F2" d="M24 12a12 12 0 1 0-13.88 11.85v-8.38H7.08V12h3.04V9.36c0-3.01 1.79-4.67 4.53-4.67 1.31 0 2.69.23 2.69.23v2.96h-1.51c-1.49 0-1.96.93-1.96 1.88V12h3.33l-.53 3.47h-2.8v8.38A12 12 0 0 0 24 12z"/>'),
    "linkedin_oidc": ("LinkedIn", '<path fill="#0A66C2" d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z"/>'),
}
URL_COMPTE = f"/{donnees.LANGUE}/compte/"
VERSION = ""  # posée par build.py : version de cache des fichiers du site


ENV = Path(__file__).resolve().parent.parent / ".env"  # hors Git


def reglage(nom, defaut=""):
    """Une variable de l'environnement (même vide), sinon sa ligne NOM=… dans .env, sinon `defaut`."""
    if nom in os.environ:
        return os.environ[nom]
    for ligne in ENV.read_text(encoding="utf-8").splitlines() if ENV.exists() else []:
        if ligne.startswith(f"{nom}="):
            return ligne.split("=", 1)[1].strip().strip('"')
    return defaut


def configuration():
    """Adresse Supabase, clé publique et fournisseurs actifs, lus au build ; vides → démo."""
    actifs = reglage("PORTOLEA_FOURNISSEURS", ",".join(FOURNISSEURS))
    return {"url": reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), "cle": reglage("PORTOLEA_SUPABASE_CLE"),
            "fournisseurs": [f for f in actifs.split(",") if f in FOURNISSEURS]}


def racine(config, etat, contenu):
    """L'élément que compte.js pilote : configuration en attributs, état initial (connexion, inscription, espace)."""
    feuille = f'<link rel="stylesheet" href="/assets/compte.css?v={VERSION}">'  # feuille propre au compte, hors site.css
    # D055 : l'e-mail de fin d'analyse n'est promis que si une clé d'envoi existe (RESEND_CLE, ou PORTOLEA_COURRIELS=1 si elle est ailleurs)
    courriel = ' data-courriel="1"' if reglage("RESEND_CLE") or reglage("PORTOLEA_COURRIELS") else ""
    return (f'{feuille}<div class="k-compte" data-compte="{etat}" data-supabase-url="{e(config["url"])}" data-supabase-cle="{e(config["cle"])}" '
            f'data-fournisseurs="{",".join(config["fournisseurs"])}" data-cgu-version="{CGU_VERSION}" data-site="{e(SITE_URL)}"{courriel}>'
            f"{contenu}</div>")


def boutons(config, verbe, lier=False):
    """Un bouton par fournisseur ; ceux qui ne sont pas configurés sont marqués « bientôt »."""
    o = ['<ul class="k-fournisseurs" role="list">']
    for nom, (libelle, logo) in FOURNISSEURS.items():
        actif = nom in config["fournisseurs"]
        attr = "" if actif else ' data-bientot="1"'
        bientot = "" if actif else ' <span class="n-badge k-bientot">bientôt</span>'
        o.append(f'<li><button class="n-btn n-btn--secondaire n-btn--large k-tiers" type="button" data-fournisseur="{nom}"{attr}>'
                 f'<svg class="k-tiers__logo" viewBox="0 0 24 24" aria-hidden="true" focusable="false">{logo}</svg>'
                 f'<span>{verbe} {libelle}</span>{bientot}</button></li>')
    o.append("</ul>")
    return "".join(o)


def _page(nom, chemin, titre, description, contenu, etat, config):
    return {"nom": nom, "chemin": chemin, "url": f"{SITE_URL}/{chemin.rsplit('/', 1)[0]}/", "titre": f"{titre} | Portolea",
            "description": description, "json_ld": json_ld(noeuds_site()), "contenu": typo(racine(config, etat, contenu)),
            "contenu_apercu": None, "symboles": "", "scripts": ["site.js", "compte.js"] + (["papiers.js", "bourse-compte.js"] if nom == "compte" else []), "index": False, "noindex": True}


def confidentialite():
    return ('<p class="t-petit k-legal">' + icones.svg("shield-check") + 'Nous recevons seulement votre adresse e-mail et votre nom, '
            'pour signer vos avis et vous joindre. Jamais vos amis, vos publications ni votre position. '
            f'<a href="/{donnees.LANGUE}/confidentialite/">Politique de confidentialité</a>.</p>')


def page_connexion(config):
    contenu = "".join([
        '<div class="s-contenu"><section class="s-section k-acces">',
        '<div class="k-carte">', '<p class="t-etiquette">Compte membre</p>', '<h1 class="t-h1">Se connecter</h1>',
        '<p class="t-lead">Pas de mot de passe à retenir : utilisez un compte que vous avez déjà.</p>',
        boutons(config, "Continuer avec"),
        '<p class="n-alerte k-demo" hidden>La connexion n’est pas encore activée sur ce site de test : les boutons seront reliés '
        'à Google, Facebook et LinkedIn à la mise en ligne.</p>',
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        f'<p class="k-autre">Première visite ? <a href="/{donnees.LANGUE}/compte/inscription/">Créer un compte</a> prend une minute.</p>',
        confidentialite(), "</div>", "</section></div>"])
    return _page("connexion", f"{donnees.LANGUE}/compte/connexion/index.html", "Se connecter",
                 "Connectez-vous à Portolea avec votre compte Google ou LinkedIn.", contenu, "connexion", config)


def page_inscription(config):
    etapes = [("user", "Choisissez un compte", "Google ou LinkedIn : il nous dit qui vous êtes, nous ne demandons rien d’autre."),
              ("pencil", "Choisissez votre pseudo", "C’est lui qui signe vos avis et vos photos. Votre e-mail reste privé."),
              ("list-checks", "Acceptez les conditions", "Conditions d’utilisation et politique de confidentialité, puis c’est tout.")]
    contenu = "".join([
        '<div class="s-contenu"><section class="s-section k-acces k-acces--large">',
        '<div class="k-carte">', '<p class="t-etiquette">Compte membre</p>', '<h1 class="t-h1">Créer un compte</h1>',
        '<p class="t-lead">Gratuit. Pour donner votre avis, publier vos photos, garder vos mouillages et préparer vos itinéraires.</p>',
        boutons(config, "S’inscrire avec"),
        '<p class="n-alerte k-demo" hidden>L’inscription n’est pas encore activée sur ce site de test.</p>',
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        f'<p class="k-autre">Déjà membre ? <a href="/{donnees.LANGUE}/compte/connexion/">Se connecter</a>.</p>',
        confidentialite(), "</div>",
        '<ol class="k-etapes">' + "".join(f'<li>{icones.svg(i)}<h2 class="t-h3">{e(t)}</h2><p>{e(x)}</p></li>' for i, t, x in etapes) + "</ol>",
        "</section></div>"])
    return _page("inscription", f"{donnees.LANGUE}/compte/inscription/index.html", "Créer un compte",
                 "Créez votre compte Portolea en une minute avec Google ou LinkedIn.", contenu, "inscription", config)


def options_langues():
    """Les langues du site (D043), chacune dans sa propre langue : elle reste lisible quelle que soit la page."""
    return "".join(f'<option value="{lg}" translate="no">{i18n.NOMS[lg]}</option>' for lg in i18n.COMPLETES)  # D120 lot 9 : l'italien partiel n'est pas une langue du compte


def champ(id_, label, saisie, aide=""):
    aide = f'<p class="n-champ__aide t-petit" id="{id_}-aide">{aide}</p>' if aide else ""
    return f'<div class="n-champ"><label class="n-champ__label" for="{id_}">{label}</label>{saisie}{aide}</div>'


def case(nom, texte, requis=False):
    return (f'<label class="k-case"><input type="checkbox" name="{nom}"{" required" if requis else ""}> <span>{texte}</span></label>')


def champs_pro(prefixe):
    """Parcours pro (D055) : nom commercial, site web, accord explicite pour lire le site. Formulaire « Créer mon entreprise »."""
    return "".join([
        champ(f"{prefixe}-nom", "Nom commercial", f'<input class="n-champ__saisie" id="{prefixe}-nom" name="pro_nom" type="text" minlength="2" maxlength="80">'),
        champ(f"{prefixe}-site", "Site web", f'<input class="n-champ__saisie" id="{prefixe}-site" name="pro_site" type="url" maxlength="200" '
              'placeholder="https://www.exemple.com" inputmode="url">', "Facultatif. Il sert aussi à vérifier votre adresse professionnelle."),
        case("pro_analyse", "J’autorise Portolea à lire les pages publiques de mon site web pour préparer mon espace pro."),
        '<p class="t-petit k-legal">' + icones.svg("shield-check") + '<span>Vous gagnez du temps : nous y relevons vos modèles de bateaux et leurs '
        'fiches techniques, votre logo, vos couleurs et vos bases. Votre flotte est alors prête dans le générateur d’itinéraire, et chaque '
        'itinéraire envoyé à un client part avec la fiche du bateau, à vos couleurs. Rien n’est publié sans votre validation, aucun texte ni '
        'aucune photo de bateau n’est repris, et vous coupez cette lecture quand vous voulez.</span></p>'])


def champs_inscription(id_pseudo="pseudo"):
    """Pseudo, case unique (15 ans, conditions, confidentialité) et zone d'erreur (D097) : étape « Finaliser » et fenêtre de
    bienvenue de la page itinéraire, mêmes textes donc mêmes traductions."""
    lg = donnees.LANGUE
    return "".join([
        champ(id_pseudo, "Pseudo", f'<input class="n-champ__saisie" id="{id_pseudo}" name="pseudo" type="text" minlength="3" maxlength="30" '
              'autocomplete="nickname" required>', "3 à 30 caractères, visible par tous."),
        case("cgu", f'J’ai 15 ans ou plus et j’accepte les <a href="/{lg}/conditions/" target="_blank" rel="noopener">Conditions d’utilisation</a> et la '
             f'<a href="/{lg}/confidentialite/" target="_blank" rel="noopener">Politique de confidentialité</a>.', True),
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>'])


def finalisation():
    """Étape « Finaliser votre inscription » : pseudo et une case (conditions, confidentialité, 15 ans). Affichée au retour du
    fournisseur sans profil ; la page itinéraire la fait sur place (`page_itineraire.bienvenue`)."""
    return "".join([
        '<section class="k-finaliser" data-etat="finaliser" hidden>', '<div class="k-carte">',
        '<p class="t-etiquette">Dernière étape</p>', '<h1 class="t-h1">Finaliser votre inscription</h1>',
        '<p class="t-lead">Connecté avec <span data-identite></span>. Choisissez le nom qui signera vos avis.</p>',
        '<form class="k-form" data-form-finaliser novalidate>', champs_inscription(),
        '<div class="k-actions"><button class="n-btn n-btn--primaire n-btn--large" type="submit">Créer mon compte</button>'
        '<button class="n-btn n-btn--discret" type="button" data-annuler-inscription>Annuler</button></div>',
        '<p class="t-petit k-legal">Annuler efface la connexion qui vient d’être créée : rien n’est gardé.</p>',
        "</form>", "</div>", "</section>"])


def vide(icone, texte, lien=None):
    a = f'<a class="n-btn n-btn--secondaire" href="{lien[0]}">{e(lien[1])}</a>' if lien else ""
    return f'<div class="k-vide">{icones.svg(icone)}<p>{texte}</p>{a}</div>'


def panneau_entreprise():
    """Onglet « Mon entreprise » (D048, docs/COMPTE-ENTREPRISE.md) : créer ou rejoindre, marque, vérification, équipe.
    Trois états, choisis par compte.js : aucune entreprise, invitation reçue, membre (les blocs data-proprio : propriétaire seul)."""
    def bouton(attr, texte, genre="secondaire", icone=None):
        return f'<button class="n-btn n-btn--{genre}" type="button" {attr}>{icones.svg(icone) if icone else ""}{texte}</button>'
    saisie = '<input class="n-champ__saisie" id="{0}" name="{1}" type="{2}" maxlength="{3}"{4}>'
    marque = "".join([
        '<form class="k-form" data-form-marque novalidate>',
        champ("m-nom", "Nom commercial", saisie.format("m-nom", "nom", "text", 80, " minlength=\"2\" required")),
        champ("m-site", "Site web", saisie.format("m-site", "site_web", "url", 200, ' placeholder="https://www.exemple.com" inputmode="url"'),
              "Son nom de domaine sert à vérifier votre adresse professionnelle."),
        '<div class="k-grille">',
        champ("m-tel", "Téléphone", saisie.format("m-tel", "telephone", "tel", 30, ' autocomplete="tel"')),
        champ("m-email", "E-mail de contact", saisie.format("m-email", "email_contact", "email", 120, "")),
        champ("m-ville", "Ville", saisie.format("m-ville", "ville", "text", 60, "")),
        "</div>",
        champ("m-accueil", "Mot d’accueil", '<textarea class="n-champ__saisie k-zone" id="m-accueil" name="texte_accueil" maxlength="300" rows="3"></textarea>',
              "300 caractères au plus, en tête des itinéraires envoyés."),
        '<fieldset class="k-groupe"><legend class="t-h3">Couleurs et logo</legend>',
        '<p class="n-alerte" data-marque-proposee hidden>Logo et couleurs repris de votre site web. Vérifiez l’aperçu, puis '
        '« Enregistrer la marque ».</p>',
        '<div class="k-actions" data-marque-proposee hidden><button class="n-btn n-btn--discret" type="button" data-ignorer-marque>'
        'Garder mes réglages</button></div>',
        '<div class="k-couleurs">',
        '<label class="k-couleur"><input type="color" name="couleur_principale" value="#0b4f6c"> <span>Couleur principale</span></label>',
        '<label class="k-couleur"><input type="color" name="couleur_accent" value="#c2410c"> <span>Couleur d’accent</span></label>', "</div>",
        '<p class="t-petit k-legal" data-contraste>Les couleurs trop claires sont assombries pour que les textes restent lisibles.</p>',
        champ("m-logo", "Logo", '<input class="k-fichier" id="m-logo" name="logo" type="file" accept="image/png,image/webp">',
              "PNG ou WebP, recadré et allégé dans votre navigateur (1 Mo au plus). Pas de SVG."),
        '<div class="k-marque-apercu" data-marque-apercu><img alt="" data-logo-apercu hidden><strong data-apercu-nom></strong></div>',
        bouton("data-retirer-logo hidden", "Retirer le logo", "discret", "trash-2"),
        "</fieldset>",
        '<p class="t-petit k-legal">' + icones.svg("info") + 'Changer le nom ou le site web annule la vérification : la marque disparaît des liens jusqu’à la suivante.</p>',
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit">Enregistrer la marque</button></div>', "</form>"])
    verification = "".join([
        '<div class="k-groupe" data-ent-verif data-proprio hidden>', '<h2 class="t-h3">Vérifier votre adresse professionnelle</h2>',
        '<p>Votre logo, vos couleurs et vos coordonnées s’affichent sur les itinéraires envoyés dès que votre adresse est vérifiée. '
        'Elle doit porter le nom de domaine de votre site web (contact@starvoyage.com pour www.starvoyage.com) ; '
        'les messageries grand public (Gmail, Outlook, Yahoo…) ne sont pas acceptées. Avant, vos liens restent aux couleurs de Portolea.</p>',
        '<form class="k-ligne" data-form-code-envoyer novalidate>',
        champ("v-email", "Adresse professionnelle", saisie.format("v-email", "email", "email", 120, ' autocomplete="email" required')),
        '<button class="n-btn n-btn--secondaire" type="submit">' + icones.svg("send") + "Recevoir un code</button></form>",
        '<form class="k-ligne" data-form-code-verifier novalidate hidden>',
        champ("v-code", "Code reçu", '<input class="n-champ__saisie" id="v-code" name="code" type="text" inputmode="numeric" pattern="[0-9]{6}" '
              'maxlength="6" autocomplete="one-time-code" required>', "Valable 15 minutes."),
        '<button class="n-btn n-btn--primaire" type="submit">Valider</button></form>',
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>', "</div>"])
    equipe = "".join([
        '<h2 class="t-h3">Équipe</h2>', '<ul class="k-identites" data-equipe></ul>',
        '<div class="k-groupe" data-proprio hidden>',
        '<p>Invitez un salarié ou un skipper : il se connecte avec son propre compte et prépare des itinéraires à votre marque.</p>',
        bouton("data-inviter", "Créer un lien d’invitation", "secondaire", "user-plus"),
        '<div class="k-ligne" data-invitation hidden><input class="n-champ__saisie" type="text" readonly aria-label="Lien d’invitation" data-invitation-lien>'
        + bouton("data-copier-invitation", "Copier", "secondaire", "copy") + "</div>",
        '<p class="t-petit k-legal" data-invitation hidden>Valable 7 jours, pour une seule personne. Il ne sera plus affiché : copiez-le maintenant.</p>',
        '<p class="t-petit" data-invitations-attente></p>', "</div>",
        '<div class="k-actions">' + bouton("data-quitter-entreprise", "Quitter l’entreprise", "discret", "log-out") + "</div>",
        '<div class="k-danger" data-proprio hidden><h2 class="t-h3">Supprimer l’entreprise</h2>',
        '<p>La marque, le logo et l’équipe sont effacés, les liens envoyés au nom de l’entreprise cessent de fonctionner ; '
        'chacun retrouve ses itinéraires dans son espace.</p>',
        case("confirmer_entreprise", "Je comprends que cette action ne peut pas être annulée."),
        '<button class="n-btn n-btn--danger" type="button" data-supprimer-entreprise disabled>Supprimer l’entreprise</button></div>'])
    types = options_types()
    bases = "".join([  # D055 : ports où le loueur est basé, proposés par l'analyse du site ; D066 : ajout à la main, embarquement
        '<section class="k-groupe" data-bases hidden><h2 class="t-h3">Mes bases</h2>',
        '<p>Les ports où vos clients embarquent, reconnus sur votre site ou ajoutés à la main. Pour chacun, dites où et comment se passe '
        'l’embarquement : le programme d’un itinéraire qui en part, le lien envoyé et son PDF le reprennent.</p>',
        '<p class="t-petit k-legal" data-bases-non-verifiee hidden>Les heures servent dès maintenant de valeurs par défaut au générateur ; '
        'la base, le ponton, le contact et les consignes s’affichent sur vos itinéraires une fois votre adresse vérifiée.</p>',
        '<div class="k-actions" data-proprio hidden>' + bouton("data-valider-bases hidden", "Valider mes bases", "primaire") + "</div>",
        '<ul class="k-itin" data-bases-liste></ul>',
        '<form class="k-form" data-form-base data-proprio hidden novalidate><h3 class="t-h3">Ajouter une base</h3>',
        champ("b-port", "Port ou marina", saisie.format("b-port", "port", "text", 160, ' list="ports-portolea" required autocomplete="off"'),
              "Choisissez dans la liste des ports de Portolea."),
        '<datalist id="ports-portolea"></datalist>',
        '<div class="k-actions"><button class="n-btn n-btn--secondaire" type="submit">Ajouter à mes bases</button></div></form>',
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p></section>'])
    flotte = "".join([  # D055 : bateaux trouvés sur le site du loueur ou ajoutés à la main, validés par le propriétaire
        f'<section class="k-groupe" data-flotte data-modeles="/assets/modeles-bateaux.json?v={VERSION}"><h2 class="t-h3">Ma flotte</h2>',
        '<p>Les modèles que vous proposez à vos clients. Choisissez-en un dans le générateur d’itinéraire : sa fiche part avec le programme.</p>',
        '<label class="k-case" data-proprio hidden><input type="checkbox" name="analyse_site"> <span>J’autorise Portolea à lire les pages publiques '
        'de mon site web : modèles de bateaux et fiches techniques, logo, couleurs et bases. Ni photo de bateau ni texte ; rien n’est publié '
        'sans votre validation.</span></label>',
        '<p class="t-petit k-legal" data-analyse-etat></p>',
        '<div class="k-actions">' + bouton("data-relancer-analyse", "Relancer l’analyse de mon site", "secondaire", "refresh-cw")
        + '<span data-proprio hidden>' + bouton("data-valider-flotte hidden", "Valider toute ma flotte", "primaire") + "</span></div>",
        '<p class="t-petit k-legal" data-flotte-aide hidden>Retirez les bateaux que vous ne proposez pas, puis validez le reste en une fois.</p>',
        '<ul class="k-itin" data-flotte-liste></ul>',
        '<form class="k-form" data-form-bateau data-proprio hidden novalidate><h3 class="t-h3">Ajouter un bateau</h3><div class="k-grille">',
        champ("f-modele", "Modèle", saisie.format("f-modele", "modele", "text", 80, ' list="modeles-bateaux" required autocomplete="off"')),
        champ("f-annee", "Année", '<input class="n-champ__saisie" id="f-annee" name="annee" type="number" min="1970" max="2100" inputmode="numeric">'),
        champ("f-type", "Type", f'<select class="n-champ__saisie" id="f-type" name="type">{types}</select>'),
        champ("f-longueur", "Longueur (m)", '<input class="n-champ__saisie" id="f-longueur" name="longueur_m" type="number" min="4" max="60" step="0.01" inputmode="decimal">'),
        champ("f-tirant", "Tirant d’eau (m)", '<input class="n-champ__saisie" id="f-tirant" name="tirant_m" type="number" min="0.2" max="6" step="0.01" inputmode="decimal">'),
        '</div><datalist id="modeles-bateaux"></datalist>',
        '<p class="t-petit k-legal">Un modèle de la liste remplit le type et les dimensions du chantier ; vérifiez-les.</p>',
        '<div class="k-actions"><button class="n-btn n-btn--secondaire" type="submit">Ajouter à ma flotte</button></div></form>',
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p></section>'])
    return "".join([
        '<h1 class="t-h1">Mon entreprise</h1>',
        '<p class="k-chapo">Loueur, skipper, agence : préparez des itinéraires et envoyez-les à vos clients à vos couleurs, avec votre logo. '
        'Toute l’équipe partage la même marque ; chacun se connecte avec son propre compte.</p>',
        '<div class="k-ent" data-ent="aucune" hidden>',
        '<form class="k-groupe" data-form-creer-entreprise novalidate><h2 class="t-h3">Créer mon entreprise</h2>',
        champs_pro("e"),
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit">Créer</button></div></form>',
        '<form class="k-groupe" data-form-rejoindre novalidate><h2 class="t-h3">Rejoindre une équipe</h2>',
        '<p>Un collègue vous a envoyé un lien d’invitation : ouvrez-le, ou collez-le ici.</p>',
        champ("e-lien", "Lien d’invitation", saisie.format("e-lien", "lien", "text", 300, " required")),
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--secondaire" type="submit">Rejoindre</button></div></form>', "</div>",
        '<div class="k-groupe" data-ent="invitation" hidden><h2 class="t-h3">Invitation</h2>',
        '<p><strong data-ent-invite></strong> vous invite à rejoindre son équipe sur Portolea.</p>',
        '<div class="k-actions">' + bouton("data-accepter-invitation", "Rejoindre l’équipe", "primaire") + bouton("data-ignorer-invitation", "Ignorer", "discret") + "</div>",
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p></div>',
        '<div class="k-ent" data-ent="membre" hidden>',
        '<p class="t-lead"><strong data-ent-nom></strong> <span class="n-badge" data-ent-role></span> '
        '<span class="n-badge n-badge--succes" data-ent-verifiee hidden>' + icones.svg("badge-check") + "Marque vérifiée</span></p>",
        verification, '<div data-proprio hidden>', marque, "</div>", flotte, bases,
        '<p class="t-petit k-legal" data-membre-seul hidden>Seul un propriétaire modifie la marque et invite.</p>',
        equipe, "</div>"])


def options_types():
    """Types de la table flotte (007), communs à Ma flotte et à Mes bateaux."""
    return "".join(f'<option value="{v}">{e(n)}</option>' for v, n in (("cata", "Catamaran"), ("mono", "Voilier monocoque"),
                   ("moteur_lent", "Moteur, trawler"), ("moteur_semi", "Moteur, vedette"), ("moteur_rapide", "Moteur rapide")))


def panneau_bateaux():
    """Mes bateaux (D120, bourse lot 1) : la fiche publique du bateau d'un particulier, dans la table flotte (028). Les papiers
    restent dans « Bateau et équipage », sur l'appareil (D099) ; rien n'est public avant les annonces (lot 2)."""
    nombre = '<input class="n-champ__saisie" id="{0}" name="{1}" type="number" min="{2}" max="{3}" step="{4}" inputmode="{5}">'
    texte_ = '<input class="n-champ__saisie" id="{0}" name="{1}" type="text" maxlength="{2}"{3}>'
    options = lambda paires: "".join(f'<option value="{v}">{e(n)}</option>' for v, n in paires)  # noqa: E731
    cases = lambda paires: "".join(case(n, t) for n, t in paires)  # noqa: E731
    return "".join([
        '<h1 class="t-h1">Mes bateaux</h1>',
        '<p class="k-chapo">Ce que vos équipiers verront de votre bateau sur vos annonces. Les papiers, eux, ne quittent pas votre appareil.</p>',
        '<section class="k-groupe" data-bateaux data-max="5"><ul class="k-itin" data-bateaux-liste></ul>',
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p></section>',
        '<form class="k-form k-groupe" data-form-mon-bateau novalidate><h2 class="t-h3" data-bateau-titre>Ajouter un bateau</h2>',
        '<p class="t-petit k-legal" data-bateau-profil hidden>Repris de votre profil : complétez le modèle, puis enregistrez.</p>',
        '<div class="k-grille">',
        champ("mb-nom", "Nom du bateau <span class=\"t-petit\">(facultatif)</span>", texte_.format("mb-nom", "nom", 60, "")),
        champ("mb-modele", "Modèle", texte_.format("mb-modele", "modele", 80, ' list="modeles-bateaux" required autocomplete="off"'),
              "Un modèle de la liste remplit le type et les dimensions du chantier ; vérifiez-les."),
        champ("mb-annee", "Année", nombre.format("mb-annee", "annee", 1970, 2100, 1, "numeric")),
        champ("mb-type", "Type", f'<select class="n-champ__saisie" id="mb-type" name="type">{options_types()}</select>'),
        champ("mb-longueur", "Longueur (m)", nombre.format("mb-longueur", "longueur_m", 4, 60, 0.01, "decimal")),
        champ("mb-largeur", "Largeur (m)", nombre.format("mb-largeur", "largeur_m", 1, 20, 0.01, "decimal")),
        champ("mb-tirant", "Tirant d’eau (m)", nombre.format("mb-tirant", "tirant_m", 0.2, 6, 0.01, "decimal")),
        champ("mb-pavillon", "Pavillon", '<select class="n-champ__saisie" id="mb-pavillon" name="pavillon" data-pavillons><option value="">—</option></select>'),
        champ("mb-port", "Port d’attache", texte_.format("mb-port", "port", 160, ' list="ports-portolea" autocomplete="off"'),
              "Choisissez dans la liste des ports de Portolea."),
        champ("mb-usage", "Usage", '<select class="n-champ__saisie" id="mb-usage" name="usage">'
              + options((("", "—"), ("prive", "Plaisance privée"), ("location", "Location"), ("commerce", "Armé au commerce"))) + "</select>"),
        champ("mb-cabines", "Cabines", nombre.format("mb-cabines", "cabines", 0, 30, 1, "numeric")),
        champ("mb-couchettes", "Couchettes", nombre.format("mb-couchettes", "couchettes", 0, 30, 1, "numeric")),
        champ("mb-salles", "Salles d’eau", nombre.format("mb-salles", "salles_eau", 0, 30, 1, "numeric")),
        champ("mb-ce", "Catégorie de conception CE", '<select class="n-champ__saisie" id="mb-ce" name="categorie_ce">'
              + options((("", "—"), ("A", "A : en haute mer"), ("B", "B : au large"), ("C", "C : à proximité de la côte"), ("D", "D : en eaux protégées"))) + "</select>"),
        "</div>",
        '<fieldset class="k-groupe"><legend class="t-h3">Sécurité</legend><div class="k-grille">',
        champ("mb-radeau", "Radeau de survie (places)", nombre.format("mb-radeau", "radeau_places", 0, 30, 1, "numeric")), "</div>",
        cases((("balise", "Balise de détresse (EPIRB)"), ("ais", "AIS"), ("vhf_asn", "VHF avec ASN"), ("lignes_vie", "Harnais et lignes de vie"))),
        "</fieldset>",
        '<fieldset class="k-groupe"><legend class="t-h3">Confort à bord</legend>',
        cases((("dessalinisateur", "Dessalinisateur"), ("annexe", "Annexe"), ("solaire", "Panneaux solaires"), ("eolienne", "Éolienne"),
               ("groupe", "Groupe électrogène"), ("internet", "Internet en mer"))),
        "</fieldset>",
        case("par_defaut", "Mon bateau par défaut : il remplit l’itinéraire et accompagne mes avis."),
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit" data-bateau-envoyer>Ajouter ce bateau</button>'
        '<button class="n-btn n-btn--discret" type="button" data-bateau-annuler hidden>Annuler</button></div></form>',
        '<section class="k-groupe"><h2 class="t-h3">' + icones.svg("lock") + 'Sur cet appareil seulement</h2>',
        '<p>Immatriculation, numéro de coque (HIN), MMSI et indicatif, propriétaire et adresse, assurance, photos des papiers, '
        'passeports et liste d’équipage : Portolea ne les reçoit jamais.</p>',
        '<p><a href="#papiers">Bateau et équipage</a> les garde dans ce navigateur pour vos formalités.</p></section>'])


def espace():
    """L'espace membre : navigation + un panneau par onglet, remplis par compte.js."""
    lg = donnees.LANGUE
    onglets = [("apercu", "layout-dashboard", "Vue d’ensemble"), ("avis", "message-circle", "Mes avis"), ("photos", "image", "Mes photos"),
               ("lieux", "bookmark", "Lieux sauvegardés"), ("itineraires", "route", "Mes itinéraires"), ("bateaux", "sailboat", "Mes bateaux"), ("annonces", "users", "Mes annonces"), ("equipier", "badge-check", "Profil d’équipier"), ("messages", "message-circle", "Messages"), ("papiers", "ship-wheel", "Bateau et équipage"), ("entreprise", "users", "Mon entreprise"), ("suggestions", "map-pin-plus", "Mes suggestions"),
               ("profil", "user", "Profil"), ("connexions", "link", "Connexions"), ("donnees", "shield-check", "Données et confidentialité")]
    nav = ('<nav class="k-nav" aria-label="Espace membre"><ul>'
           + "".join(f'<li><a href="#{i}" data-onglet="{i}">{icones.svg(ic)}<span>{e(n)}</span></a></li>' for i, ic, n in onglets)
           + '</ul><button class="n-btn n-btn--discret k-sortir" type="button" data-deconnexion>' + icones.svg("log-out") + "Se déconnecter</button></nav>")
    compteurs = "".join(f'<li><span class="t-donnee" data-compteur="{c}">0</span><span>{n}</span></li>'
                        for c, n in (("avis", "avis"), ("photos", "photos"), ("lieux", "lieux sauvegardés"), ("itineraires", "itinéraires")))
    panneaux = {
        "apercu": "".join([
            '<h1 class="t-h1">Bonjour <span data-pseudo></span></h1>',
            '<p class="t-lead"><span class="n-badge n-badge--succes" data-role>membre</span> depuis le <span data-depuis></span>.</p>',
            f'<ul class="k-compteurs">{compteurs}</ul>',
            '<p class="k-chapo">Vos avis, photos et lieux sauvegardés se retrouvent ici. Pour commencer, '
            f'<a href="/{lg}/">cherchez une escale</a> et cliquez « Donnez votre avis » ou « Enregistrer ».</p>']),
        "avis": '<h1 class="t-h1">Mes avis et commentaires</h1><div data-liste="avis">'
                + vide("message-circle", "Vous n’avez pas encore donné d’avis. Chaque avis compte dans le Portolea score du lieu.",
                       (f"/{lg}/", "Trouver un mouillage")) + "</div>",
        "photos": '<h1 class="t-h1">Mes photos</h1><p class="t-petit k-legal">Chaque photo est relue avant publication ; les données de position '
                  'de l’appareil sont retirées à l’envoi.</p><div data-liste="photos">'
                  + vide("image", "Aucune photo pour l’instant. Ajoutez-les depuis la fiche d’un lieu.") + "</div>",
        "lieux": '<h1 class="t-h1">Lieux sauvegardés</h1><p class="k-chapo">Des listes pour préparer une croisière ou garder une envie. '
                 'Repères seulement : rien ici n’est une route de navigation.</p><div data-liste="lieux">'
                 + vide("bookmark", "Aucun lieu sauvegardé. Sur une fiche, « Enregistrer » l’ajoute ici.", (f"/{lg}/antilles/", "Toutes les destinations")) + "</div>",
        "itineraires": '<h1 class="t-h1">Mes itinéraires</h1><div data-liste="itineraires">'
                       + vide("route", "Enchaînez des escales, notez vos dates, exportez en GPX. Privé tant que vous ne le partagez pas.",
                              (f"/{lg}/itineraires/nouveau/", "Préparer un itinéraire")) + "</div>"
                       + '<p class="t-petit k-legal">' + icones.svg("link") + 'Un lien envoyé s’ouvre sans compte ; « Révoquer » le coupe aussitôt.</p>',
        "entreprise": panneau_entreprise(),
        "bateaux": panneau_bateaux(),  # D120 : fiche publique du bateau, papiers sur l’appareil
        "annonces": '<h1 class="t-h1">Mes annonces</h1>'  # D120 lot 2 : la bourse aux équipiers
                    + f'<p class="k-actions"><a class="n-btn n-btn--primaire" href="/{lg}/equipiers/publier/">{icones.svg("plus")}Publier une annonce</a>'
                    + f'<a class="n-btn n-btn--secondaire" href="/{lg}/equipiers/">Voir toutes les annonces</a></p><div data-liste="annonces">'
                    + vide("users", "Un trajet, des dates, des places : publiez une annonce pour trouver un équipage, ou vos disponibilités pour embarquer.")
                    + "</div>" + '<section class="k-groupe" data-alertes hidden><h2 class="t-h3">Mes alertes de trajet</h2>'  # D120 lot 4
                    + '<p class="t-petit">Un e-mail dès qu’une annonce correspond. Créez-en depuis une recherche de la bourse.</p><ul class="k-itin" data-alertes-liste></ul></section>'
                    + '<section class="k-groupe" data-mes-missions hidden><h2 class="t-h3">Mes missions</h2>'  # D120 lot 7
                    + '<p class="t-petit">Les candidatures reçues&nbsp;: retenez-en une, puis écrivez au marin par la messagerie.</p><ul class="k-itin" data-missions-liste></ul></section>'
                    + '<section class="k-groupe" data-mes-candidatures hidden><h2 class="t-h3">Mes candidatures</h2><ul class="k-itin" data-candidatures-liste></ul></section>',
        "equipier": '<link rel="stylesheet" href="/assets/equipiers.css">' + page_bourse_compte.panneau_equipier(),  # D120 lot 3
        "messages": page_bourse_compte.panneau_messages(),
        "papiers": page_papiers.panneau(),  # D099 : papiers gardés sur l’appareil seulement
        "suggestions": '<h1 class="t-h1">Mes suggestions</h1>'  # D077 : le bouton reste quand la liste se remplit
                       + f'<p><a class="n-btn n-btn--primaire" href="/{lg}/proposer-un-lieu/">{icones.svg("map-pin-plus")}Proposer un lieu</a></p>'
                       + '<div data-liste="suggestions">'
                       + vide("map-pin-plus", "Un lieu manque, une position ou un service a changé ? Proposez-le : un modérateur relit avant publication.")
                       + "</div>",
        "profil": "".join([
            '<h1 class="t-h1">Profil</h1>', '<form class="k-form" data-form-profil novalidate>',
            champ("p-pseudo", "Pseudo", '<input class="n-champ__saisie" id="p-pseudo" name="pseudo" type="text" minlength="3" maxlength="30" required>'),
            champ("p-langue", "Langue", f'<select class="n-champ__saisie" id="p-langue" name="langue">{options_langues()}</select>'),
            '<p class="t-petit k-legal">' + icones.svg("sailboat") + 'Votre bateau, son type et son tirant d’eau se règlent dans <a href="#bateaux">Mes bateaux</a>.</p>',  # D120 : le bateau par défaut remplit profils.bateau
            '<fieldset class="k-groupe"><legend class="t-h3">Préférences</legend>',
            champ("u-longueur", "Unité de longueur", '<select class="n-champ__saisie" id="u-longueur" name="unite_longueur"><option value="m">mètres</option><option value="ft">pieds</option></select>'),
            case("avatar", "Afficher ma photo de profil (reprise de mon compte de connexion) à côté de mon pseudo."),
            case("alertes", "Me prévenir par e-mail quand mon avis est publié ou refusé."),
            case("voyages", "M’écrire après mes voyages pour me proposer de noter mes escales."),  # D083 : cochée par défaut
            case("messages_courriel", "Me prévenir par e-mail quand un membre m’écrit (sans recopier le message)."),  # D120 lot 3
            "</fieldset>",
            '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
            '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit">Enregistrer</button></div>', "</form>"]),
        "connexions": "".join([
            '<h1 class="t-h1">Connexions</h1>', '<p class="k-chapo">Les comptes qui ouvrent votre espace Portolea. Liez-en plusieurs pour ne jamais rester dehors.</p>',
            '<ul class="k-identites" data-identites></ul>', '<h2 class="t-h3">Lier un autre compte</h2>', '<div data-lier></div>',
            '<h2 class="t-h3">Sessions</h2>', '<p>Fermer votre espace sur tous les appareils où vous êtes connecté.</p>',
            '<button class="n-btn n-btn--secondaire" type="button" data-deconnexion-partout>Se déconnecter partout</button>']),
        "donnees": "".join([
            '<h1 class="t-h1">Données et confidentialité</h1>',
            '<h2 class="t-h3">Ce que Portolea garde de vous</h2>',
            '<ul class="k-puces"><li>Votre e-mail (jamais affiché) et votre pseudo.</li><li>Vos avis, photos, lieux sauvegardés, itinéraires et suggestions.</li>'
            '<li>Vos consentements : <span data-consentements>chargement…</span></li></ul>',
            '<h2 class="t-h3">Exporter mes données</h2>', '<p>Un fichier JSON avec tout ce qui précède (droit à la portabilité).</p>',
            '<button class="n-btn n-btn--secondaire" type="button" data-exporter>' + icones.svg("download") + "Télécharger mes données</button>",
            '<div class="k-danger"><h2 class="t-h3">Supprimer mon compte</h2>',
            '<p>Immédiat et définitif : profil, lieux sauvegardés, itinéraires privés et préférences sont effacés. Vos avis déjà publiés '
            'restent, signés « membre supprimé », et vos photos, sans nom d’auteur ; supprimez-les d’abord un par un si vous ne le souhaitez pas.</p>',
            case("confirmer", "Je comprends que cette action ne peut pas être annulée."),
            '<button class="n-btn n-btn--danger" type="button" data-supprimer-compte disabled>Supprimer définitivement mon compte</button></div>']),
    }
    corps = "".join(f'<section class="k-panneau" data-panneau="{i}" hidden>{panneaux[i]}</section>' for i, _, _ in onglets)
    return "".join(['<section class="k-espace" data-etat="membre" hidden>', nav, f'<div class="k-panneaux">{corps}</div>', "</section>"])


def page_espace(config):
    contenu = "".join([
        '<div class="s-contenu"><div class="s-section k-section">',
        '<p class="k-attente" data-etat="attente">Connexion en cours…</p>',
        f'<p class="k-attente" data-etat="anonyme" hidden>Vous n’êtes pas connecté. <a href="/{donnees.LANGUE}/compte/connexion/">Se connecter</a></p>',
        '<p class="n-alerte n-alerte--danger k-erreur k-erreur--page" role="alert" hidden></p>',
        finalisation(), espace(), "</div></div>"])
    return _page("compte", f"{donnees.LANGUE}/compte/index.html", "Mon espace",
                 "Votre espace membre Portolea : avis, photos, lieux sauvegardés, itinéraires, profil et données.", contenu, "espace", config)


def construire():
    config = configuration()
    return [page_connexion(config), page_inscription(config), page_espace(config)]
