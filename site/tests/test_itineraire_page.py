"""python3 -m unittest discover -s site/tests

Page « Préparer un itinéraire » (D040) : photo de une et idées de croisière, formulaire ouvert à tous, accès membre, crochets
que lit itineraire-page.js, icônes disponibles, règles du système de design, avertissement de navigation, branchement dans le site.
"""
import json
import math
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import build  # noqa: E402
import page_itineraire  # noqa: E402

PAGE = page_itineraire.construire()[0]
HTML = PAGE["contenu"]
SCRIPT = (ICI.parent / "assets/itineraire-page.js").read_text(encoding="utf-8")
STYLES = (ICI.parent / "assets/itineraire.css").read_text(encoding="utf-8")


class Page(unittest.TestCase):
    def test_adresse_et_scripts(self):
        self.assertEqual(PAGE["chemin"], "fr/itineraires/nouveau/index.html")  # la cible du bouton de l'accueil et de l'en-tête (D020, D039)
        self.assertEqual(PAGE["scripts"][:5], ["site.js", "carte.js", "maree.js", "itineraire.js", "itineraire-page.js"])  # marées (D118) et moteur avant sa page ; l'envoi (D048) suit
        self.assertTrue(set(PAGE["scripts"]) <= set(build.SCRIPTS))
        self.assertIn("<h1", HTML)
        self.assertLess(len(PAGE["description"]), 200)

    def test_formulaire_rapide_et_expert(self):
        for champ in ("depart", "retour", "debut", "fin", "nuits", "mois", "type", "coque", "allure", "taille", "tirant", "barre", "style",
                      "exclureDifficiles", "echouage", "heureDepart", "heureRetour", "quand"):
            self.assertRegex(HTML, f'name="{champ}"', champ)
        # Fondateur, 29/12/2026 (D147) : six étapes courtes, une seule ouverte, dans l'ordre départ, dates, destination, bateau,
        # skipper, style. Plus de « loué » ni de cadre location / mien, de niveau, d'équipage, de rythme, de case « navigation de nuit ».
        for champ in ("loue", "cadre", "longueur", "skipper", "derogation", "niveau", "equipage", "rythme", "nuit"):
            self.assertNotRegex(HTML, f'name="{champ}"', champ)
        self.assertEqual(re.findall(r'data-etape="([a-z]+)"', HTML), ["depart", "quand", "ou", "bateau", "barre", "style"])
        self.assertEqual(HTML.count("data-etape-corps hidden"), 5)  # sans script, la première seule est ouverte
        for style in ("farniente", "terroir", "cap"):
            self.assertIn(f'<input type="radio" name="style" value="{style}">', HTML)
        self.assertIn('<input type="radio" name="style" value="equilibre" checked>', HTML)
        self.assertIn('<input type="radio" name="coque" value="cata" checked>', HTML)
        self.assertIn('<input type="hidden" name="type" value="cata">', HTML)  # ce que lit le moteur : cata, mono, moteur_lent…
        self.assertEqual(re.findall(r'name="barre" value="([a-z]+)"', HTML), ["pro", "cotier"])  # deux réponses, pas quatre
        self.assertIn('<input type="radio" name="barre" value="cotier" checked>', HTML)  # sans skipper pro, prudent par défaut
        # Un picto par choix : trois coques, deux skippers, quatre styles.
        self.assertEqual(len(re.findall(r'<label class="i-choix__carte"><input type="radio" name="\w+" value="\w+"(?: checked)?><svg ', HTML)), 9)
        self.assertIn('<input type="checkbox" name="exclureDifficiles">', HTML)
        self.assertIn('<input type="radio" name="quand" value="dates" checked>', HTML)  # « J'ai mes dates » par défaut
        self.assertIn("if (!form.debut.value && !form.fin.value) datesParDefaut();", SCRIPT)  # prochain samedi, sept nuits
        self.assertIn("Port de retour", HTML)

        def etape(nom):
            debut = HTML.index(f'data-etape="{nom}"')
            suivante = HTML.find('data-etape="', debut + 1)
            return HTML[debut:suivante if suivante > 0 else HTML.index("</form>", debut)]
        for nom, champs in (("depart", ("depart", "retour")), ("quand", ("quand", "debut", "fin", "nuits", "mois", "heureDepart", "heureRetour")),
                            ("bateau", ("type", "coque", "allure", "taille", "tirant", "echouage")), ("barre", ("barre",)),
                            ("style", ("style", "exclureDifficiles"))):
            for champ in champs:
                self.assertIn(f'name="{champ}"', etape(nom), (nom, champ))  # chaque question dans son étape
        self.assertIn('id="i-visiter"', etape("ou"))  # ce que l'on souhaite visiter, avec les îles à portée
        self.assertIn("data-portee", etape("ou"))
        # Un seul « Continuer » et un seul « Créer mon itinéraire » : le script les déplace dans l'étape ouverte, avec le message d'erreur.
        self.assertEqual(HTML.count("data-etape-suite"), 1)
        self.assertEqual(HTML.count('type="submit" data-creer'), 1)
        self.assertIn("data-erreur", HTML[HTML.index("data-pied"):HTML.index("data-etape-suite")])
        self.assertNotIn("C’est noté", HTML)
        # Les tailles du formulaire sont celles du script ; les allures, les vitesses du moteur de calcul.
        tailles = re.findall(r'<option value="(\d+)"', HTML[HTML.index('id="i-taille"'):HTML.index('id="i-tirant"')])
        self.assertEqual(tailles, re.findall(r"(\d+): [\d.]+", re.search(r"var PIEDS = \{([^}]+)\}", SCRIPT).group(1)))
        moteur = (ICI.parent / "assets/itineraire.js").read_text(encoding="utf-8")
        vitesses = dict(re.findall(r"moteur_(lent|semi|rapide): (\d+)", re.search(r"moteur: \{([^}]+)\}", moteur).group(1)))
        for allure, noeuds in vitesses.items():
            self.assertRegex(HTML, rf'name="allure" value="{allure}"[^>]*><span>[^<]*, {noeuds} nœuds</span>')
        # Le script : profil gardé sur l'appareil, bateau jamais « à moi ou loué », skipper à deux réponses, tirant d'eau estimé, étapes comptées.
        for morceau in ("localStorage.setItem(CLE_PROFIL", "d.loue = true;", "d.barre = form.barre.value === 'pro' ? 'pro' : nuitEnMer ? 'large' : 'cotier';",
                        "form.tirant.value = tirantEstime();", "window.portolea.suivre('itineraire_etape', { etape: nom });",
                        "ouvrirEtape(prochaine());", "else if (c('[data-etape-suite]')) demarrer().then(continuer, horsLigne);"):
            self.assertIn(morceau, SCRIPT, morceau)
        self.assertNotIn("form.nuit.", SCRIPT)   # la case « navigation de nuit » a disparu (form.nuits reste)
        champs = set(re.findall(r'<(?:input|select) class="n-champ__saisie" id="([^"]+)"', HTML))
        self.assertEqual(champs - set(re.findall(r'<label class="n-champ__label" for="([^"]+)"', HTML)), set())  # un libellé par champ
        self.assertGreater(len(champs), 9)

    def test_acces_membre_et_avertissement(self):
        self.assertIn('data-etat="connexion" hidden', HTML)  # la connexion s'ouvre à la demande
        self.assertIn("data-fournisseurs-liste", HTML)  # boutons posés par le script : la page ne nomme aucun tiers (D036)
        self.assertNotRegex(HTML, r"(?i)google|facebook|linkedin|microsoft")
        self.assertIn("data-supabase-url=", HTML)
        self.assertIn("pas une route de navigation", HTML)  # CLAUDE.md §8
        self.assertIn("cartes et les bulletins officiels", HTML.replace(" ", " "))
        self.assertNotRegex(HTML, r"Nootic|noonsite|Navily")

    def test_retours_du_fondateur_27_11(self):
        # Vidéo d'une étape : en fenêtre, comme sur les fiches, sans la phrase sur le lecteur de YouTube.
        self.assertIn("fenetre.showModal()", SCRIPT)
        self.assertIn("'l-lecteur'", SCRIPT)
        self.assertNotIn("lecteur de YouTube", SCRIPT)
        # « Avant de partir » vit dans la feuille du premier jour, plus dans une rubrique qu'on saute en ouvrant ce jour.
        self.assertIn("if (x === 0) h += preparer(programme)", SCRIPT)
        self.assertNotIn('i-rubrique">Avant de partir', SCRIPT)
        # Une croix efface le port de départ ou de retour ; cachée quand le champ est vide.
        self.assertIn("Effacer le port de départ", SCRIPT)
        self.assertIn("Effacer le port de retour", SCRIPT)
        self.assertIn(":placeholder-shown + .i-effacer { display: none; }", STYLES)
        self.assertRegex(HTML, r'name="depart"[^>]*placeholder=')  # sans texte d'exemple, la croix resterait visible
        self.assertRegex(HTML, r'name="retour"[^>]*placeholder=')

    def test_crochets_du_script(self):
        # Tout attribut data-… que le script cherche dans la page au chargement existe dans le HTML servi.
        for crochet in ("data-form", "data-resultat", "data-visites", "data-ajouter-visite", "data-demo", "data-erreur", "data-portee",
                        'data-etat="attente"', "data-donnees=", "data-fiches=", "data-cotes=", "data-fond=", "data-polices="):
            self.assertIn(crochet, HTML, crochet)
        for ident in re.findall(r"querySelector\('#(i-[a-z-]+)'\)", SCRIPT):
            self.assertIn(f'id="{ident}"', HTML, ident)
        for champ in re.search(r"var CHAMPS = \[([^\]]+)\]", SCRIPT).group(1).replace("'", "").split(", "):
            self.assertIn(f'name="{champ}"', HTML, champ)

    def test_saisie_et_lecture_du_programme(self):
        self.assertIn("I.libelles(D)", SCRIPT)  # libellés et recherche des destinations : dans le moteur, testés avec lui
        self.assertIn("I.trouver(saisie, table, poids, strict)", SCRIPT)
        # Port de départ et de retour : un seul candidat, sinon on demande de choisir dans la liste (« Marin » : trente escales).
        self.assertIn("trouver(form.depart.value, escales, true)", SCRIPT)
        self.assertIn("trouver(form.retour.value, escales, true)", SCRIPT)
        # Listes de suggestions du script (picto, nom, île, classées) sous les trois champs : plus de datalist, un cadre pour la liste.
        self.assertNotIn("datalist", HTML)
        for ident in ("i-depart", "i-retour", "i-visiter"):
            self.assertRegex(HTML, f'<div class="h-combo"><input class="n-champ__saisie" id="{ident}"[^>]*>', ident)
        self.assertIn("suggestions(form.depart, listeEscales, true, portChoisi)", SCRIPT)
        self.assertIn("suggestions(racine.querySelector('#i-visiter'), function () { return candidats.destinations; }, false, ajouterVisite)", SCRIPT)
        self.assertIn("Indiquez un nombre de nuits entier, de 1 à 30.", SCRIPT)
        self.assertIn('role="status" data-annonce', HTML)  # un programme calculé s'annonce en une phrase, pas en entier
        self.assertNotIn("aria-live", HTML[HTML.index("data-resultat") - 60:HTML.index("data-resultat") + 40])
        self.assertNotRegex(SCRIPT, r"\n  charger\(\)\.then")  # les données attendent le premier geste (demarrer)
        self.assertIn('target="_blank" rel="noopener"', SCRIPT)  # une fiche ouverte ne ferme pas le programme

    def test_robustesse_du_calcul(self):
        # Une exception du moteur ne laisse pas « Calcul du programme… » à l'écran ; un recalcul qui échoue garde le programme affiché.
        self.assertRegex(SCRIPT, r"try \{ p = moteur\.programme\(demande\); \} catch \(e\) \{ p = \{ erreur: T\('Calcul impossible pour cette demande\.'\) \}; \}")
        self.assertIn("if (avant && programme && !resultat.hidden) { revenir(avant);", SCRIPT)
        self.assertIn("'Revenir aux vitesses de Portolea'", SCRIPT)  # des vitesses réglées qui font échouer la demande : un bouton les remet
        for appel in ("calculer(avant)", "membre().then(function () { calculer(); }"):  # le profil n'est pas une « demande d'avant »
            self.assertIn(appel, SCRIPT)
        # sessionStorage refusé par le navigateur : aucun accès nu, tout passe par memo() ou un try.
        hors_memo = re.sub(r"function memo\(cle, valeur\) \{.*?\n  \}\n", "", SCRIPT, flags=re.S)
        self.assertEqual([l for l in hors_memo.splitlines() if "sessionStorage." in l and "try" not in l], [])
        # Le formulaire repris tout de suite, « Pas encore de dates » au mois en cours, avant les données.
        demarrage = SCRIPT[SCRIPT.index("if (!cfg.url) racine.querySelector('[data-demo]')"):]
        self.assertIn("form.mois.value = new Date().getMonth() + 1;", demarrage)
        self.assertLess(demarrage.index("form.mois.value"), demarrage.index("var repris = restaurer();"))
        self.assertNotIn("restaurer()", SCRIPT[SCRIPT.index("function demarrer()"):SCRIPT.index("if (!cfg.url) racine.querySelector('[data-demo]')")])
        self.assertIn("window.addEventListener('beforeprint'", SCRIPT)  # impression par le menu du navigateur aussi
        self.assertIn("if (carte.getSource('trace')) poser();", SCRIPT)  # carte gardée : le tracé suit même pendant un mouvement

    def test_cibles_impression_et_credit(self):
        # Système de design, règle 3 : ce qui se touche mesure au moins cible-tactile (48 px).
        for selecteur in (".i-portee__ile", ".i-allonger", ".i-adapter", ".i-pastille-reglage", ".i-rythmes .n-btn", ".i-pas__jour", ".i-plus > summary", ".i-frise__jour",
                          ".i-table__jour"):
            regle = re.search(re.escape(selecteur) + r" \{([^}]*)\}", STYLES)
            self.assertTrue(regle, selecteur)
            hauteur = re.search(r"min-height:\s*([^;]+);", regle.group(1))
            self.assertTrue(hauteur and (hauteur.group(1).strip() == "var(--cible-tactile)" or int(re.match(r"\d+", hauteur.group(1)).group()) >= 44), selecteur)
        for petit in (".i-visite__retirer::after", ".i-repere::after"):  # dessin de 28 px, zone de toucher agrandie
            self.assertRegex(STYLES, re.escape(petit) + r" \{[^}]*inset: -10px")
        impression = STYLES[STYLES.index("@media print"):]
        for masque in (".i-bloc--videos", ".i-rythmes", ".l-galerie__nav", ".s-entete", ".s-pied", ".i-manque__pistes", ".i-actions"):
            self.assertIn(masque, impression)
        # Le papier est un livret : des blocs qui se suivent (une journée tenue d'un seul tenant laissait des demi-pages vides),
        # la carte du voyage en planche, les commerces d'un port dits une fois, le calcul des étapes replié.
        blocs = re.search(r"\.i-page, \.i-resultat,[^{]*\{ display: block; \}", impression).group(0)
        for conteneur in (".i-jours", ".i-jour", ".i-jour__corps", ".i-carton", ".i-bloc", ".i-table", ".i-fil", ".i-services", ".i-feuille"):
            self.assertRegex(blocs, re.escape(conteneur) + r"[,\s]", conteneur)
        self.assertIn(".i-jour__vue .l-photo:not(:first-child) { display: none; }", impression)  # sinon Chrome rétrécit le livret aux deux tiers
        self.assertNotRegex(impression, r"\.i-jour(, [^{]*)? \{ break-inside: avoid")
        self.assertIn(".i-plus:not([open]) { display: none; }", impression)
        self.assertRegex(STYLES, r"\.i-papier \{ display: none; \}")
        self.assertIn('data-planche="papier"', SCRIPT)
        self.assertEqual(SCRIPT.count('data-services="'), 2)
        self.assertIn("!d.classList.contains('i-calcul')", SCRIPT)
        self.assertNotIn("montrerPhotos(resultat)", SCRIPT)  # ni photos cachées des galeries ni vignettes de vidéo chargées pour imprimer
        self.assertIn(".i-une__vue .l-photo__credit { top: 8px; bottom: auto; }", STYLES)  # le crédit de une hors de la feuille

    def test_une_et_idees_de_croisiere(self):
        self.assertIn('class="i-feuille"', HTML)  # le titre et le formulaire sur une feuille qui mord sur la photo
        self.assertLess(HTML.index('class="i-feuille"'), HTML.index("<h1"))
        idees = re.findall(r'data-idee data-depart="([^"]+)" data-visiter="([^"]+)" data-nuits="(\d+)"', HTML)
        self.assertEqual(len(idees), len(page_itineraire.toutes_idees()))
        # Fondateur, 29/12/2026 : à l'ordinateur, les idées à côté du formulaire (sous la page, personne ne les voyait) et la
        # présentation dessous ; la photo de une n'y est ni montrée ni téléchargée.
        self.assertLess(HTML.index('class="i-une__idees"'), HTML.index('class="i-presentation"'))
        ordinateur = STYLES[STYLES.index("@media (min-width: 1000px)"):]
        self.assertIn('.i-une { grid-template: "feuille idees" auto "points points" auto /', ordinateur)
        self.assertIn(".i-une__vue { display: none; }", ordinateur)
        if 'class="i-une__vue"' in HTML:
            self.assertIn(f'<picture><source media="(min-width: 1000px)" srcset="{page_itineraire.VIDE}"><img ', HTML)
        # Fondateur, 29/12/2026 : « les suggestions n'affichent que des itinéraires aux Antilles ». Six idées en vue, une par
        # bassin au moins, chacune avec sa photo ; les autres dans le volet replié de leur bassin, sans redite.
        bassin_de = {i[0]: b for b, liste in page_itineraire.IDEES.items() for i in liste}
        self.assertEqual({bassin_de[t] for t in page_itineraire.EN_VUE}, set(page_itineraire.IDEES))
        en_vue = HTML[HTML.index('class="i-une__idees"'):HTML.index('<details class="i-bassin"')]
        self.assertEqual(re.findall(r"<strong>([^<]+)</strong>", en_vue), list(page_itineraire.EN_VUE))
        self.assertEqual(en_vue.count('class="i-idee__credit"'), len(page_itineraire.EN_VUE))
        self.assertNotIn('name="idees" open', HTML)
        # D116 : le moteur reçoit les escales de tous les bassins, pas la vue du bassin courant (dev du 16/12 : aucune idée hors Antilles ne partait)
        self.assertIn("page_itineraire.donnees_page(d, a_construire, rangs)", (ICI.parent / "build.py").read_text(encoding="utf-8"))

    def test_textes_antillais_aux_antilles_seulement(self):
        # B2 du 16/12 (Bonifacio) : les canaux et la mangrove sont antillais ; hors des Antilles, une tournure neutre
        for antillais in ("souvent plus dans les canaux entre les îles", "6,5 dans les canaux", "esc(c === 'observation' && lieu(cle).bs"):
            debut = SCRIPT.index(antillais)
            self.assertIn(".bs ?", SCRIPT[debut - 200:debut + 60], antillais)
        self.assertIn("var noel = !depart.bs &&", (ICI.parent / "assets/itineraire.js").read_text(encoding="utf-8"))
        self.assertEqual(HTML.count('class="i-idee__credit"'), len(re.findall(r'-(?:480|960)\.webp" width=', HTML)))  # une photo, son crédit dessous
        if 'class="i-une__vue"' in HTML:  # la photo de une, seule image prioritaire, créditée
            une = HTML[HTML.index('class="i-une__vue"'):HTML.index("</figure>")]
            self.assertIn('fetchpriority="high"', une)
            self.assertIn("l-photo__credit", une)

    def test_reperes_de_carte(self):
        # MapLibre place chaque repère en position absolue : une position relative les fait dériver au zoom (vu le 25/11/2026).
        regle = re.search(r"\.i-repere \{([^}]*)\}", STYLES).group(1)
        self.assertNotRegex(regle, r"(?<![-\w])position\s*:")

    def test_reperes_d112_des_etapes(self):
        # D112 : les étapes portent les repères des cartes de zone (reperes.py), chargés depuis D.reperes à pixelRatio 2 ; le numéro du
        # jour reste en pastille à leur coin ; la légende des sept, traduite avec la page, est copiée sous la carte.
        import reperes
        legende = re.search(r'<div class="i-legende" data-legende hidden>(.*?)</div>', HTML).group(1)
        self.assertEqual(legende, reperes.legende(reperes.CLES))
        for cle in reperes.CLES:
            self.assertIn(f'href="{reperes.SPRITE}#{cle}-s"', legende)
        self.assertEqual(HTML.index("data-legende"), HTML.rindex("data-legende"))  # un seul gabarit
        poser = fonction(SCRIPT, "poserReperes")
        for morceau in ("carte.addImage(cle, image, { pixelRatio: 2 })", "encodeURIComponent(D.reperes[cle])",
                        "'icon-image': ['step', ['zoom'], ['concat', ['get', 't'], '-s'], 9.5, ['get', 't']]",  # comme zone.js
                        "'icon-size': ['interpolate', ['linear'], ['zoom'], 7, 0.7, 12, 1, 15, 1.2]",
                        "carte.on('click', 'etapes'", "gabarit.cloneNode(true)", "cote.insertBefore(legende"):
            self.assertIn(morceau, poser)
        self.assertIn("properties: { t: l.r || (l.t === 'm' ? 'ancre' : 'port'), j: x }", fonction(SCRIPT, "poser"))
        self.assertIn("new maplibregl.Marker({ element: el, offset: [13, -13] })", fonction(SCRIPT, "poser"))  # la pastille au coin du repère
        self.assertIn(".i-cote--cinema .i-legende { display: none; }", STYLES)
        # Plus d'ancre ni de voilier pour dire le genre d'une escale : suggestions, autres escales et étiquette du cinéma montrent son repère
        for nom in ("suggestions", "montrerAutres", "allumer"):
            self.assertNotIn("'anchor'", fonction(SCRIPT, nom), nom)
        self.assertNotIn("n-marqueur", SCRIPT)
        self.assertIn("reperes.svg#' + (l.r || (l.t === 'm' ? 'ancre' : 'port'))", fonction(SCRIPT, "repereDe"))
        for appel in ("repereDe(lieu(c.k), 22)", "repereDe(l, 32)", "pictos = [repereDe(l, 18)]"):
            self.assertIn(appel, SCRIPT)
        # Côté données : chaque escale porte son repère ; un port de plaisance sans fiche garde le phare, une marina OSM sa barre à roue
        import itineraire_donnees
        lieu = {"ext_key": "osm/x", "nom": "X", "type": "port_marina", "sous_type": "leisure=marina", "zone_key": "MQ/ile:Martinique", "lat": 14.5, "lon": -61}
        self.assertEqual(itineraire_donnees.escale(lieu, (0, 0), "", None)["r"], "marina")
        lieu.update(sous_type="", type="mouillage")
        self.assertEqual(itineraire_donnees.escale(lieu, (0, 0), "", None)["r"], "ancre")

    def test_regles_du_systeme_de_design(self):
        self.assertNotRegex(STYLES, r"gradient\(")  # pas de dégradé
        self.assertNotRegex(STYLES, r"color:\s*#fff|color:\s*white")  # pas de blanc en dur : le thème Nuit inverse les couleurs
        # site.css prend déjà ces classes pour les pages d'information : ne pas les redéfinir ici
        prises = r"i-(?:form|texte|photos|videos|retour|facultatif|piege|chiffres)\b(?![_-])"
        self.assertEqual(re.findall(r"\." + prises, STYLES) + re.findall(r'class="[^"]*\b' + prises, HTML + SCRIPT), [])
        self.assertIn("prefers-reduced-motion", STYLES)
        self.assertIn("@media print", STYLES)

    def test_icones_dessinees_par_le_script(self):
        symboles = set(re.findall(r'<symbol id="i-([a-z0-9-]+)"', HTML))
        self.assertEqual(set(re.findall(r"ico\('([a-z0-9-]+)'\)", SCRIPT)) - symboles, set())
        for table, motif in (("ICONES", r": '([a-z0-9-]+)'"), ("SERVICES", r", '([a-z0-9-]+)'\]")):  # icônes prises dans une table
            self.assertEqual(set(re.findall(motif, re.search(r"var " + table + r" = \{(.*?)\};", SCRIPT, re.S).group(1))) - symboles, set(), table)

    def test_hors_de_portee_clearance_et_traversees(self):
        # Une destination manquée se dit en tête, avec ce qui permet d'y aller d'un geste ; la zone déconseillée et les nuits en mer aussi.
        self.assertIn("resultat.innerHTML = manques(p) + reserves(p) + couverture(p)", SCRIPT)
        self.assertIn("adapter(JSON.parse(b.getAttribute('data-adapter')))", SCRIPT)
        self.assertIn("D.formalites[c].sec", SCRIPT)
        self.assertIn("d.style = form.style.value; d.exclureDifficiles = form.exclureDifficiles.checked", SCRIPT)
        # La clearance du jour a son bloc (où, quand), avant le fil de la journée ; en traversée, l'entrée se dit à l'atterrissage.
        self.assertIn("blocClearance(x) + fil(f, x)", SCRIPT)
        self.assertIn("if (f.apresNuitEnMer && passage(x) >= 0) f = programme.jours[passage(x)];", SCRIPT)
        for table in ("TYPES", "ICONES"):  # une journée de départ en traversée, puis des journées au large
            self.assertRegex(SCRIPT, r"var " + table + r" = \{[^}]*\bnuit_en_mer: [^}]*\ben_mer: ")
        for classe in (".i-manque", ".i-reserve--danger", ".i-bloc--clearance", ".i-frise__jour--en_mer", ".i-planche__bateau"):
            self.assertIn(classe + " ", STYLES.replace(",", " ,"), classe)
        # Revue du 26/11 : la clearance se lit le jour où l'on va au bureau (une sortie faite la veille aussi), un bureau aux heures
        # inconnues n'est pas dit fermé, la journée d'atterrissage n'est pas un « jour au mouillage », les réserves vont aussi au
        # client du loueur (page de partage), une destination manquée reçoit le focus.
        for morceau in ("function sortieLaVeille(fo, x)", "desLArrivee(fo)", "f.apresNuitEnMer ? 'atterrissage'", "reserves: reservesDe(programme)",
                        "resultat.querySelector('.i-manque__titre') || resultat.querySelector('.i-couv__titre')", "STYLES[p.rythme]", "p.longes"):
            self.assertIn(morceau, SCRIPT, morceau)
        self.assertNotIn("Aucune route du guide", SCRIPT)  # une escale « de jour » ou un pays sans port d'entrée n'est pas « trop loin »
        self.assertIn("Voir le site", SCRIPT)  # le lien d'un service mène à son site ; tous ne se commandent pas en ligne
        # Envoyer et imprimer dès la couverture, pas seulement en bas de page.
        self.assertIn("i-actions--tete\">' + actions()", SCRIPT)
        # Courses livrées et drives : l'adresse du service, sans affiliation (D041).
        self.assertIn('rel="noopener nofollow"', SCRIPT)

    def test_bateau_sur_la_carte(self):
        # Le bateau de la demande (catamaran, monocoque, moteur) suit la route ; MapLibre le place : aucune position propre.
        self.assertRegex(SCRIPT, r"var COQUES = \{\s*cata: .*\n\s*mono: .*\n\s*moteur: ")
        self.assertIn("rotationAlignment: 'map'", SCRIPT)
        regle = re.search(r"\.i-bateau \{([^}]*)\}", STYLES).group(1)
        self.assertNotRegex(regle, r"(?<![-\w])position\s*:")
        self.assertIn("pointer-events: none", regle)
        self.assertIn("cine.ms = calme() || !s.nm ? 0", SCRIPT)  # sans animation : un jour toutes les deux secondes (mode cinéma)

    def test_styles_de_la_page(self):
        classes = set(re.findall(r"\.(i-[a-z_-]+)", STYLES))
        utilisees = set(re.findall(r'class="[^"]*?\b(i-[a-z_]+(?:-[a-z_]+)*)', HTML + SCRIPT))
        self.assertGreater(len(utilisees & classes), 25)
        self.assertIn('href="/assets/itineraire.css', HTML)

    def test_avis_sur_le_programme(self):
        # D065 : à la fin du programme, une note, des raisons à choix fixes, des jours ; envoi par l'API REST, membres seulement.
        self.assertIn("data-modifier>' + T('Modifier ma demande') + '</button></div>' + blocAvis() + '</div>'", SCRIPT)
        self.assertIn("api('/rest/v1/itineraire_retours', { method: 'POST', corps: corps })", SCRIPT)
        for champ in ("note:", "raisons:", "jours:", "commentaire:", "parametres: demande", "programme: resumeAvis(note)", "signaux: gestesAvis()"):
            self.assertIn(champ, SCRIPT[SCRIPT.index("function envoyerAvis"):SCRIPT.index("function connexionAvis")], champ)
        self.assertIn("data-avis-connexion", SCRIPT)  # un visiteur est invité à se connecter
        self.assertIn('maxlength="500"', SCRIPT)
        self.assertIn("signaux.changees.push(", SCRIPT[SCRIPT.index("function choisir"):])
        envoi = (ICI.parent / "assets/itineraire-envoi.js").read_text(encoding="utf-8")
        self.assertIn("portolea:itineraire-enregistre", envoi)
        self.assertIn("portolea:itineraire-enregistre", SCRIPT)
        for selecteur in (".i-avis .v-note label", ".i-avis .v-pastille", ".i-avis__jours summary"):
            self.assertRegex(STYLES, re.escape(selecteur) + r" \{[^}]*var\(--cible-tactile\)", selecteur)
        self.assertRegex(STYLES[STYLES.index("@media print"):], r"\.i-avis,")
        sql = (ICI.parent.parent / "db/migrations/012_retours_itineraires.sql").read_text(encoding="utf-8")
        self.assertIn("REFERENCES profils(id) ON DELETE CASCADE", sql)
        self.assertIn("ENABLE ROW LEVEL SECURITY", sql)
        self.assertNotRegex(sql, r"TO anon|FOR UPDATE")
        self.assertIn("'retours_itineraires'", sql)  # export RGPD

    def test_avis_demande_au_bon_moment(self):
        # Fondateur, 27/11/2026 : la question se pose après Enregistrer, PDF ou GPX, ou quand le programme est défait ; une fois par session.
        demander = SCRIPT[SCRIPT.index("function demanderAvis"):SCRIPT.index("function fermerQuestion")]
        self.assertIn("memo(CLE_QUESTION)", demander)
        self.assertIn("noteDonnee === programme", demander)
        self.assertIn("questionPour = programme", demander)
        self.assertIn("demanderAvis('enregistre', document.querySelector('[data-envoi-fait]'))", SCRIPT)
        self.assertIn("demanderAvis('gpx')", SCRIPT[SCRIPT.index("function gpx"):])
        self.assertIn("demanderAvis('imprime')", SCRIPT[SCRIPT.index("window.addEventListener('afterprint'"):])
        self.assertIn("demanderAvis('modifie')", SCRIPT[SCRIPT.index("function modifier"):SCRIPT.index("function modifier") + 400])
        self.assertIn("if (signaux.changees.length === 2) demanderAvis('change')", SCRIPT[SCRIPT.index("function choisir"):])
        self.assertIn('data-envoi-fait', (ICI.parent / "assets/itineraire-envoi.js").read_text(encoding="utf-8"))
        for selecteur in (".i-question .v-note label", ".i-question .v-pastille"):
            self.assertRegex(STYLES, re.escape(selecteur) + r" \{[^}]*var\(--cible-tactile\)", selecteur)
        self.assertRegex(STYLES[STYLES.index("@media print"):], r"\.i-question,")

    def test_reglages_en_haut(self):
        # Style et vitesse s'ouvrent d'en haut, plus en bas des journées ; d'un seul endroit, les pastilles de la couverture
        # (fondateur, 29/12/2026 : une barre au-dessus du programme, des badges et un bouton de la frise se répétaient).
        self.assertIn("boutonsReglages(p)", fonction(SCRIPT, "demandeDite"))
        self.assertEqual(SCRIPT.count("boutonsReglages("), 2)  # sa définition, et la demande de la couverture
        self.assertEqual(SCRIPT.count("data-reglages-ouvrir="), 2)  # les deux pastilles
        self.assertEqual(fonction(SCRIPT, "boutonsReglages").count("data-reglages-ouvrir="), 2)
        debut = SCRIPT.index("function afficher() {\n    if (carte && carte.portoleaFond")  # D116 : la carte d'un autre bassin part d'abord
        affichage = SCRIPT[debut:SCRIPT.index("resultat.hidden = false;", debut)]
        self.assertNotIn("reglagesVitesse(", affichage)
        self.assertIn("racine.querySelectorAll('[data-reglage]')", SCRIPT[SCRIPT.index("function recalculer"):])
        self.assertRegex(STYLES, r"\.i-pastille-reglage \{[^}]*min-height: var\(--cible-tactile\)")

    def test_page_du_resultat_allegee(self):
        """Fondateur, 29/12/2026 : six blocs se répétaient au-dessus des journées. La couverture porte seule la demande et ses
        réglages (la barre qui la redisait au-dessus du programme est fondue dedans) et met « Enregistrer / Envoyer » en vue ;
        les variantes sont des onglets du coup d'œil ; la frise ne se montre que pendant la lecture des journées ; le bloc
        « croisières de référence » ne s'affiche plus (le moteur les suit toujours : tests/test_croisieres_reference.py)."""
        couverture = fonction(SCRIPT, "couverture")
        for redite in ("T('Catamaran')", "T('Skipper professionnel')", "STYLES[p.rythme]", "vitesseDe(p)"):
            self.assertNotIn(redite, couverture, redite)
        self.assertEqual(SCRIPT.count("demandeDite("), 2)   # sa définition, et la couverture : la demande dite une fois
        self.assertLess(couverture.index("i-couv__resume"), couverture.index("demandeDite(p)"))   # le titre, les dates, puis la demande
        self.assertLess(couverture.index("demandeDite(p)"), couverture.index("i-totaux"))
        for retire in ("data-rappel", "i-rappel", "function rappel("):
            self.assertNotIn(retire, HTML + SCRIPT + STYLES, retire)
        self.assertIn("racine.classList.add('i-page--programme')", fonction(SCRIPT, "afficher"))
        self.assertRegex(STYLES[STYLES.index("@media print"):], r"\.i-couv__demande \[data-modifier\], \.i-couv__demande svg\.lucide \{ display: none !important; \}")
        self.assertLess(couverture.index("i-totaux"), couverture.index("i-actions--tete"))   # les chiffres, puis garder / envoyer / imprimer
        self.assertLess(couverture.index("i-actions--tete"), couverture.index("souhaits(p) + ruban(p)"))
        self.assertRegex(STYLES, r"\.i-couv__feuille > \.i-actions--tete \{ grid-column: 2; grid-row: 1 / span 2;")   # à côté du titre, à l'ordinateur
        for retire in ("function reference(", "ECARTS", "i-reserve--reference", "i-frise__reglages", "i-badge-reglage", "Trois façons de faire ce voyage"):
            self.assertNotIn(retire, SCRIPT + STYLES, retire)
        debut = SCRIPT.index("function afficher() {\n    if (carte && carte.portoleaFond")
        affichage = SCRIPT[debut:SCRIPT.index("resultat.hidden = false;", debut)]
        self.assertIn("T('Le voyage en un coup d’œil') + '</h3>' + variantes() + table(p)", affichage)
        self.assertIn("bande.classList.toggle('i-frise--vue'", fonction(SCRIPT, "suivre"))
        self.assertRegex(STYLES, r"\.i-frise \{[^}]*position: fixed[^}]*visibility: hidden")
        self.assertRegex(STYLES, r"\.i-frise--vue \{[^}]*visibility: visible")

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_demande_sur_la_couverture(self):
        # Fondateur, 29/12/2026 : la barre de la demande fondue dans la couverture, sans redire ce que le titre, les dates et le
        # surtitre disent déjà (départ, destination, nuits) : le bateau, qui le mène, style, vitesse, « Modifier ma demande ».
        code = ("function T(t, v) { return t.replace(/\\{(\\w+)\\}/g, function (_, k) { return v[k]; }); } function esc(t) { return t; } function ico(n) { return '<i ' + n + '>'; }\n"
                "function nombre(n) { return String(n).replace('.', ','); } function capitale(t) { return t.charAt(0).toUpperCase() + t.slice(1); }\n"
                "var STYLES = { equilibre: 'Équilibré' }, demande = { depart: 'm/Le Marin', visiter: ['Grenadines'], bateau: { type: 'cata', longueur: 16 }, barre: 'pro' };\n"
                + "\n".join(fonction(SCRIPT, nom) for nom in ("vitesseDe", "boutonsReglages", "bateauDit", "demandeDite"))
                + "\nvar p = { rythme: 'equilibre', vitesses: { voile: 6.5, moteur: 6 }, nuits: 14 }, r = [demandeDite(p)];\n"
                "demande.barre = 'cotier'; demande.bateau = { type: 'mono', longueur: 12 }; r.push(demandeDite(p)); console.log(JSON.stringify(r));")
        pro, seul = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertIn("<p>Catamaran 16 m, avec skipper professionnel</p>", pro)
        self.assertIn("<p>Monocoque 12 m</p>", seul)
        for redite in ("Le Marin", "Grenadines", "14", "nuit"):
            self.assertNotIn(redite, pro, redite)
        self.assertEqual(pro.count("data-reglages-ouvrir="), 2)
        self.assertIn("6,5 nœuds", pro)
        self.assertEqual(pro.count("data-modifier"), 1)
        self.assertLess(pro.index('data-reglages-ouvrir="vitesse"'), pro.index("data-modifier"))

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_variantes_en_onglets(self):
        # Le titre en annonçait trois quand il y en avait deux : plus de compte dans un titre, un onglet par façon de faire, et la
        # variante dite par les escales que le programme conseillé n'a pas.
        code = ("function T(t, v) { return t.replace(/\\{(\\w+)\\}/g, function (_, k) { return v[k]; }); } function esc(t) { return t; } function court(c) { return c.split('/')[1]; }\n"
                "function nombre(n) { return String(n); } function duree(h) { return h + ' h'; }\n"
                "var principal = { escales: ['m/Le Marin', 'b/Bequia', 't/Tobago Cays', 'b/Bequia'], total: { nm: 238, heures: 49 }, variantes: [] }, programme = principal;\n"
                + fonction(SCRIPT, "variantes")
                + "\nvar r = [variantes()];\n"
                "principal.variantes = [{ escales: ['m/Le Marin', 'b/Bequia', 'x/Mustique', 'y/Canouan', 'z/Mayreau', 'x/Mustique'], total: { nm: 240, heures: 50 } }];\n"
                "r.push(variantes()); programme = principal.variantes[0]; r.push(variantes());\n"
                "principal.variantes.push({ escales: ['m/Le Marin', 'b/Bequia'], total: { nm: 200, heures: 40 } }); r.push(variantes());\n"
                "console.log(JSON.stringify(r));")
        seul, deux, choisie, trois = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(seul, "")   # un seul programme : pas d'onglets
        self.assertEqual(deux.count('data-variante="'), 2)
        self.assertEqual(trois.count('data-variante="'), 3)
        self.assertIn('<span class="i-variante__etapes">par Mustique, Canouan…</span>', deux)   # deux noms, « … » pour la suite, sans redite
        self.assertEqual(trois.count("i-variante__etapes"), 1)   # une variante sans escale nouvelle ne dit que ses chiffres
        self.assertIn('data-variante="0" aria-pressed="true"', deux)
        self.assertIn('i-variante--choisie" data-variante="1" aria-pressed="true"', choisie)
        self.assertNotRegex(deux + trois, r"<h\d")

    def test_derouler_en_cinema(self):
        # Fondateur, 27/11/2026 : « Dérouler le voyage » plus ludique ; carte plein écran, sillage, bandeau, escales allumées, tampons.
        cinema = SCRIPT[SCRIPT.index("function ouvrirCinema"):SCRIPT.index("function toucheCinema")]
        for morceau in ("i-cote--cinema", "carte.addSource('sillage'", "troncon(s.c, 0, k)", "pitch: calme() ? 0 : cine.relief ? 60 : 45", "i-repere--vu",
                        "i-tampon--frappe", "data-cine=\"vite\"", "data-cine=\"suivant\"", "data-cine-jour", "demanderAvis('fin', fin)",
                        "s.inert = true", "voir(x, true)"):
            self.assertIn(morceau, cinema, morceau)
        self.assertIn("calme() || !s.nm ? 0", cinema)  # sans animation : pas de trajet animé, un jour toutes les deux secondes
        self.assertIn("!/^(SCRIPT|DIALOG)$/.test(s.tagName)", cinema)  # la fenêtre d'envoi reste utilisable depuis le bilan
        self.assertIn("if (apresCarte)", SCRIPT[SCRIPT.index("function poser"):SCRIPT.index("function tracer")])  # sous 1 100 px, la carte se charge au geste
        self.assertIn("if (cine) aller(", SCRIPT)  # un repère touché en cours de voyage y saute
        for selecteur in (".i-cine__btn", ".i-cine__frise button"):
            self.assertRegex(STYLES, re.escape(selecteur) + r" \{[^}]*var\(--cible-tactile\)", selecteur)
        self.assertRegex(STYLES, r"prefers-reduced-motion: reduce\)[^\n]*\.i-tampon--frappe")
        self.assertIn(".i-carte__mention", STYLES[STYLES.index(".i-cote--cinema"):])  # l'avertissement reste à l'écran
        self.assertNotRegex(STYLES, r"\.i-repere--vu \{[^}]*transform")  # MapLibre place les repères par transform
        # Relief de toute la zone (D086) : deux archives servies par « relief:// », la mer jusqu'au zoom 8, la terre au 10, une tuile
        # plate hors des escales, les adresses du TileJSON réécrites (sinon elles partent vers le fond et ne viennent jamais).
        relief = SCRIPT[SCRIPT.index("function relief()"):SCRIPT.index("function tracer()")]
        self.assertIn("racine.getAttribute('data-relief')", relief)
        self.assertIn("dem('mer', 8)", relief)
        self.assertIn("addSource('relief-terre', dem('terre', 11))", relief)
        self.assertIn("base + 'relief-zero.webp'", relief)
        self.assertIn(".replace('pmtiles://', 'relief://')", relief)
        self.assertIn("carte.setPaintProperty('landuse_park', 'fill-opacity', 0.2)", relief)   # réserves marines : la mer se voit dessous
        self.assertIn('data-relief="/assets/carte/"', HTML)
        self.assertRegex(HTML, r'data-cine3d="/assets/cine3d\.js\?v=\w*" data-large="/assets/itineraire-large\.json\?v=\w*"')
        self.assertIn("} catch (e) { cine.relief = false; }", cinema)
        # Le bateau à voiles : grand-voile et foc du côté sous le vent de l'étape, affalés au moteur et au port ; l'allure au bandeau.
        border = SCRIPT[SCRIPT.index("function border("):SCRIPT.index("function allureDe(")]
        self.assertIn("e.allure === 'moteur'", border)
        self.assertIn("rel > 0 ? -1 : 1", border)  # vent de tribord : voiles à bâbord
        self.assertIn("border(q[2], s.nm ? leg : null)", cinema)
        self.assertIn("setPitchAlignment('viewport')", cinema)
        self.assertNotIn("voiles(", SCRIPT[SCRIPT.index("moteur: '<path"):SCRIPT.index("moteur: '<path") + 300])  # un bateau à moteur n'a pas de voiles
        self.assertIn(".i-voiles--affalees { display: none; }", STYLES)

    def test_cinema_3d_v1(self):
        # D086 : les cinq modules en un fichier, dans l'ordre (la scène branche les autres) ; points au large liés au graphe.
        texte = build.cine3d()
        rangs = [texte.index("window.portolea.cine3d." + m + " =") for m in ("lumiere", "mer", "vent", "bateau", "scene")]
        self.assertEqual(rangs, sorted(rangs))
        large = json.loads((ICI.parent / "contenu/itineraire-large.json").read_text(encoding="utf-8"))
        self.assertEqual((large["v"], large["degagement"]), (1, 5.0))
        self.assertRegex(large["cle"], r"^[0-9a-f]{16}$")
        self.assertTrue((ICI.parent / "assets/carte/relief-zero.webp").exists())
        self.assertIn("charger3d().then(function (ok)", SCRIPT)   # la 2D tourne pendant le chargement, la 3D entre ensuite
        self.assertIn("if (navire && !cine.scene)", SCRIPT)   # le marqueur 2D s'efface quand le bateau 3D est là
        self.assertNotIn("__jury", SCRIPT)   # pas d'instrumentation du banc d'essai dans le site

    def test_cinema_3d_defauts_corriges(self):
        # V2, lot 1 (fondateur et jury du 28/11) : taille fixe, repères sans voile du relief, noms écartés du pion, voiles ferlées
        # un jour sans navigation, sortie sûre pendant une perte du contexte WebGL.
        self.assertIn("TAILLE3D = 92", SCRIPT)
        self.assertNotIn("e.taillePx = Math.max(", SCRIPT)
        self.assertIn("m.setOpacity('1', '1')", fonction(SCRIPT, "entrer3d"))
        self.assertIn("'icon-ignore-placement': false", fonction(SCRIPT, "temoin3d"))
        self.assertIn("x = b.moteur || b.auPort ? 1 : 0;", fonction(SCRIPT, "regler3d"))   # lot 2 : ferlées aussi la nuit à l'escale
        self.assertIn("carte.once('style.load', rendreCarte)", fonction(SCRIPT, "quitterCinema"))
        self.assertIn("carte.once('style.load', defaire)", (ICI.parent / "assets/cine3d/scene.js").read_text(encoding="utf-8"))

    def test_cinema_3d_heure_et_relief(self):
        # V2, lot 2 : la nuit se joue à l'escale (l'heure ne recule plus), horloge du bandeau, zoom 11 du relief en parties.
        regler = fonction(SCRIPT, "regler3d")
        self.assertIn("heureSuivie: true", fonction(SCRIPT, "entrer3d"))
        self.assertIn("!e.heureSuivie &&", (ICI.parent / "assets/cine3d/scene.js").read_text(encoding="utf-8"))
        self.assertIn("filer3d(n.h, b.lat)", regler)
        self.assertIn("T('Nuit au mouillage, {lieu}'", regler)
        self.assertIn("ico(x ? 'moon' : 'sun')", regler)
        self.assertIn("d.parties", fonction(SCRIPT, "relief"))
        import fiche_auto
        self.assertFalse([k for k in fiche_auto.archives()[1] if k.startswith("relief-")])   # les altitudes ne sont pas un fond

    def test_cinema_panneau_d_escale(self):
        # D144, fondateur, 29/12/2026 : à chaque escale du voyage déroulé, un panneau montre le lieu avec tout ce que la feuille du jour
        # en sait (photos créditées, Portolea score, agenda de la nuit, mouillage et infos clés, à faire, à terre, avitaillement,
        # vidéos), sans texte nouveau à traduire. Le lire retient le film ; « Jour suivant » le relance.
        escale = fonction(SCRIPT, "escale")
        for morceau in ("vue(f, x, cle)", "blocVideos(cle)", "agendaJours[x]", "blocMouillage(cle, f.rouleuse)", "blocFaire(cle, x)", "blocTerre(cle)",
                        "blocVivres(f, x)", "i-cine__escale-note", 'data-cine="replier"', 'data-cine="suivant"', "pauser(true)"):
            self.assertIn(morceau, escale, morceau)
        self.assertEqual(sorted(set(re.findall(r"T\('([^']+)'", escale))), ["Fermer", "Jour suivant"])
        self.assertIn("agendaJours[x] = '<ul class=\"i-agenda\">'", fonction(SCRIPT, "evenements"))
        self.assertIn("if (x < programme.jours.length - 1 || cle !== demande.depart) escale(x, cle);", fonction(SCRIPT, "allumer"))  # de retour à la base, le bilan suit
        self.assertIn("if (cine.carton) cine.attente = cine.duree;", fonction(SCRIPT, "arriver"))  # l'escale dure le temps de lire
        regler = fonction(SCRIPT, "regler3d")
        self.assertIn("n.k = Math.min(1, n.ms / (cine.duree - n.t))", regler)  # en 3D, la nuit s'étire d'autant, jamais ne s'accélère
        self.assertIn("n.k * filer3d(n.h, b.lat)", regler)
        for nom in ("debutJour", "finCinema"):
            self.assertIn("retirerEscale();", fonction(SCRIPT, nom), nom)
        clic = fonction(SCRIPT, "clicCinema")
        self.assertIn("else if (quoi === 'replier') retirerEscale(true);", clic)
        self.assertIn("if (cine.pause && b.closest('.i-cine__escale')) pauser(false);", clic)
        # Relecture avant la production : la feuille ne s'agrandit qu'une fois le geste fini (agrandie dès l'appui, elle glissait sous le
        # doigt et le clic touchait autre chose) ; une pause demandée au bouton reste une pause quand le panneau s'en va ; dans le
        # panneau, les touches servent ce qu'on y lit ; la 3D perdue en pleine escale laisse le temps de lire.
        self.assertIn("if (g.type !== 'pointerdown' && g.type !== 'focusin') ca.classList.add('i-cine__escale--tenue');", escale)
        self.assertIn("ca.querySelector('.i-cine__escale-corps').addEventListener('scroll', geste", escale)
        self.assertIn("if (!cine.pause) { pauser(true); cine.tenu = true; }", escale)
        self.assertIn("if (cine.tenu) pauser(false);", fonction(SCRIPT, "retirerEscale"))
        self.assertIn("cine.pause = oui; cine.tenu = false;", fonction(SCRIPT, "pauser"))
        self.assertIn("e.key !== 'Escape' && e.target.closest && e.target.closest('.i-cine__escale-corps')", fonction(SCRIPT, "toucheCinema"))
        self.assertIn("cine.carton ? Math.max(1300, cine.duree - cine.nuit3d.t) : 1300", fonction(SCRIPT, "sortir3d"))
        self.assertIn("right: calc(12px + env(safe-area-inset-right))", STYLES)  # téléphone couché : la colonne évite l'encoche
        # Au-dessus de l'étiquette de la carte ; feuille du bas sur téléphone, qui s'ouvre quand on la touche ; mouvement réduit respecté.
        self.assertRegex(STYLES, r"\.i-cine \{[^}]*z-index: 5")
        self.assertIn(".i-cine__etiquette { z-index: 4;", STYLES)
        self.assertRegex(STYLES, r"\.i-cine__escale--tenue \{ height: calc\(100% - 124px")
        self.assertRegex(STYLES, r"prefers-reduced-motion: reduce\)[^\n]*\.i-cine__escale")
        self.assertRegex(STYLES, r"\.i-cine__escale-pied \.n-btn--primaire \{[^}]*flex: 1")

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_route_3d_sans_demi_tour(self):
        # Le pion reculait : un point au large porté au-delà du suivant (aller-retour de 2,4 km), un virage à angle droit.
        code = "\n".join([fonction(SCRIPT, "lisser3d"), "var k = 111.32 * Math.cos(12.6 * Math.PI / 180), A = [-61.4, 12.6, 5];",
                          "function pt(e, n, d) { return [A[0] + e / k, A[1] + n / 110.57, d]; }",
                          "console.log(JSON.stringify([lisser3d([A, pt(2.4, 0, 5), pt(1.5, 0, 5), pt(1.5, 0.05, 5)]),",
                          "  lisser3d([A, pt(6, 0, 5), pt(6, 6, 5)])]));"])
        allers, angle = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)

        def virages(c):
            caps = [math.atan2(b[0] - a[0], b[1] - a[1]) for a, b in zip(c, c[1:]) if (a[0], a[1]) != (b[0], b[1])]
            return [abs((math.degrees(y - x) + 540) % 360 - 180) for x, y in zip(caps, caps[1:])]
        self.assertEqual(len(allers), 2)   # l'aller-retour sauté, le point doublé de l'arrivée fondu
        self.assertLess(max(virages(angle)), 20)   # l'angle droit arrondi, onze degrés par point environ
        self.assertAlmostEqual(angle[-1][1], 12.6 + 6 / 110.57, places=6)   # l'arrivée inchangée

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_retour_suit_l_embarquement(self):
        # Un embarquement repoussé au-delà du retour emporte le retour à la même durée ; le calendrier du retour commence le lendemain.
        self.assertIn("else if (e.target.name === 'debut') caleRetour();", SCRIPT)
        self.assertIn("caleRetour(); basculerQuand();", SCRIPT)
        code = ("var form = {debut: {value: '2026-12-12'}, fin: {value: '2026-12-22', min: ''}};\n"
                + "var debutAvant = ''; function aujourdhui() { return '2026-12-01'; }\n" + fonction(SCRIPT, "caleRetour") + "\nvar r = [];\n"
                "function pas(d) { form.debut.value = d; caleRetour(); r.push([form.fin.value, form.fin.min]); }\n"
                "pas('2026-12-12'); pas('2026-12-15'); pas('2027-02-10'); pas('2027-02-17');\n"
                "form.fin.value = ''; pas('2027-03-01'); console.log(JSON.stringify(r));")
        r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r, [["2026-12-22", "2026-12-13"],    # au chargement : dix nuits, rien ne bouge
                             ["2026-12-22", "2026-12-16"],    # embarquement avancé dans le séjour : le retour reste
                             ["2027-02-17", "2027-02-11"],    # repoussé au-delà : sept nuits gardées (15 → 22 déc.)
                             ["2027-02-24", "2027-02-18"],    # le même jour que le retour : il recule d'autant
                             ["", "2027-03-02"]])             # pas de retour saisi : on n'en invente pas

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_pas_d_embarquement_dans_le_passe(self):
        # Fondateur, 29/12/2026 : un brouillon aux dates passées repart du prochain samedi à la même durée ; le calendrier
        # de l'embarquement commence aujourd'hui, et une date tapée avant est ramenée à aujourd'hui.
        self.assertIn("else if (form.debut.value && form.debut.value < aujourdhui()) { debutAvant = form.debut.value; "
                      "form.debut.value = isoLocal(prochainSamedi()); }", SCRIPT)
        code = ("var form = {debut: {value: '2026-12-19'}, fin: {value: '2026-12-26', min: ''}};\n"
                "var debutAvant = ''; function aujourdhui() { return '2026-12-29'; }\n"
                "function isoLocal(x) { return x.toISOString().slice(0, 10); }\n"
                "function prochainSamedi() { return new Date('2027-01-02T12:00:00Z'); }\n"
                + fonction(SCRIPT, "caleRetour") + "\nvar r = [];\n"
                "if (form.debut.value < aujourdhui()) { debutAvant = form.debut.value; form.debut.value = isoLocal(prochainSamedi()); }\n"
                "caleRetour(); r.push([form.debut.value, form.debut.min, form.fin.value, form.fin.min]);\n"
                "form.debut.value = '2026-12-20'; caleRetour(); r.push([form.debut.value, form.fin.value]);\n"
                "console.log(JSON.stringify(r));")
        r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r, [["2027-01-02", "2026-12-29", "2027-01-09", "2027-01-03"],   # 19 → 26 déc. périmé : samedi 2 janv., sept nuits gardées
                             ["2026-12-29", "2027-01-09"]])                                # tapé dans le passé : aujourd'hui, le retour reste

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_un_autre_bassin_efface_les_envies(self):
        # Fondateur, 29/12/2026 : départ du Marin, envie « Grenadines », puis départ de Bretagne : l'envie restait. Chaque bassin
        # est un graphe à part (D116), une envie sans escale dans le bassin du départ est retirée, et dite ; un port de retour
        # d'un autre bassin aussi (fondateur, 29/12).
        self.assertIn("if (e.target.name === 'depart' || e.target === form) epurerVisites();", SCRIPT)
        code = ("var D = {lieux: [{k: 'marin', z: 'MQ/region:Sud'}, {k: 'bequia', z: 'VC/archipel:Grenadines/ile:Bequia'},\n"
                "  {k: 'trinite', z: 'FR/region:Bretagne', bs: 'atlantique'}, {k: 'brest', z: 'FR/region:Bretagne', bs: 'atlantique'}]};\n"
                "var escales = {}, noms = {'VC/archipel:Grenadines': 'les Grenadines', 'FR/region:Bretagne': 'la Bretagne', bequia: 'Bequia', marin: 'Le Marin'};\n"
                "function nomVu(v) { return noms[v] || v; }\n"   # la page passe par nomVu (noms dans la langue) ; ici, sans D.zones
                "var form = {depart: {value: ''}, retour: {value: ''}}, visites = [], dits = [], dessins = 0, heures = 0;\n"
                "function lieu(k) { return D.lieux.filter(function (l) { return l.k === k; })[0]; }\n"
                "function trouver(v) { return lieu(v) ? v : null; }\n"
                "function dessinerVisites() { dessins++; }\n"
                "function dire(t) { dits.push(t); }\n"
                "function heureParDefaut() { heures++; }\n"
                "function T(t, v) { return t.replace(/\\{(\\w+)\\}/g, function (m, c) { return v[c]; }); }\n"
                "function enumere(l) { return l.join(' et '); }\n"
                + fonction(SCRIPT, "epurerVisites") + "\nvar r = [];\n"
                "form.depart.value = 'marin'; visites = ['VC/archipel:Grenadines', 'bequia']; epurerVisites(); r.push(visites.slice(), dessins);\n"
                "form.depart.value = 'trinite'; epurerVisites(); r.push(visites.slice(), dessins, dits.slice());\n"
                "visites = ['FR/region:Bretagne', 'VC/archipel:Grenadines']; form.depart.value = 'brest'; epurerVisites(); r.push(visites.slice());\n"
                "form.depart.value = 'ailleurs'; epurerVisites(); r.push(visites.slice());\n"
                "visites = ['FR']; form.depart.value = 'trinite'; epurerVisites(); r.push(visites.slice());\n"
                "visites = []; form.retour.value = 'marin'; form.depart.value = 'brest'; epurerVisites(); r.push(form.retour.value, heures, dits[dits.length - 1]);\n"
                "form.retour.value = 'trinite'; epurerVisites(); r.push(form.retour.value, heures);\n"
                "console.log(JSON.stringify(r));")
        r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r, [["VC/archipel:Grenadines", "bequia"], 0,                        # même bassin : rien ne bouge, pas de redessin
                             [], 1, ["Hors de portée : les Grenadines et Bequia."],           # Bretagne : la zone et l'escale des Antilles retirées, dites
                             ["FR/region:Bretagne"],                                         # seule l'envie hors bassin part
                             ["FR/region:Bretagne"],                                         # départ inconnu : on ne touche à rien
                             ["FR"],                                                         # « FR » (deux bassins) a des escales atlantiques : gardé
                             "", 1, "Hors de portée : Le Marin.",                              # retour antillais depuis Brest : effacé, heures recalées, dit
                             "trinite", 1])                                                  # retour du même bassin : gardé

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_parcours_en_etapes(self):
        """D147, fondateur 29/12/2026 : le tirant d'eau suit la coque et la longueur (un monocoque cale plus qu'un catamaran) ;
        « Continuer » contrôle l'étape ouverte, la replie et ouvre la première qui attend ; le profil se garde une fois ses
        trois questions passées."""
        tables = re.search(r"  var PIEDS = .*?\};\n", SCRIPT, re.S).group()
        code = ("var form = { type: { value: 'cata' }, coque: { value: 'mono' }, allure: { value: 'semi' }, taille: { value: '44' }, tirant: { value: '' } };\n"
                "var racine = { querySelector: function () { return { value: '' }; } }, suivis = [], gardes = 0, erreurs = [], portBon = false;\n"
                "var window = { portolea: { suivre: function (n, p) { suivis.push(n + ':' + (p.etape || p.message)); } } };\n"
                "var ETAPES = ['depart', 'quand', 'ou', 'bateau', 'barre', 'style'], faites = {}, ouverte = 'depart', flotte = [], menuFlotte = null;\n"
                "function lireDepart() { if (!portBon) throw new Error('port'); } function lireQuand() {} function ajouterVisite() {}\n"
                "function garderProfil() { gardes++; } function brouillon() {} function erreur(t) { erreurs.push(t); } function ouvrirEtape(nom) { ouverte = nom; }\n"
                + tables + "\n".join(fonction(SCRIPT, n) for n in ("coqueDe", "tirantEstime", "bateauFlotte", "bateauChoisi", "prochaine", "continuer"))
                + "\nvar r = { tirants: [] };\n"
                "bateauChoisi(); r.tirants.push([form.type.value, form.tirant.value]);\n"
                "form.coque.value = 'cata'; bateauChoisi(); r.tirants.push([form.type.value, form.tirant.value]);\n"
                "form.coque.value = 'moteur'; form.allure.value = 'rapide'; form.taille.value = '34'; bateauChoisi(); r.tirants.push([form.type.value, form.tirant.value]);\n"
                "r.cale = Object.keys(PIEDS).every(function (k) { return TIRANTS.mono[k] > TIRANTS.cata[k] && TIRANTS.cata[k] >= TIRANTS.moteur[k]; });\n"
                "continuer(); r.refus = [ouverte, Object.keys(faites), erreurs.slice()];\n"
                "portBon = true; continuer(); r.apresPort = ouverte; continuer(); continuer(); r.apresVoyage = ouverte;\n"
                "form.coque.value = 'mono'; form.taille.value = '44'; form.type.value = 'mono'; form.tirant.value = '';\n"
                "continuer(); r.apresBateau = [ouverte, form.tirant.value, gardes];\n"
                "continuer(); continuer(); r.fin = [ouverte, gardes]; r.suivis = suivis; console.log(JSON.stringify(r));")
        r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(r["tirants"], [["mono", 2.1], ["cata", 1.3], ["moteur_rapide", 1]])
        self.assertTrue(r["cale"])
        self.assertEqual(r["refus"], ["depart", [], ["port"]])      # le port ne se choisit pas dans la liste : on reste, le message est là
        self.assertEqual([r["apresPort"], r["apresVoyage"]], ["quand", "bateau"])
        self.assertEqual(r["apresBateau"], ["barre", 2.1, 0])       # tirant d'eau vide : l'estimation ; le profil attend ses trois réponses
        self.assertEqual(r["fin"], [None, 1])                       # tout est dit : plus d'étape ouverte, le profil est gardé
        self.assertEqual(r["suivis"], ["itineraire_saisie_invalide:port"] + ["itineraire_etape:" + n for n in ("depart", "quand", "ou", "bateau", "barre", "style")])

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_bateau_de_la_flotte(self):
        """Fondateur, 30/12/2026 : pour un loueur, le bateau se dit une fois, dans « Quel bateau ? ». Le menu de sa flotte y arrive
        sur le bateau gardé, sinon le premier ; la fiche répond aux questions à sa place (coque, longueur, tirant d'eau), et ce
        qu'elle n'a pas se demande. « Autre bateau » rend les questions. Un calcul déjà parti garde le bateau décrit ; parti
        avant la flotte avec le bateau gardé, il est refait sur la longueur exacte de la fiche. L'appareil ne garde que ce qui
        est choisi dans le menu."""
        envoi = (ICI.parent / "assets/itineraire-envoi.js").read_text(encoding="utf-8")
        self.assertIn("""page.querySelector('[data-etape="bateau"] [data-etape-corps]')""", envoi)   # le menu, dans l'étape du bateau
        self.assertIn("new CustomEvent('portolea:flotte', { detail: { bateaux: flotte, menu: select } })", envoi)
        self.assertNotRegex(envoi, r"form\.(type|longueur|tirant)\b")   # les champs de l'étape sont ceux du générateur, lui seul les écrit
        self.assertIn("document.addEventListener('portolea:flotte', function (e) { flotteArrive(e.detail); });", SCRIPT)
        self.assertIn("d.bateau = bateauLu();", fonction(SCRIPT, "lire"))   # le calcul et l'arrivée de la flotte lisent le même bateau
        self.assertIn("    saisis[e.target.name] = 1;\n    bateauSaisi(e.target);\n", SCRIPT)   # tout geste du formulaire passe par la règle essayée ici
        self.assertIn("flotte: choixFlotte === 'decrit' ? null : choixFlotte", fonction(SCRIPT, "garderProfil"))   # l'appareil ne garde que le choix fait dans le menu
        noms = re.findall(r"^  function (\w+)\(", SCRIPT, re.M)
        self.assertEqual(sorted(n for n in set(noms) if noms.count(n) > 1), [])   # deux fonctions du même nom : la seconde efface la première, sans erreur
        tables = re.search(r"  var PIEDS = .*?\};\n", SCRIPT, re.S).group()
        code = ("var grille = { hidden: false }, cLong = { hidden: false, parentNode: grille }, cTir = { hidden: false, parentNode: grille };\n"
                "var cartes = { hidden: false }, siMoteur = { hidden: true }, ligne = { textContent: '', hidden: true }, gestes = [];\n"
                "var form, racine = { querySelector: function () { return siMoteur; } }, menu, flotte, menuFlotte, choixFlotte, reglages = {};\n"
                "var demande = null, auRetour = false, programme = null, resultat = { hidden: true }, moteur = null, soumis = 0, LANGUE = 'fr';\n"
                "function Event(type, o) { this.type = type; this.remonte = !!(o && o.bubbles); }\n"
                "function T(t, v) { return t.replace(/\\{(\\w+)\\}/g, function (_, k) { return v[k]; }); }\n"
                "function dessinerEtapes() {} function portee() {} function soumettre() { soumis++; }\n"
                "function libelleChoisi(nom) { return '<' + nom + '>'; }\n"
                "var BATEAUX = [{ id: 3, modele: 'Dufour 412', type: 'mono', longueur_m: 12.4, tirant_m: 2.1 }, { id: 7, modele: 'Lagoon 42', type: 'cata', longueur_m: 12.8, tirant_m: 1.25 },\n"
                "  { id: 9, modele: 'Trawler', type: 'moteur_lent', longueur_m: null, tirant_m: null }, { id: 11, modele: 'Cata de 13 m', type: 'cata', longueur_m: 13, tirant_m: 1.3 }];\n"
                "// une page qui s'ouvre : le choix gardé, un calcul déjà parti, un retour de connexion, les champs laissés (catamaran 13 m par défaut), un programme affiché\n"
                "function neuf(garde, parti, retour, champs, affiche) {\n"
                "  champs = champs || ['cata', '44', '1.3'];\n"
                "  form = { type: { value: champs[0] }, coque: { value: 'cata' }, allure: { value: 'semi' },\n"
                "    taille: { value: champs[1], closest: function () { return cLong; } }, tirant: { value: champs[2], closest: function () { return cTir; } },\n"
                "    querySelector: function () { return { closest: function () { return cartes; } }; } };\n"
                "  menu = { value: '', parentNode: { querySelector: function () { return ligne; } }, dispatchEvent: function (e) { gestes.push(e.type + (e.remonte ? '+' : '')); } };\n"
                "  flotte = []; menuFlotte = null; choixFlotte = garde; demande = parti || affiche ? { bateau: 'avant' } : null; auRetour = !!retour;\n"
                "  programme = affiche ? {} : null; resultat.hidden = !affiche; soumis = 0; gestes = [];\n"
                "  flotteArrive({ bateaux: BATEAUX, menu: menu });\n"
                "}\n"
                "function choisir(valeur) { menu.value = valeur; bateauSaisi(menu); return vue(); }   // le geste du menu, par la règle du formulaire\n"
                "function vue() { return [menu.value, choixFlotte, form.type.value, form.taille.value, +form.tirant.value, cartes.hidden, siMoteur.hidden, cLong.hidden, cTir.hidden, grille.hidden, ligne.hidden ? null : ligne.textContent]; }\n"
                + tables + "\n".join(fonction(SCRIPT, n) for n in ("metres", "coqueDe", "tirantEstime", "tailleDe", "bateauChoisi", "bateauMontre", "bateauFlotte", "bateauLu", "suivreFlotte", "flotteArrive", "bateauSaisi", "resume"))
                + "\nvar r = {};\n"
                "neuf(null); r.premier = vue(); r.gestes = gestes.slice(); r.lu = bateauLu(); r.resume = resume('bateau');\n"
                "r.trawler = choisir('2'); r.resumeSansFiche = resume('bateau');\n"
                "form.taille.value = '34'; bateauChoisi(); bateauSaisi({ name: 'taille' }); r.trawler34 = [choixFlotte, form.type.value, +form.tirant.value, siMoteur.hidden];\n"
                "r.lagoon = choisir('1'); r.retourTrawler = choisir('2').slice(3, 5);\n"
                "reglages = { voile: 7 }; r.autre = choisir('autre'); r.reglagesMenu = reglages; r.resumeAutre = resume('bateau');\n"
                "choixFlotte = null; bateauSaisi({ name: 'depart' }); r.autreChamp = choixFlotte; bateauSaisi({ name: 'coque' }); r.listeSousLesYeux = choixFlotte;\n"
                "flotte = []; menuFlotte = null; r.decrit = [null, 7, 'autre'].map(function (c) { choixFlotte = c; bateauSaisi({ name: 'tirant' }); return choixFlotte; });\n"
                "neuf(7); r.garde = vue();\n"
                "neuf('autre'); r.gardeAutre = vue(); neuf('decrit'); r.gardeDecrit = vue();\n"
                "neuf(null, true); r.parti = vue(); r.partiDemande = demande.bateau; neuf(null, false, true); r.retour = vue(); neuf(7, false, true); r.retourGarde = vue().slice(0, 3);\n"
                "neuf(99); r.disparu = vue().slice(0, 2);\n"
                "neuf(9, false, false, ['moteur_lent', '34', '1']); r.memeEstime = vue().slice(3, 5); neuf(9, false, false, ['moteur_lent', '34', '1.6']); r.memeCorrige = vue().slice(3, 5);\n"
                "neuf(9, false, false, ['cata', '34', '1.1']); r.ficheChangee = vue().slice(2, 5);\n"
                "neuf(7, true, false, ['cata', '44', '1.25']); r.enAttente = [soumis, demande.bateau];\n"
                "neuf(7, false, false, ['cata', '44', '1.25'], true); r.longueurExacte = soumis;\n"
                "neuf(11, false, false, ['cata', '44', '1.3'], true); r.memeFiche = soumis;\n"
                "neuf(11, false, false, ['cata', '44', '1.1'], true); r.ficheCorrigee = [soumis, +form.tirant.value];\n"
                "reglages = { voile: 7 }; neuf(11); r.reglagesGardes = reglages; neuf(null); r.reglagesTombes = reglages;\n"
                "r.metres = [metres(12.8), metres(1.25), metres(2), metres(2.1)]; LANGUE = 'en'; r.metres.push(metres(1.25));\n"
                "console.log(JSON.stringify(r));")
        r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        # menu, choix gardé, type, taille, tirant d'eau ; cachés : cartes de coque, allure, longueur, tirant d'eau, leur grille ; la fiche sous le menu
        self.assertEqual(r["premier"], ["0", 3, "mono", "40", 2.1, True, True, True, True, True, "12,4 m · tirant d’eau 2,1 m"])   # rien de dit : le premier bateau
        self.assertEqual(r["gestes"], ["change"])                    # le dossier envoyé suit, sans passer pour un geste du formulaire
        self.assertEqual(r["lu"], {"type": "mono", "longueur": 12.4, "tirant": 2.1})   # le calcul lit la longueur exacte de la fiche : des ports la limitent
        self.assertEqual(r["resume"], "<flotte> · tirant d’eau 2,1 m")                 # l'étape repliée nomme le bateau
        # fiche sans longueur ni tirant d'eau : demandés, la longueur depuis la tranche par défaut (pas les 40 pieds du bateau d'avant), le tirant d'eau estimé
        self.assertEqual(r["trawler"], ["2", 9, "moteur_lent", "44", 1.2, True, True, False, False, False, None])
        self.assertEqual(r["resumeSansFiche"], "<flotte> · <taille> · tirant d’eau 1,2 m")   # la longueur comptée se lit dans l'étape repliée
        self.assertEqual(r["trawler34"], [9, "moteur_lent", 1, True])   # la longueur donnée : le bateau et le type de la fiche restent, l'allure ne se demande pas
        self.assertEqual(r["lagoon"], ["1", 7, "cata", "44", 1.25, True, True, True, True, True, "12,8 m · tirant d’eau 1,25 m"])
        self.assertEqual(r["retourTrawler"], ["44", 1.2])
        self.assertEqual(r["autre"], ["autre", "autre", "moteur_lent", "44", 1.2, False, False, False, False, False, None])   # les questions reviennent
        self.assertEqual([r["reglagesMenu"], r["resumeAutre"]], [{}, "<coque> · <taille> · tirant d’eau 1,2 m"])   # les vitesses réglées valaient pour l'autre bateau
        # une question du bateau remplie à la main : « Autre bateau » si la liste est sous les yeux ; sans liste (hors session,
        # flotte pas encore validée), un bateau décrit pour cette demande, et « Autre bateau » déjà dit le reste
        self.assertEqual([r["autreChamp"], r["listeSousLesYeux"], r["decrit"]], [None, "autre", ["decrit", "decrit", "autre"]])
        self.assertEqual(r["garde"], ["1", 7, "cata", "44", 1.25, True, True, True, True, True, "12,8 m · tirant d’eau 1,25 m"])
        self.assertEqual(r["gardeAutre"], ["autre", "autre", "cata", "44", 1.3, False, True, False, False, False, None])   # « Autre bateau » dit : rien ne bouge
        self.assertEqual(r["gardeDecrit"], ["autre", "decrit", "cata", "44", 1.3, False, True, False, False, False, None])   # décrit à la main : pareil
        self.assertEqual(r["parti"], ["autre", None, "cata", "44", 1.3, False, True, False, False, False, None])   # calcul déjà parti : le bateau décrit reste, rien n'est retenu
        self.assertEqual(r["partiDemande"], "avant")                 # et sa demande n'est pas touchée
        self.assertEqual(r["retour"], r["parti"])                    # demande qui attendait le retour de la connexion : pareil, que la flotte arrive avant ou après le calcul
        self.assertEqual(r["retourGarde"], ["1", 7, "cata"])         # le bateau gardé, lui, revient
        self.assertEqual(r["disparu"], ["0", 3])                     # bateau retiré de la flotte : le premier
        self.assertEqual([r["memeEstime"], r["memeCorrige"]], [["34", 1], ["34", 1.6]])   # le même bateau qu'à la dernière visite : la longueur donnée reste, le tirant d'eau corrigé aussi
        self.assertEqual(r["ficheChangee"], ["moteur_lent", "34", 1])   # son type a changé dans « Ma flotte » : le tirant d'eau qui n'était qu'estimé suit
        # calcul parti avant la flotte, sur les 13 m de la tranche : en attente, il part avec les 12,8 m de la fiche ; affiché, il est refait
        self.assertEqual(r["enAttente"], [0, {"type": "cata", "longueur": 12.8, "tirant": 1.25}])
        self.assertEqual(r["longueurExacte"], 1)
        self.assertEqual(r["memeFiche"], 0)                          # la fiche dit ce que le calcul a lu : le programme affiché reste
        self.assertEqual(r["ficheCorrigee"], [1, 1.3])               # tirant d'eau corrigé dans « Ma flotte » : le programme affiché se recalcule
        self.assertEqual([r["reglagesGardes"], r["reglagesTombes"]], [{"voile": 7}, {}])   # les vitesses réglées à la main valent pour un type de bateau
        self.assertEqual(r["metres"], ["12,8", "1,25", "2", "2,1", "1.25"])

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_syntaxe_des_scripts(self):
        for nom in ("itineraire.js", "itineraire-page.js", "itineraire-envoi.js"):
            subprocess.run(["node", "--check", str(ICI.parent / "assets" / nom)], check=True, capture_output=True)


