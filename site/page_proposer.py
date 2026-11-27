"""Page « Proposer un lieu » (D042, docs/AVIS.md §7 ; parcours en étapes D077) : un membre propose un mouillage, un port ou un
quai absent du site, en quatre étapes : le genre, la position (carte, coordonnées ou « Ma position », doublons à moins de
1 000 m, refus à 200 m), le nom, puis des détails facultatifs (pourquoi y aller, le niveau 2 du formulaire d'avis construit par
le script depuis /assets/avis.json, ou le bloc port). Les trois premières suffisent à créer la fiche : on peut envoyer dès le nom.
Toujours relu par un modérateur. proposer.js parle à Supabase ; sans configuration, démo. Hors moteurs de recherche.
"""
import donnees
import page_compte
from composants import SITE_URL, e, icones, json_ld, noeuds_site, typo

# Un quai part dans suggestions comme un port (type_lieu port_marina, contenu.port.genre = quai) : l'admin en fait un « Port / quai ».
TYPES = [("mouillage", "Mouillage", "anchor", "À l’ancre ou sur bouée, dans une baie ou devant une plage"),
         ("port_marina", "Port ou marina", "sailboat", "Places à quai ou au ponton, avec une capitainerie"),
         ("quai", "Quai ou ponton", "ship", "Pour l’annexe, l’eau, le carburant ou l’avitaillement")]
CHEMIN = f"/{donnees.LANGUE}/proposer-un-lieu/"
ETAPES = ("Le genre", "La position", "Le nom", "Les détails")


def _actions(*boutons):
    return '<div class="v-actions w-actions">' + "".join(boutons) + "</div>"


RETOUR = f'<button class="n-btn n-btn--secondaire" type="button" data-retour>{icones.svg("arrow-left")}Retour</button>'
CONTINUER = f'<button class="n-btn n-btn--primaire" type="button" data-suivant>Continuer{icones.svg("chevron-right")}</button>'
DETAILS = f'<button class="n-btn n-btn--secondaire" type="button" data-suivant>{icones.svg("plus")}Ajouter des détails</button>'
ENVOYER = f'<button class="n-btn n-btn--primaire" type="submit" data-envoyer>{icones.svg("send")}Proposer ce lieu</button>'


def formulaire():
    types = "".join(f'<label class="w-type"><input type="radio" name="type_lieu" value="{v}">{icones.svg(i)}'
                    f'<span class="w-type__nom">{e(l)}</span><span class="w-type__aide t-petit">{e(a)}</span></label>' for v, l, i, a in TYPES)
    port = ('<fieldset class="v-bloc" data-si-port hidden><legend class="t-h3">Le port ou le quai</legend>'
            '<div class="k-grille">'
            '<div class="n-champ"><label class="n-champ__label" for="w-vhf">Canal VHF</label><input class="n-champ__saisie" id="w-vhf" name="port_vhf" maxlength="20"></div>'
            '<div class="n-champ"><label class="n-champ__label" for="w-tel">Téléphone</label><input class="n-champ__saisie" id="w-tel" name="port_telephone" maxlength="30"></div>'
            '<div class="n-champ"><label class="n-champ__label" for="w-places">Places visiteurs</label><input class="n-champ__saisie" id="w-places" name="port_places" type="number" min="0" max="2000"></div>'
            '<div class="n-champ"><label class="n-champ__label" for="w-tirant">Tirant d’eau au ponton (m)</label><input class="n-champ__saisie" id="w-tirant" name="port_tirant_m" type="number" min="0" max="20" step="0.1"></div>'
            '</div></fieldset>')
    recap = '<p class="w-recap t-petit" data-recap></p>'
    return (
        '<form class="v-form w-form" data-etat="formulaire" hidden novalidate>'
        f'<div class="w-progression"><p class="t-petit" data-progression aria-live="polite">Étape 1 sur {len(ETAPES)} · {ETAPES[0]}</p>'
        f'<div class="w-progression__barre"><span data-barre style="width:{100 // len(ETAPES)}%"></span></div></div>'
        '<fieldset class="v-champ w-etape" data-etape="1"><legend class="t-h3">Quel genre de lieu&nbsp;?</legend>'
        f'<div class="w-types" role="group">{types}</div></fieldset>'
        '<fieldset class="v-champ w-etape" data-etape="2" hidden><legend class="t-h3">Où est-il&nbsp;?</legend>'
        '<p class="t-petit v-aide">Cliquez sur la carte, déplacez le repère, ou écrivez les coordonnées (14°28.5\'N 61°05\'W ou 14.475, -61.083). '
        'Un repère, pas un point d’approche.</p>'
        '<div class="w-carte" id="w-carte" aria-label="Carte pour placer le lieu"></div>'
        '<div class="w-position"><input class="n-champ__saisie" name="position" type="text" placeholder="Latitude, longitude" aria-label="Coordonnées" autocomplete="off">'
        f'<button class="n-btn n-btn--secondaire" type="button" data-ma-position>{icones.svg("navigation")}Ma position</button></div>'
        '<div class="w-doublons" data-doublons hidden></div>'
        f'{_actions(RETOUR, CONTINUER)}</fieldset>'
        '<fieldset class="v-champ w-etape" data-etape="3" hidden><legend class="t-h3">Comment s’appelle-t-il&nbsp;?</legend>'
        f'{recap}'
        '<div class="n-champ"><label class="n-champ__label" for="w-nom">Nom, tel que les marins l’appellent</label>'
        '<input class="n-champ__saisie" id="w-nom" name="nom" type="text" minlength="3" maxlength="80" required></div>'
        '<div class="n-champ"><label class="n-champ__label" for="w-autres">Autres noms <span class="v-facultatif">facultatif</span></label>'
        '<input class="n-champ__saisie" id="w-autres" name="autres_noms" type="text" maxlength="120" placeholder="Nom sur la carte, nom local…"></div>'
        '<p class="t-petit v-aide">C’est suffisant pour créer la fiche. Vous pouvez envoyer maintenant, ou ajouter ce que vous savez du lieu.</p>'
        f'{_actions(RETOUR, DETAILS, ENVOYER)}</fieldset>'
        '<fieldset class="v-champ w-etape" data-etape="4" hidden><legend class="t-h3">Ce que vous en savez <span class="v-facultatif">facultatif</span></legend>'
        f'{recap}'
        '<div class="n-champ"><label class="n-champ__label" for="w-texte">Pourquoi y aller&nbsp;?</label>'
        '<textarea class="n-champ__saisie v-texte" id="w-texte" name="texte" maxlength="1000" rows="4" '
        'placeholder="Abri, fond, ce qu’on y trouve, ce qu’il faut savoir avant d’y aller…"></textarea>'
        '<p class="n-champ__aide t-petit"><span data-compteur>0</span> / 1000</p></div>'
        f'{port}<div data-niveau2-contenu></div>'
        f'{_actions(RETOUR, ENVOYER)}</fieldset>'
        '<p class="k-erreur n-alerte n-alerte--danger" data-erreur hidden role="alert"></p>'
        f'<p class="t-petit v-legal">{icones.svg("info")}<span>Un modérateur vérifie la position et publie la fiche sous quelques jours. '
        'Vous suivez l’avancement dans <a href="/fr/compte/#suggestions">Mes suggestions</a>.</span></p></form>')


