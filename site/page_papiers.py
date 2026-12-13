"""Onglet « Bateau et équipage » de l'espace membre (D099) : papiers saisis une fois, gardés sur l'appareil du membre seulement
(décision du fondateur, 13/12/2026), puis rendus sous la forme que demandent les formulaires de clearance : fichier
d'équipage pour SailClear, liste d'équipage imprimable. Rempli et piloté par assets/papiers.js ; rien ne part vers nos serveurs.
"""
from composants import e, icones


def _champ(id_, label, saisie):
    return f'<div class="n-champ"><label class="n-champ__label" for="{id_}">{label}</label>{saisie}</div>'


def _texte(prefixe, nom, label, max_=80, mode=""):
    mode = f' inputmode="{mode}"' if mode else ""
    return _champ(f"{prefixe}-{nom}", label, f'<input class="n-champ__saisie" id="{prefixe}-{nom}" name="{nom}" type="text" maxlength="{max_}" autocomplete="off"{mode}>')


def _nombre(prefixe, nom, label, max_):
    return _champ(f"{prefixe}-{nom}", label, f'<input class="n-champ__saisie" id="{prefixe}-{nom}" name="{nom}" type="number" min="0" max="{max_}" step="0.01" inputmode="decimal">')


def _date(prefixe, nom, label):
    return _champ(f"{prefixe}-{nom}", label, f'<input class="n-champ__saisie" id="{prefixe}-{nom}" name="{nom}" type="date">')


def _choix(prefixe, nom, label, options):
    o = "".join(f'<option value="{v}">{e(n)}</option>' for v, n in options)
    return _champ(f"{prefixe}-{nom}", label, f'<select class="n-champ__saisie" id="{prefixe}-{nom}" name="{nom}">{o}</select>')


def _pays(prefixe, nom, label):
    """Liste des pays remplie par papiers.js, dans la langue de la page (noms du navigateur)."""
    return _champ(f"{prefixe}-{nom}", label, f'<select class="n-champ__saisie" id="{prefixe}-{nom}" name="{nom}" data-pays><option value="">—</option></select>')


def _photo(quoi, libelle, aide):
    """Bouton photo ou fichier : l'appareil photo ou la galerie au choix du téléphone ; lecture par assets/papiers.js."""
    return (f'<div class="k-photo"><label class="n-btn n-btn--secondaire k-fichier">{icones.svg("camera")}{libelle}'
            f'<input type="file" accept="image/*" data-photo-{quoi} hidden></label>'
            f'<p class="n-champ__aide t-petit">{aide}</p><p class="n-alerte k-photo-retour" data-retour-{quoi} role="status" hidden></p>'
            + f'<details class="k-texte-lu" data-texte-lu-{quoi} hidden><summary>Texte lu sur la photo</summary><pre></pre></details>'
            + "</div>")


def _grille(*champs):
    return '<div class="k-grille">' + "".join(champs) + "</div>"


def bateau():
    p = "pb"
    return "".join([
        '<form class="k-form k-form--large" data-papiers-bateau novalidate>',
        '<fieldset class="k-groupe"><legend class="t-h3">Le bateau</legend>',
        _photo("bateau", "Photo ou fichier des papiers du bateau",
               "Acte de francisation, certificat d’enregistrement ou carte de circulation : ce qui est reconnu se remplit seul, "
               "vérifiez-le et complétez le reste. La photo est lue sur cet appareil, puis oubliée : elle n’est ni envoyée ni gardée."),
        _grille(_texte(p, "nom", "Nom du bateau", 60),
                _choix(p, "type", "Type", (("", "—"), ("voilier", "Voilier"), ("catamaran", "Catamaran"), ("moteur", "Bateau à moteur"), ("autre", "Autre"))),
                _pays(p, "pavillon", "Pavillon"),
                _texte(p, "immatriculation", "Numéro d’immatriculation", 40),
                _texte(p, "port_attache", "Port d’attache", 60),
                _texte(p, "hin", "Numéro de coque (HIN ou CIN)", 20),
                _texte(p, "mmsi", "MMSI", 9, "numeric"),
                _texte(p, "indicatif", "Indicatif radio", 12),
                _nombre(p, "longueur", "Longueur (m)", 200), _nombre(p, "largeur", "Largeur (m)", 60),
                _nombre(p, "tirant", "Tirant d’eau (m)", 20), _nombre(p, "jauge", "Jauge brute (tx)", 100000),
                _texte(p, "annee", "Année de construction", 4, "numeric"),
                _texte(p, "couleur", "Couleur de coque", 30),
                _choix(p, "materiau", "Matériau de coque", (("", "—"), ("polyester", "Polyester"), ("aluminium", "Aluminium"), ("acier", "Acier"),
                                                            ("bois", "Bois"), ("autre", "Autre"))),
                _texte(p, "moteurs", "Moteurs (nombre, marque, puissance)", 80)),
        "</fieldset>",
        '<fieldset class="k-groupe"><legend class="t-h3">Propriétaire et assurance</legend>',
        _grille(_texte(p, "proprietaire", "Propriétaire (nom ou société)", 80),
                _texte(p, "proprietaire_adresse", "Adresse du propriétaire", 160),
                _texte(p, "assurance", "Assureur et numéro de police", 80)),
        "</fieldset>",
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit">Enregistrer sur cet appareil</button></div>',
        "</form>"])