def fonction(source, nom):
    """Une fonction de premier niveau d'un script (deux espaces d'indentation), accolades comptées : sans accolade dans ses chaînes."""
    debut = source.index("\n  function " + nom + "(") + 1
    profondeur, i = 0, source.index("{", debut)
    while True:
        profondeur += {"{": 1, "}": -1}.get(source[i], 0)
        if profondeur == 0:
            return source[debut:i + 1]
        i += 1


class BaseDuLoueur(unittest.TestCase):
    """Départ d'une base de mon entreprise (D066) : heures par défaut, rendez-vous, restitution, nom sur la couverture."""

    def test_blocs_du_programme(self):
        self.assertIn("document.addEventListener('portolea:bases'", SCRIPT)  # posé par itineraire-envoi.js
        self.assertIn("e.target === form) heureParDefaut();", SCRIPT)  # un port choisi dans la liste recalcule les heures
        self.assertIn("retourChoisi: retourChoisi", fonction(SCRIPT, "brouillon"))
        self.assertIn("blocBase('Rendez-vous chez', demande.depart, base, quand, true)", fonction(SCRIPT, "embarquement"))
        self.assertIn("fil(f, x) + (dernier ? restitution() : '')", SCRIPT)
        self.assertIn("T('Votre croisière avec {nom}', { nom: esc(pro.nom) })", fonction(SCRIPT, "couverture"))
        self.assertIn("embarquement: rendezVous(true)", SCRIPT)  # gelé dans la copie envoyée, même avant la vérification
        bloc = fonction(SCRIPT, "blocBase")
        for champ in ("esc(b.ponton)", "esc(b.consignes)", "esc(b.vhf)", "esc(b.telephone)", "esc(pro.nom)"):  # saisi par le loueur
            self.assertIn(champ, bloc)
        self.assertIn("pro && (tous || pro.verifiee) && demande.loue !== false", fonction(SCRIPT, "vitrine"))  # marque vérifiée seulement (D048), sauf pour geler
        self.assertRegex(STYLES, r"\.i-base__consignes \{[^}]*white-space: pre-line")

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_evenements_de_la_nuit(self):
        """D074 : un événement s'affiche la nuit qu'il couvre (édition datée, jour d'un rendez-vous hebdomadaire), sinon le mois
        avec « dates à confirmer » ; sans dates saisies, le mois seul."""
        import evenements
        self.assertEqual(evenements.jours_semaine("tous les vendredis soir (sauf Vendredi saint)"), [4])
        self.assertEqual(evenements.jours_semaine("tous les soirs, surtout le vendredi"), list(range(7)))
        self.assertEqual(evenements.jours_semaine("fin juin – début juillet"), [])
        code = "\n".join(["var JOURS = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'];",
                          "var window = {portolea: {date: (iso, o) => new Intl.DateTimeFormat('fr-FR', o).format(new Date(iso + 'T00:00:00Z'))}};",  # D102
                          "function T(s, v) { return v ? s.replace(/\\{(\\w+)\\}/g, function (m, k) { return k in v ? v[k] : m; }) : s; }",  # D102
                          fonction(SCRIPT, "dateLongue"), fonction(SCRIPT, "cetteNuit"),
                          "const date = {n: 'Carnaval', m: [2], q: 'février', p: ['2027-02-06', '2027-02-10']},",
                          "  hebdo = {n: 'Fish Friday', m: [1, 2, 3], q: 'tous les vendredis soir', j: [4]}, mois = {n: 'Fête', m: [2], q: 'en février'};",
                          "console.log(JSON.stringify([cetteNuit(date, '2027-02-08', false), cetteNuit(date, '2027-02-12', false),",
                          "  cetteNuit(hebdo, '2027-02-12', false), cetteNuit(hebdo, '2027-02-11', false), cetteNuit(mois, '2027-02-11', false),",
                          "  cetteNuit(date, '2027-02-20', true)]));"])
        r = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual([x and x["rang"] for x in r], [0, None, 1, None, 2, 2])
        self.assertEqual(r[0]["quand"], "du 6 au 10 février")
        self.assertEqual(r[2]["quand"], "ce vendredi : tous les vendredis soir")
        self.assertIn("dates à confirmer", r[4]["quand"])

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_heures_et_rendez_vous(self):
        moteur = (ICI.parent / "assets/itineraire.js").read_text(encoding="utf-8")
        code = "\n".join([fonction(moteur, "hhmm"), "const I = {hhmm};",
            "let pro = null, D = null, escales = {}, heureChoisie = false, retourChoisi = false, demande = null, programme = null;",
            "const form = {loue: {value: 'oui'}, depart: {value: 'Le Marin'}, retour: {value: ''}, heureDepart: {value: ''}, heureRetour: {value: ''}};",
            "function trouver(s) { return ({'le marin': 'k/marin', 'rodney bay': 'k/rodney'})[s.trim().toLowerCase()] || null; }"]
            + [fonction(SCRIPT, n) for n in ("heureParDefaut", "enMinutes", "baseSaisie", "vitrine", "rendezVous")] + [
            "const r = [], lire = () => [form.heureDepart.value, form.heureRetour.value], marin = {accueil_heure: '17:00:00', prise_en_main_min: 120, retour_heure: '09:00:00'};",
            "heureParDefaut(); r.push(lire());",
            "pro = {nom: 'Alizés Location', verifiee: true, bases: {'k/marin': marin}}; heureParDefaut(); r.push(lire());",
            "D = {}; heureParDefaut(); r.push(lire());",
            "form.retour.value = 'Rodney Bay'; heureParDefaut(); r.push(lire());",
            "form.retour.value = ''; heureChoisie = true; form.heureDepart.value = '14:00'; heureParDefaut(); r.push(lire());",
            "heureChoisie = false; pro.bases['k/marin'] = {accueil_heure: '23:00', prise_en_main_min: 480}; heureParDefaut(); r.push(lire());",
            "pro.bases['k/marin'] = {prise_en_main_min: 60}; heureParDefaut(); r.push(lire());",
            "pro.bases['k/marin'] = marin; demande = {depart: 'k/marin', loue: true}; programme = {embarquement: {heure: '19:00', retour: '09:00'}}; r.push(rendezVous());",
            "programme.embarquement.heure = '20:00'; r.push(rendezVous());",
            "demande.retour = 'k/rodney'; r.push(rendezVous());",
            "pro.verifiee = false; r.push(rendezVous());",
            "pro.verifiee = true; demande.loue = false; r.push(rendezVous());",
            "console.log(JSON.stringify(r));"])
        sortie = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
        self.assertEqual(sortie[:7], [
            ["17:00", "10:00"],  # sans entreprise
            ["17:00", "10:00"],  # escales pas encore chargées : on ne sait pas encore que Le Marin est une base
            ["19:00", "09:00"],  # accueil 17 h + 2 h de prise en main ; bateau rendu à l'heure de la base
            ["19:00", "10:00"],  # aller simple vers un port qui n'est pas une base
            ["14:00", "09:00"],  # heure choisie par le loueur pour ce client : gardée
            ["23:59", "10:00"],  # jamais au-delà de minuit ; sans heure de restitution, celle du générateur
            ["17:00", "10:00"]])  # sans heure d'accueil : celle du générateur
        self.assertEqual(sortie[7:], [
            {"accueil": "17:00", "prise": 120, "retour": "09:00"},
            {"accueil": "18:00", "prise": 120, "retour": "09:00"},  # client attendu plus tard : l'accueil suit
            {"accueil": "18:00", "prise": 120, "retour": None},  # retour à un port qui n'est pas une base
            None,  # entreprise non vérifiée : rien de la base dans le programme ni dans le lien
            None])  # son propre bateau