def contenu(config):
    connexion = ('<div class="v-etat" data-etat="connexion" hidden><p>Connectez-vous pour proposer un lieu&nbsp;: gratuit, sans mot de passe, votre pseudo signe la proposition.</p>'
                 '<ul class="k-fournisseurs" role="list" data-fournisseurs-liste></ul></div>')
    demo = '<div class="v-etat" data-etat="demo" hidden><p>La connexion n’est pas encore activée sur ce site de test&nbsp;: les propositions arrivent avec l’ouverture.</p></div>'
    attente = f'<div class="v-etat" data-etat="attente" hidden><p>{icones.svg("loader")} Un instant…</p></div>'
    merci = (f'<div class="v-etat" data-etat="merci" hidden><p class="v-merci">{icones.svg("circle-check")}<span>Merci&nbsp;! Un modérateur vérifie la position et publie la fiche sous quelques jours.</span></p>'
             '<p>Vous suivez l’avancement dans <a href="/fr/compte/#suggestions">Mes suggestions</a>.</p>'
             '<p><a class="n-btn n-btn--secondaire" href="/fr/proposer-un-lieu/">Proposer un autre lieu</a></p></div>')
    return (f'<link rel="stylesheet" href="/assets/compte.css?v={page_compte.VERSION}"><link rel="stylesheet" href="/assets/avis.css">'
            f'<div class="s-contenu w-proposer" data-supabase-url="{e(config["url"])}" data-supabase-cle="{e(config["cle"])}" '
            f'data-index="/assets/recherche.json" data-fond="/assets/carte/antilles.pmtiles" data-polices="/assets/carte/polices/">'
            '<h1 class="t-h1">Proposer un mouillage, un port ou un quai</h1>'
            '<p class="t-lead">Un lieu manque sur Portolea&nbsp;? Trois informations suffisent&nbsp;: son genre, sa position et son nom. Un modérateur vérifie '
            'et la fiche paraît avec vous comme premier contributeur.</p>'
            f'{attente}{demo}{connexion}{formulaire()}{merci}</div>')


def construire():
    config = page_compte.configuration()
    graphe = noeuds_site()
    return [{"nom": "proposer-un-lieu", "chemin": CHEMIN.strip("/") + "/index.html", "url": f"{SITE_URL}{CHEMIN}",
             "titre": "Proposer un lieu | Portolea", "description": "Proposez un mouillage, un port ou un quai absent du guide : "
             "son genre, sa position sur la carte, son nom. Vérifié par un modérateur avant publication.",
             "json_ld": json_ld(graphe), "contenu": typo(contenu(config)), "contenu_apercu": None, "symboles": "",
             "scripts": ["site.js", "carte.js", "avis.js", "proposer.js"], "index": False}]