def personne():
    p = "pp"
    return "".join([
        '<form class="k-form k-form--large" data-papiers-personne novalidate hidden>',
        '<fieldset class="k-groupe"><legend class="t-h3" data-titre-personne>Ajouter une personne</legend>',
        _photo("passeport", "Photo ou fichier du passeport",
               "Photographiez la page photo à plat, sans reflet, les deux lignes du bas bien nettes. La photo est lue sur cet appareil, "
               "puis oubliée : elle n’est ni envoyée ni gardée."),
        '<div class="n-champ"><label class="n-champ__label" for="pp-mrz">Ou collez les deux lignes du bas</label>',
        '<textarea class="n-champ__saisie k-mrz" id="pp-mrz" rows="2" spellcheck="false" autocapitalize="characters" autocomplete="off" '
        'aria-describedby="pp-mrz-aide" placeholder="P&lt;FRA…"></textarea>',
        '<p class="n-champ__aide t-petit" id="pp-mrz-aide">Les lignes avec des « &lt; », en bas de la page photo. Sur téléphone, le clavier sait '
        'souvent les lire avec l’appareil photo (« Scanner du texte »). Les champs se remplissent seuls ; vérifiez-les.</p>',
        '<div class="k-actions"><button class="n-btn n-btn--secondaire" type="button" data-lire-mrz>' + icones.svg("camera") + "Lire</button></div></div>",
        '<p class="n-alerte k-mrz-retour" role="status" hidden></p>',
        _grille(_texte(p, "prenom", "Prénom", 60), _texte(p, "autres_prenoms", "Autres prénoms", 60), _texte(p, "nom", "Nom", 60),
                _choix(p, "sexe", "Sexe", (("", "—"), ("F", "Femme"), ("M", "Homme"), ("X", "Autre"))),
                _date(p, "naissance", "Date de naissance"), _pays(p, "pays_naissance", "Pays de naissance"),
                _pays(p, "nationalite", "Nationalité"),
                _choix(p, "role", "À bord", (("equipier", "Équipier"), ("capitaine", "Capitaine"), ("passager", "Passager"))),
                _choix(p, "etat_civil", "État civil", (("", "—"), ("celibataire", "Célibataire"), ("marie", "Marié(e)"), ("divorce", "Divorcé(e)"), ("veuf", "Veuf ou veuve"))),
                _texte(p, "profession", "Profession", 60)),
        _grille(_choix(p, "document", "Pièce d’identité", (("passeport", "Passeport"), ("identite", "Carte d’identité"))),
                _texte(p, "numero", "Numéro", 20), _pays(p, "pays_emission", "Pays de délivrance"),
                _date(p, "emission", "Délivré le"), _date(p, "expiration", "Expire le")),
        _texte(p, "adresse", "Adresse de résidence", 160),
        "</fieldset>",
        '<div class="k-actions"><button class="n-btn n-btn--primaire" type="submit">Enregistrer sur cet appareil</button>'
        '<button class="n-btn n-btn--discret" type="button" data-annuler-personne>Annuler</button></div>',
        "</form>"])


def page_compte_version():
    import page_compte  # version de cache posée par build.py sur page_compte
    return page_compte.VERSION


def panneau():
    return "".join([
        f'<link rel="stylesheet" href="/assets/papiers.css?v={page_compte_version()}">',
        '<h1 class="t-h1">Bateau et équipage</h1>',
        '<div class="n-alerte n-alerte--succes k-rassure">' + icones.svg("shield-check")
        + '<div><p><strong>Vos papiers restent sur cet appareil.</strong> Portolea ne les reçoit jamais : ce que vous saisissez ici est gardé '
          'dans ce navigateur, sur ce téléphone ou cet ordinateur, et n’est envoyé nulle part, pas même à votre compte.</p>'
          '<p>Pour les retrouver sur un autre appareil, enregistrez une copie et ouvrez-la là-bas. Sur un appareil partagé, effacez-les après usage. '
          'Prévenez vos équipiers que vous gardez leurs papiers.</p></div></div>',
        '<p class="k-chapo">Saisis une fois, vos papiers servent à chaque clearance : fichier d’équipage à importer dans SailClear, '
        'liste d’équipage à imprimer pour les bureaux où tout se fait sur place.</p>',
        bateau(),
        '<h2 class="t-h2">Équipage</h2>',
        '<ul class="k-equipage" data-equipage role="list"></ul>',
        '<p class="t-petit k-legal" data-equipage-vide>Personne pour l’instant. Ajoutez le capitaine, puis chaque équipier et passager.</p>',
        '<div class="k-actions"><button class="n-btn n-btn--secondaire" type="button" data-ajouter-personne>' + icones.svg("user-plus") + "Ajouter une personne</button></div>",
        personne(),
        '<h2 class="t-h2">Pour les formulaires</h2>',
        '<div class="k-actions">',
        '<button class="n-btn n-btn--primaire" type="button" data-sailclear>' + icones.svg("download") + "Fichier d’équipage pour SailClear</button>",
        '<button class="n-btn n-btn--secondaire" type="button" data-imprimer-liste>' + icones.svg("list-checks") + "Liste d’équipage à imprimer</button>",
        "</div>",
        '<p class="t-petit k-legal">' + icones.svg("info") + 'Dans SailClear, ouvrez « Individuals » puis « Upload From Excel » et choisissez ce fichier : '
        'tout l’équipage est ajouté d’un coup. La liste imprimée remplace les « crew lists » à recopier au bureau (comptez trois exemplaires).</p>',
        '<h2 class="t-h3">Copie et effacement</h2>',
        '<div class="k-actions">',
        '<button class="n-btn n-btn--secondaire" type="button" data-copie-enregistrer>' + icones.svg("download") + "Enregistrer une copie</button>",
        '<label class="n-btn n-btn--secondaire k-fichier">' + icones.svg("upload") + 'Ouvrir une copie<input type="file" accept="application/json,.json" data-copie-ouvrir hidden></label>',
        '<button class="n-btn n-btn--discret" type="button" data-papiers-effacer>' + icones.svg("trash-2") + "Effacer de cet appareil</button>",
        "</div>"])