class Finitions(unittest.TestCase):
    """Recette du 30/12/2026 (D147), « Oui, prépare-les » du fondateur : accords, noms traduits, lien du dernier jour, tuiles."""

    def node(self, code):
        return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_milles_au_nombre_ecrit(self):
        # « J4 Anse Mamin 2 mille · 1 h » : 1,96 mille s'écrivait « 2 » au singulier ; l'accord suit maintenant le nombre écrit.
        r = self.node("\n".join(["let LANGUE = 'fr';", "function T(s, v) { return s.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]); }",
                                 fonction(SCRIPT, "nombre"), fonction(SCRIPT, "milles"),
                                 "const fr = [milles(1.96, 0), milles(1.4, 0), milles(1.5), milles(1.96), milles(0.4), milles(12.4, 0)];",
                                 "LANGUE = 'es';", "console.log(JSON.stringify([fr, [milles(0.5), milles(1, 0), milles(1.5), milles(1.04), milles(1.96, 0)]]));"]))
        # le singulier va jusqu'à 2 en français, à 1 seul ailleurs : « 0,5 millas » (recette du 31/12 ; EN, DE, PL écrivent NM, sm, Mm)
        self.assertEqual(r, [["2 milles", "1 mille", "1,5 mille", "2 milles", "0,4 mille", "12 milles"],
                             ["0,5 milles", "1 mille", "1,5 milles", "1 mille", "2 milles"]])

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_totaux_au_pluriel_polonais(self):
        # « 12 postoje », « 9 wyspy » : après 5 (et 12 à 14), le polonais prend la seconde forme ; les totaux écrivent le nombre à part.
        r = self.node("\n".join([fonction(SCRIPT, "forme"), fonction(SCRIPT, "pluriel"),
                                 "const e = ['postój', 'postoje|postojów'], i = ['wyspa', 'wyspy lub wybrzeża|wysp lub wybrzeży'];",
                                 "console.log(JSON.stringify([[1, 3, 5, 12, 22, 25].map(n => forme(n, e[0], e[1])), forme(9, i[0], i[1]), forme(4, i[0], i[1]),",
                                 "  pluriel(5, 'noc', 'noce|nocy'), forme(12, 'escale', 'escales'), forme(1, 'escale', 'escales')]));"]))
        self.assertEqual(r, [["postój", "postoje", "postojów", "postojów", "postoje", "postojów"], "wysp lub wybrzeży", "wyspy lub wybrzeża",
                             "5 nocy", "escales", "escale"])
        self.assertEqual(SCRIPT.count("forme(escalesVues.length, T('escale'), T('escales'))") + SCRIPT.count("forme(escales.length, T('escale'), T('escales'))"), 2)
        self.assertEqual(SCRIPT.count("forme(iles.length, T('île'), T('îles ou côtes'))"), 2)
        import i18n
        pl = i18n.lire("pl")
        self.assertEqual(pl[i18n.empreinte("escales")], "postoje|postojów")
        self.assertEqual(pl[i18n.empreinte("îles ou côtes")], "wyspy lub wybrzeża|wysp lub wybrzeży")
        # la carte du monde écrit aussi « 1 379 escales » sous chaque bassin, avec la même ligne
        zones = (ICI.parent / "assets/carte-zones.js").read_text(encoding="utf-8")
        r = self.node("\n".join(["let mot = 'postoje|postojów'; const T = () => mot;", fonction(zones, "compteEscales"),
                                 "const pl = [compteEscales(1379, 'pl'), compteEscales(23, 'pl'), compteEscales(212, 'pl')];",
                                 "mot = 'escales'; console.log(JSON.stringify([pl, compteEscales(1379, 'fr')]));"]))
        self.assertEqual(r, [["1379 postojów", "23 postoje", "212 postojów"], "1 379 escales"])

    def test_titre_espagnol_sans_article(self):
        # « Rumbo a Granadinas » : un archipel prend l'article en espagnol (las Granadinas, los Roques) ; le titre dit la destination.
        import i18n
        self.assertEqual(i18n.lire("es")[i18n.empreinte("Cap sur {lieux}")], "Destino: {lieux}")

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_ile_et_pays_dans_la_langue_de_la_page(self):
        # « Port de Plaisance de Propriano — Corse » sur la page anglaise : l'île, le pays et les zones prennent le nom de la langue (D.np).
        r = self.node("\n".join(["let LANGUE = 'en';", "const D = {zones: {FR: 'France', 'FR/ile:Corse': 'Corse', GD: 'Grenade'},",
                                 "  np: {'FR/ile:Corse': {en: 'Corsica', de: 'Korsika'}, GD: {en: 'Grenada'}}};"]
                                + [fonction(SCRIPT, n) for n in ("nomLocal", "pays", "nomZone", "ile", "ileOuPays")] + [
                                 "const corse = {z: 'FR/ile:Corse', p: 'FR'}, grenade = {z: 'GD', p: 'GD'};",
                                 "const en = [ileOuPays(corse), ile(grenade), ile(grenade) === pays('GD')];",
                                 "LANGUE = 'fr'; console.log(JSON.stringify([en, ileOuPays(corse), ile(grenade)]));"]))
        self.assertEqual(r, [["Corsica", "Grenada", True], "Corse", "Grenade"])
        self.assertNotIn("esc(D.zones[z])", SCRIPT)  # titres de chapitre et noms de la planche
        self.assertIn("var nom = nomZone(z) || (lieu(z) ? court(z) : z);", fonction(SCRIPT, "enBref"))  # la demande du bloc de connexion

    def test_lien_de_fiche_le_dernier_jour(self):
        # Le dernier jour, sans nuit, n'avait pas de lien vers la fiche du port d'arrivée.
        self.assertIn("else if (dernier) h += lienFiche(cle);", SCRIPT)
        self.assertIn("+ lienFiche(cle) + '</section>'", fonction(SCRIPT, "blocMouillage"))
        self.assertIn("T('La fiche complète {lieu}'", fonction(SCRIPT, "lienFiche"))

    def test_destinations_dans_la_langue_de_la_page(self):
        # « Grenadines (Saint-Vincent-et-les-Grenadines) » dans le résumé de la page polonaise (dev, 30/12) : le libellé français du
        # moteur reste la clé de la recherche ; résumé, pastilles, suggestions et portée prennent les noms et la précision de la langue.
        import i18n
        r = self.node("\n".join([
            "let LANGUE = 'en';",
            "const T = (s) => LANGUE === 'fr' ? s : ({pays: 'country', 'île': 'island', archipel: 'archipelago', zone: 'area'})[s] || s;",
            "const D = {zones: {VC: 'Saint-Vincent-et-les-Grenadines', 'VC/archipel:Grenadines': 'Grenadines', GD: 'Grenade', 'GD/ile:Grenade': 'Grenade',",
            "  BS: 'Bahamas', 'BS/archipel:Eleuthera': 'Eleuthera', 'BS/ile:Eleuthera': 'Eleuthera', 'GR/zone:Crete': 'Crète', 'VC/ile:Saint-Vincent': 'Saint-Vincent'},",
            "  np: {VC: {en: 'Saint Vincent and the Grenadines'}, GD: {en: 'Grenada'}, 'GD/ile:Grenade': {en: 'Grenada'}, 'GR/zone:Crete': {en: 'Crete'},",
            "    'VC/ile:Saint-Vincent': {en: 'Saint Vincent and the Grenadines'}}};",
            "const noms = {'VC/archipel:Grenadines': 'Grenadines (Saint-Vincent-et-les-Grenadines)', GD: 'Grenade (pays)', 'GD/ile:Grenade': 'Grenade (île)',",
            "  'BS/archipel:Eleuthera': 'Eleuthera (archipel)', 'GR/zone:Crete': 'Crète (zone)', 'MQ:Le Marin': 'Le Marin, port de plaisance — Martinique',",
            "  'VC/ile:Saint-Vincent': 'Saint-Vincent'};"]
            + [fonction(SCRIPT, n) for n in ("nomLocal", "nomZone", "nomVu")] + [
            "const z = ['VC/archipel:Grenadines', 'GD', 'GD/ile:Grenade', 'BS/archipel:Eleuthera', 'GR/zone:Crete', 'MQ:Le Marin', 'XX', 'VC/ile:Saint-Vincent'];",
            "const en = z.map((c) => nomVu(c)); LANGUE = 'fr'; console.log(JSON.stringify([en, z.map((c) => nomVu(c))]));"]))
        self.assertEqual(r, [["Grenadines (Saint Vincent and the Grenadines)", "Grenada (country)", "Grenada (island)", "Eleuthera (archipelago)",
                              "Crete (area)", "Le Marin, port de plaisance — Martinique", "XX", "Saint-Vincent"],
                             ["Grenadines (Saint-Vincent-et-les-Grenadines)", "Grenade (pays)", "Grenade (île)", "Eleuthera (archipel)",
                              "Crète (zone)", "Le Marin, port de plaisance — Martinique", "XX", "Saint-Vincent"]])
        # Saint-Vincent, l'île, portait le nom du pays sur les pages EN, DE, ES, PL (Wikidata, recette du 31/12) : elle garde le sien
        for appel in ("esc(nomVu(v))", "{ nom: nomVu(v) }", "enumere(retirees.map(function (v) { return nomVu(v); }))",
                      "enumere(visites.map(function (v) { return nomVu(v); }))", "n: nomZone(z), z: z.length === 2 ? '' : nomZone(z.slice(0, 2))",
                      "a: nomLocal(z) ? autres.concat(D.zones[z]) : autres"):
            self.assertIn(appel, SCRIPT)
        self.assertEqual(SCRIPT.count("esc(noms[z.zone] ? nomVu(z.zone) : z.nom)"), 2)
        self.assertNotIn("noms[v] || v", SCRIPT)
        for lg, (archipel, zone) in {"en": ("archipelago", "area"), "pl": ("archipelag", "obszar")}.items():
            table = i18n.lire(lg)
            self.assertEqual((table[i18n.empreinte("archipel")], table[i18n.empreinte("zone")]), (archipel, zone))

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_lien_partage_dernier_jour_et_milles(self):
        # Recette du 31/12 : la page du lien partagé écrivait encore « 2 mille » pour 1,96 et laissait le dernier jour sans lien de fiche.
        js = (ICI.parent / "assets/partage.js").read_text(encoding="utf-8")
        r = self.node("\n".join(["const P = {LANGUE: 'fr'};", "function T(s, v) { return s.replace(/\\{(\\w+)\\}/g, (m, k) => v[k]); }",
                                 fonction(js, "nombre"), fonction(js, "milles"),
                                 "const fr = [milles(1.96), milles(1.4), milles(12.4)]; P.LANGUE = 'es';",
                                 "console.log(JSON.stringify([fr, [milles(0.5), milles(1), milles(1.96)]]));"]))
        self.assertEqual(r, [["2 milles", "1,4 mille", "12 milles"], ["0,5 milles", "1 mille", "2 milles"]])
        self.assertIn("[['route', T('Distance'), milles(f.nm)], ", js)
        self.assertNotIn("f.nm < 2 ?", js)
        self.assertIn("} else if (dernier && f.vers) {\n        var fin = ficheArrivee(f.vers);", js)
        self.assertIn("T('La fiche complète {lieu}', { lieu: P.LANGUE === 'fr' ? deLieu(n) : n })", fonction(js, "ficheArrivee"))

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_point_virgule_hors_francais(self):
        # « at least 8 nights ; Les Saintes » (recette de l'en-tête, 31/12) : l'espace avant le point-virgule n'existe qu'en français.
        r = self.node("\n".join(["let LANGUE = 'en';", fonction(SCRIPT, "pointVirgule"),
                                 "const en = pointVirgule(); LANGUE = 'fr'; console.log(JSON.stringify([en, pointVirgule()]));"]))
        self.assertEqual(r, ["; ", " ; "])
        self.assertEqual((SCRIPT.count("join(' ; ')"), SCRIPT.count(".join(pointVirgule())")), (0, 4))

    @unittest.skipUnless(shutil.which("node"), "node absent")
    def test_mesure_ignore_le_formulaire_lui_meme(self):
        # Le port choisi envoie « change » au formulaire : mesure.js y lisait form.type, le champ caché « type » (un élément), puis
        # dernier.slice échouait en quittant la page et formulaire_abandon ne partait jamais (recette de l'en-tête, 31/12).
        mesure = (ICI.parent / "assets/mesure.js").read_text(encoding="utf-8")
        r = self.node("\n".join(["const envoyes = []; function suivre(n) { envoyes.push(n); }",
                                 "var FORMULAIRES = [['.i-page', 'itineraire']], suivis = [];", fonction(mesure, "etatDe"), fonction(mesure, "champ"),
                                 "const bloc = { querySelectorAll: () => [1] };",
                                 "const form = { getAttribute: () => null, closest: (s) => s === '.i-page' ? bloc : s === 'form' ? form : null, attributes: [],",
                                 "  name: '', id: '', type: { name: 'type' } };",
                                 "const port = { form: form, name: 'depart', id: '', getAttribute: () => null, type: 'text' };",
                                 "champ({ target: port }); champ({ target: form }); const x = suivis[0];",
                                 "console.log(JSON.stringify([x.nom, x.dernier, typeof x.dernier.slice, envoyes]));"]))
        self.assertEqual(r, ["itineraire", "depart", "function", ["formulaire_debut"]])

    def test_tuiles_des_coques_sur_petit_telephone(self):
        # « Monocoqu / e » de 320 à 375 px : sur un petit téléphone, la tuile garde son mot entier. Le plus long, « Monokadłub »,
        # fait 65 px à 12,16 px pour 62 px de place à 320 px : à 3,6 % et 1 px de marge, il tient (mesuré en cinq langues, 320 à 414 px).
        self.assertRegex(STYLES, r"@media \(max-width: 420px\) \{[^}]*\n  \.i-choix--3 \.i-choix__carte \{ padding-inline: 1px; "
                                 r"font-size: clamp\(11px, 3\.6vw, 15px\); hyphens: auto; \}")


if __name__ == "__main__":
    unittest.main()
