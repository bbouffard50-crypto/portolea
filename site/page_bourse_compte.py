"""Bourse aux équipiers (D120, lot 3) dans l'espace membre : « Profil d'équipier » (présentation, papiers lus sur l'appareil)
et « Messages » (conversations entre membres, avis croisés). Remplis par bourse-compte.js ; base : migration 030.
Les photos des papiers sont lues dans le navigateur (papiers.js, Tesseract) puis oubliées : la base ne reçoit que le type de
document et le mois de fin de validité, et pose elle-même la date de lecture (D099, BOURSE-EQUIPIERS § 7 Q3).
"""
import donnees
import page_compte
from composants import e, icones

# Ordre d'affichage des papiers ; les clés sont celles de papiers_lus_valides (030).
PAPIERS = (("identite", "Pièce d’identité (passeport ou carte)"), ("permis_cotier", "Permis plaisance option côtière"),
           ("permis_hauturier", "Permis plaisance extension hauturière"), ("crr", "Certificat radio (CRR, SRC, ROC)"),
           ("stcw", "Formation STCW"), ("yachtmaster", "Yachtmaster (RYA)"), ("premiers_secours", "Premiers secours (PSC1, First Aid)"),
           ("plongee", "Niveau de plongée"))
COMPETENCES = (("cuisine", "Cuisine"), ("mecanique", "Mécanique"), ("electricite", "Électricité"), ("voilerie", "Voilerie, matelotage"),
               ("navigation", "Navigation, cartes"), ("meteo", "Météo"), ("premiers_secours", "Premiers secours"), ("plongee", "Plongée"),
               ("peche", "Pêche"), ("photo", "Photo, vidéo"), ("enfants", "S’occuper d’enfants"), ("regate", "Régate"))
EXPERIENCES = (("aucune", "Débutant"), ("navigue", "A déjà navigué"), ("quarts", "Sait tenir un quart de nuit"), ("confirme", "Équipier confirmé"))
CRITERES = (("fiabilite", "Fiabilité"), ("ambiance", "Ambiance à bord"), ("competence", "Compétence"), ("securite", "Sécurité"),
            ("partage", "Partage des tâches et des frais"))


def panneau_equipier():
    champ, case = page_compte.champ, page_compte.case
    lg = donnees.LANGUE
    diplomes = "".join(f'<option value="{k}">{e(n)}</option>' for k, n in PAPIERS[1:])
    return "".join([
        '<h1 class="t-h1">Mon profil d’équipier</h1>',
        '<p class="k-chapo">Ce que les skippers et les équipiers voient de vous sur la bourse aux équipiers. '
        f'<a href="/{lg}/equipiers/" >Voir les annonces</a></p>',
        '<section class="k-groupe" data-papiers-lus><h2 class="t-h3">' + icones.svg("shield-check") + 'Papiers lus sur l’appareil</h2>',
        '<p>Votre téléphone lit la photo du document, ici, puis l’oublie&nbsp;: rien n’est envoyé à Portolea. Seuls le type de document '
        'et la date de lecture s’affichent sur votre profil, avec la mention «&nbsp;lu sur l’appareil le …&nbsp;». '
        'Portolea ne vérifie pas le document lui-même.</p>',
        '<ul class="b-papiers" data-papiers-liste></ul>',
        '<div class="k-actions"><label class="n-btn n-btn--primaire b-fichier">' + icones.svg("camera")
        + '<span>Faire lire ma pièce d’identité</span><input type="file" accept="image/*" capture="environment" data-lire-identite hidden></label></div>',
        '<p class="t-petit">La bande de deux ou trois lignes en bas du passeport ou au dos de la carte d’identité. Une pièce lue et valide '
        'ouvre la messagerie&nbsp;: seuls les profils vérifiés écrivent aux membres.</p>',
        '<div class="k-grille b-diplome">',
        champ("b-diplome", "Diplôme ou certificat", f'<select class="n-champ__saisie" id="b-diplome" name="diplome">{diplomes}</select>'),
        '<div class="k-actions"><label class="n-btn n-btn--secondaire b-fichier">' + icones.svg("camera")
        + '<span>Faire lire ce diplôme</span><input type="file" accept="image/*" capture="environment" data-lire-diplome hidden></label></div></div>',
        '<p class="t-petit">Le nom écrit sur le diplôme doit être celui de la pièce d’identité lue sur cet appareil.</p>',
        '<p class="n-alerte b-retour" role="status" hidden data-lecture-retour></p></section>',
        '<form class="k-form k-groupe" data-form-equipier novalidate>',
        case("visible", "Montrer mon profil aux membres de la bourse aux équipiers (jamais aux moteurs de recherche)."),
        champ("b-presentation", "Présentation", '<textarea class="n-champ__saisie" id="b-presentation" name="presentation" maxlength="1000" rows="5"></textarea>',
              "Vos navigations, ce que vous aimez faire à bord. Ni numéro, ni e-mail, ni lien : les membres vous écrivent par Portolea."),
        '<div class="k-grille">',
        champ("b-experience", "Expérience", '<select class="n-champ__saisie" id="b-experience" name="experience">'
              + "".join(f'<option value="{v}">{e(t)}</option>' for v, t in EXPERIENCES) + "</select>"),
        champ("b-milles", "Milles parcourus (déclarés)", '<input class="n-champ__saisie" id="b-milles" name="milles" type="number" min="0" max="500000" step="1" inputmode="numeric">',
              "Les milles confirmés par les avis croisés s’affichent à côté."),
        champ("b-zones", "Zones de navigation", '<input class="n-champ__saisie" id="b-zones" name="zones" type="text" maxlength="200" placeholder="Méditerranée, Atlantique, Pacifique…">'),
        champ("b-disponible", "Disponibilités", '<input class="n-champ__saisie" id="b-disponible" name="disponible" type="text" maxlength="200" placeholder="Janvier à avril 2027, transat retour…">'),
        "</div>",
        '<fieldset class="k-groupe"><legend class="t-h3">Langues parlées</legend>'
        + "".join(case(f"langue_{v}", e(t)) for v, t in (("fr", "Français"), ("en", "Anglais"), ("es", "Espagnol"), ("de", "Allemand"),
                                                         ("it", "Italien"), ("pl", "Polonais"), ("nl", "Néerlandais"), ("pt", "Portugais"))) + "</fieldset>",
        '<fieldset class="k-groupe"><legend class="t-h3">Ce que je sais faire à bord</legend>'
        + "".join(case(f"competence_{v}", e(t)) for v, t in COMPETENCES) + "</fieldset>",
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit">Enregistrer</button>'
        '<a class="n-btn n-btn--discret" data-voir-profil hidden href="#">Voir mon profil public</a></div></form>'])


def panneau_messages():
    champ = page_compte.champ
    notes = "".join(f'<option value="{n}">{n}</option>' for n in (5, 4, 3, 2, 1))
    criteres = "".join(champ(f"b-c-{k}", e(t), f'<select class="n-champ__saisie" id="b-c-{k}" name="{k}"><option value="">—</option>{notes}</select>')
                       for k, t in CRITERES)
    return "".join([
        '<h1 class="t-h1">Messages</h1>',
        '<p class="n-alerte n-alerte--attention" data-non-verifie hidden>' + icones.svg("shield-check")
        + '<span>Pour écrire aux membres, faites d’abord lire votre pièce d’identité dans <a href="#equipier">Mon profil d’équipier</a>.</span></p>',
        '<div class="b-messagerie"><ul class="b-conversations" data-conversations></ul>',
        '<section class="b-fil" data-fil hidden><header class="b-fil__tete"><button class="n-btn n-btn--discret" type="button" data-fil-fermer>'
        + icones.svg("arrow-left") + '<span>Conversations</span></button><p class="b-fil__titre" data-fil-titre></p>'
        '<button class="n-btn n-btn--secondaire" type="button" data-donner-avis hidden>Donner mon avis</button></header>',
        '<ol class="b-messages" data-messages aria-live="polite"></ol>',
        '<form class="b-ecrire" data-form-message>'
        '<textarea class="n-champ__saisie" id="b-message" name="texte" maxlength="2000" rows="3" required aria-label="Votre message"></textarea>'
        '<button class="n-btn n-btn--primaire" type="submit">Envoyer</button></form>',
        '<p class="t-petit">Ne payez jamais d’acompte avant d’avoir rencontré l’autre membre. Un message qui en demande un, ou qui vous gêne&nbsp;: '
        '<button class="b-lien" type="button" data-signaler-message>signalez-le</button>.</p></section></div>',
        '<div data-vide-messages>' + page_compte.vide("message-circle", "Aucune conversation. Écrivez à un skipper ou à un équipier depuis son annonce.",
                                                       (f"/{donnees.LANGUE}/equipiers/", "Voir les annonces")) + "</div>",
        '<dialog class="q-dialogue" data-dialogue-avis aria-labelledby="b-t-avis"><form method="dialog" class="k-form" data-form-avis-equipage>',
        '<h2 class="t-h2" id="b-t-avis">Votre avis sur <span data-avis-qui></span></h2>',
        '<p class="t-petit">Double aveugle&nbsp;: votre avis reste caché jusqu’à ce que l’autre ait donné le sien, ou 14 jours. '
        'Il ne se modifie plus ensuite.</p>',
        champ("b-note", "Note d’ensemble", f'<select class="n-champ__saisie" id="b-note" name="note" required>{notes}</select>'),
        f'<div class="k-grille">{criteres}</div>',
        champ("b-avis-milles", "Milles faits ensemble", '<input class="n-champ__saisie" id="b-avis-milles" name="milles" type="number" min="0" max="10000" inputmode="numeric">'),
        champ("b-avis-texte", "Votre avis", '<textarea class="n-champ__saisie" id="b-avis-texte" name="texte" maxlength="1000" rows="4"></textarea>'),
        '<p class="n-alerte n-alerte--danger k-erreur" role="alert" hidden></p>',
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit" value="envoyer">Publier mon avis</button>'
        '<button class="n-btn n-btn--discret" type="button" data-fermer>Annuler</button></div></form></dialog>'])
