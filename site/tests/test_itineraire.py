"""python3 -m unittest discover -s site/tests

Moteur d'itinéraire (D040) : itineraire.js lancé par node sur les données réelles (site/itineraire_donnees.py).
Soleil, vitesses, durée d'étape selon le vent, puis programmes entiers : heures de jour, niveau, formalités, ponts, nuit en mer,
embarquement, avitaillement, et le calage sur les croisières réelles de la Martinique aux Grenadines.
"""
import gzip
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import donnees  # noqa: E402
import itineraire_donnees  # noqa: E402
import page_itineraire  # noqa: E402
import passages  # noqa: E402
import referentiel  # noqa: E402

HARNAIS = r"""
const [D, source, monde] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
global.window = {portolea: {}};
eval(source);
const I = window.portolea.itineraire, M = I.creer(D);
const k = n => D.lieux.find(l => l.k.includes(n)).k, L = n => M.lieu(k(n));
const cata = {type: 'cata', longueur: 12.8, tirant: 1.3};
const local = (ms, jour) => I.hhmm((ms + I.decalage('America/Martinique', ms) * 60000 - jour) / 60000);
const marin = {depart: k('Cul-de-Sac du Marin'), debut: '2027-02-06', fin: '2027-02-13', bateau: cata, heureDepart: '11:00'};
// Location au départ de la marina : embarquement à 17 h, les Grenadines demandées.
const soir = {...marin, depart: k('Le Marin, port de plaisance'), heureDepart: '17:00', fin: '2027-02-20', visiter: ['VC/archipel:Grenadines']};
const etape = (a, b, bateau, r) => { const e = M.etape(L(a), L(b), bateau || cata, 2, r); return e && {nm: e.nm, heures: e.heures, allure: e.allure,
  moteur: e.partMoteur, expose: e.expose, devente: e.devente, vent: e.vent, parcouru: e.parcouru}; };
const leger = p => p.erreur ? p : {...p, variantes: p.variantes.map(v => v.escales), jours: p.jours.map(f => ({...f, etape: f.etape && {nm: f.etape.nm,
  heures: f.etape.heures, allure: f.etape.allure}}))};
const jan = Date.UTC(2027, 0, 15), juin = Date.UTC(2027, 5, 21);
const prog = marin7 => {
  const p = M.programme(marin7);
  return [leger(p), p.erreur ? [] : M.alternatives(marin7, p, 2).map(a => ({lieu: a.lieu, note: a.note, arrivee: a.journee.arrivee || 0, limite: a.journee.limite || 0}))];
};
const [p7, alternatives] = prog(marin);
console.log(JSON.stringify({
  soleil: [local(I.soleil(14.6, -61.07, jan).lever, jan), local(I.soleil(14.6, -61.07, jan).coucher, jan), local(I.soleil(14.6, -61.07, juin).coucher, juin)],
  vitesses: [I.vitesses(cata), I.vitesses({type: 'mono', longueur: 10}), I.vitesses({type: 'mono', longueur: 16.5}),
             I.vitesses({type: 'moteur_rapide', longueur: 9}), I.vitesses(cata, {voile: 7, moteur: 8})],
  rodney: etape('Cul-de-Sac du Marin', 'IGY Rodney'), retourRodney: etape('IGY Rodney', 'Cul-de-Sac du Marin'),
  rodneySansMarge: etape('Cul-de-Sac du Marin', 'IGY Rodney', cata, {marge: 0}),
  rodneyMono: etape('Cul-de-Sac du Marin', 'IGY Rodney', {type: 'mono', longueur: 10}),
  rodneyVedette: etape('Cul-de-Sac du Marin', 'IGY Rodney', {type: 'moteur_rapide', longueur: 10}),
  auVent: etape('Bourg / Coquelet', 'Saint-François : marina'), sousLeVent: etape('Saint-François : marina', 'Bourg / Coquelet'),
  auVentVoile: etape('Bourg / Coquelet', 'Saint-François : marina', cata, {seuilMoteur: 0}),
  devent: etape('Saint-Pierre : Quartier', 'Grande Anse d’Arlet'),
  grenadines: etape('Port Elizabeth', 'Clifton Harbour'),
  p7, alternatives, p7bis: leger(M.programme(marin)),
  junior: leger(M.programme({...marin, niveau: 'junior', equipage: 'famille_enfants', style: 'famille', rythme: 'detente'})),
  rodneyJ1: leger(M.programme({...marin, heureDepart: '08:00', imposes: {0: k('IGY Rodney')}})),
  arletBourg: leger(M.programme({...marin, depart: k('4.03/Marigot Bay'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '08:00',
                                  imposes: {0: k('Anse du Bourg des Anses-d’Arlet')}})),
  petiteAnse: leger(M.programme({...marin, depart: k('4.03/Marigot Bay'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '08:00',
                                 imposes: {0: k('Petite Anse d’Arlet')}})),
  anseNoire: M.programme({...marin, depart: k('4.03/Marigot Bay'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '08:00',
                          imposes: {0: k('Anse Noire')}}),
  voeuProche: leger(M.programme({...marin, visiter: ['LC']})),
  voeuLoin: leger(M.programme({...marin, visiter: ['GD', 'nulle part']})),
  voeuBequia: leger(M.programme({...marin, fin: '2027-02-20', niveau: 'expert', visiter: ['VC/archipel:Grenadines/ile:Bequia']})),
  voeuBequiaLent: leger(M.programme({...marin, fin: '2027-02-20', niveau: 'expert', visiter: ['VC/archipel:Grenadines/ile:Bequia'],
                                     reglages: {voile: 4, moteur: 4.5}})),
  g14: leger(M.programme(soir)), g9: leger(M.programme({...soir, fin: '2027-02-15'})), g7: leger(M.programme({...soir, fin: '2027-02-13'})),
  // D147 : un skipper professionnel, sept et dix nuits, comme les croisières à la cabine du Marin (croisieres-reference.csv).
  pro7: leger(M.programme({...soir, fin: '2027-02-13', barre: 'pro'})), pro10: leger(M.programme({...soir, fin: '2027-02-16', barre: 'pro'})),
  debutant7: leger(M.programme({...soir, fin: '2027-02-13', barre: 'debutant'})),
  juniorLoin: leger(M.programme({...marin, niveau: 'junior', visiter: ['VC/archipel:Grenadines']})),
  portee: M.destinations(marin).filter(z => ['MQ', 'LC', 'VC/archipel:Grenadines', 'GD'].includes(z.zone)),
  pitons: etape('Malgretoute', 'Port Elizabeth'),
  wallilabou: etape('Wallilabou', '4.06/Malgretoute'),
  sansDate: leger(M.programme({depart: marin.depart, nuits: 7, mois: 7, annee: 2027, bateau: cata})),
  simpson: leger(M.programme({...marin, depart: k('Simpson Bay Marina'), fin: '2027-02-11'})),
  nuit: leger(M.programme({...marin, fin: '2027-02-16', niveau: 'expert', loue: false, rythme: 'intense', nuit: 'voulue', heureRetour: '17:00'})),
  nuitJunior: leger(M.programme({...marin, fin: '2027-02-16', niveau: 'junior', rythme: 'intense', nuit: 'voulue'})),
  nuitConfirme: leger(M.programme({...marin, fin: '2027-02-16', rythme: 'intense', nuit: 'voulue'})),
  // Retours du fondateur du 27/11/2026 : Bas-du-Fort → Saint-Martin, Marina Royale derrière son pont, un bateau à moteur.
  royale: M.programme({depart: k('Marina Bas-du-Fort'), retour: k('Marina Royale'), nuits: 10, mois: 1, annee: 2027, bateau: cata}).erreur,
  versSxm: leger(M.programme({depart: k('Marina Bas-du-Fort'), retour: k('Marina Fort Louis'), nuits: 8, mois: 1, annee: 2027, bateau: cata})),
  // Quatre styles (D071) : le même départ, du plus court au plus long ; une croisière sans mouillage difficile d'accès.
  styles: ['farniente', 'equilibre', 'cap'].map(style => M.programme({...marin, style}).total.nm),
  sansDifficiles: M.programme({...soir, fin: '2027-02-20', style: 'farniente', exclureDifficiles: true}).escales,
  // Calendrier (D074) : le carnaval de Fort-de-France (6 au 10 février 2027) attire une nuit à moins de 3 milles de la ville.
  carnaval: M.programme({depart: k('Le Marin, port de plaisance'), debut: '2027-02-06', fin: '2027-02-13', bateau: cata, style: 'equilibre'}).jours
    .filter(f => f.nuit && f.date >= '2027-02-06' && f.date <= '2027-02-10').map(f => f.nuit),
  pisteSxm: M.programme({depart: k('Marina Fort Louis'), retour: k('Marina Bas-du-Fort'), nuits: 10, mois: 1, annee: 2027, bateau: cata}).piste,
  g10: M.programme({...soir, fin: '2027-02-16'}).escales,
  vedetteSxm: leger(M.programme({depart: k('Marina Bas-du-Fort'), retour: k('Marina Fort Louis'), nuits: 4, mois: 1, annee: 2027,
                                 bateau: {type: 'moteur_rapide', longueur: 12, tirant: 1}})),
  grenade: leger(M.programme({...marin, depart: k('Port Louis Marina'), niveau: 'expert'})),
  allerConfirme: leger(M.programme({...marin, retour: k('Port Louis Marina'), fin: '2027-02-16'})),
  allerJunior: M.programme({...marin, retour: k('Port Louis Marina'), fin: '2027-02-16', niveau: 'junior'}),
  allerExpert: leger(M.programme({...marin, retour: k('Port Louis Marina'), fin: '2027-02-16', niveau: 'expert'})),
  aout: leger(M.programme({...marin, debut: '2027-08-07', fin: '2027-08-14'})),
  noel: leger(M.programme({...marin, debut: '2026-12-26', fin: '2027-01-02', niveau: 'junior', rythme: 'equilibre'})),
  bimini: leger(M.programme({...marin, depart: k('Bimini Big Game'), fin: '2027-02-11', bateau: {type: 'moteur_rapide', longueur: 11, tirant: 0.9}})),
  inconnu: M.programme({...marin, depart: 'nulle part'}),
  // D116 : les idées de croisière des quatre autres bassins, en septembre (en juin, les jours de l'hiver austral ne mènent pas à l'île des Pins) ; une étape et un coucher de soleil de l'autre côté de 180°.
  monde: monde.map(i => leger(M.programme({depart: i[2], visiter: i[3].split(','), nuits: i[4], mois: 9, bateau: cata}))),
  // Les mêmes à Noël : pas d'alerte « vents de Noël » hors des Antilles (recette du 16/12, B2)
  mondeNoel: monde.map(i => (M.programme({depart: i[2], visiter: i[3].split(','), nuits: i[4], debut: '2026-12-19', bateau: cata}).alertes || [])),
  antimeridien: {tonga: etape('Savusavu', 'Neiafu'), soleil: [I.soleil(-18.65, 186.02, juin).coucher, I.soleil(-18.65, -173.98, juin).coucher]},
  // Sans heure : à bord à 17 h sur un bateau loué (nuit au port), 9 h sur son propre bateau.
  // Sous le vent : la plus grande longitude atteinte par la route à la latitude d'une île (côte au vent = plus à l'est).
  routesAbritees: [['Baliceaux', '4.06/Malgretoute', 13.13, 13.38], ['4.06/Malgretoute', 'Kingstown', 13.13, 13.38], ['Mount Hartman', 'L’Esterre', 11.98, 12.24],
               ['Le Marin, port de plaisance', 'Le François', 14.43, 14.86]].map(([a, b, s, n]) => {
    const e = M.etape(L(a), L(b), cata, 2), pts = [[L(a).lo, L(a).la]].concat(e.trace, [[L(b).lo, L(b).la]]), ech = [];
    for (let i = 0; i + 1 < pts.length; i++) for (let x = 0; x <= 30; x++) ech.push([pts[i][0] + (pts[i + 1][0] - pts[i][0]) * x / 30, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * x / 30]);
    return Math.max(...ech.filter(q => q[1] > s && q[1] < n).map(q => q[0]));
  }),
  heures: [M.programme({depart: marin.depart, debut: marin.debut, fin: marin.fin, bateau: cata}).embarquement,
           M.programme({depart: marin.depart, debut: marin.debut, fin: marin.fin, bateau: cata, loue: false}).embarquement],
  nuitsDecimales: M.programme({depart: marin.depart, nuits: 2.5, mois: 2, bateau: cata}).erreur || '',
  // Sans destination : les pays de chaque durée, de 3 à 14 nuits, au départ de la marina du Marin et de Nelson's Dockyard.
  portees: ['Le Marin, port de plaisance', 'Nelson’s Dockyard'].map(b => Array.from({length: 12}, (_, x) => M.programme({depart: k(b),
    debut: '2027-02-06', fin: new Date(Date.UTC(2027, 1, 9 + x)).toISOString().slice(0, 10), heureDepart: '17:00', bateau: cata}).pays.map(p => p.p))),
  // La Dominique depuis la marina du Marin, quatorze nuits.
  dominique: leger(M.programme({...soir, visiter: ['DM']})),
  // Autour de Saint-Martin, où les pays se touchent : Saint-Barth en dix nuits, Saint-Barth et Anguilla en quatorze.
  allersRetours: [M.programme({depart: k('Simpson Bay Marina'), debut: '2027-02-06', fin: '2027-02-16', heureDepart: '17:00', bateau: cata, visiter: ['BL']}).escales,
    M.programme({depart: k('Marina Fort Louis'), debut: '2027-02-06', fin: '2027-02-20', heureDepart: '17:00', bateau: cata, visiter: ['BL', 'AI']}).escales],
  // Los Roques depuis la marina du Marin, 380 milles sans escale : sept nuits par étapes de jour, puis quinze nuits avec un
  // skipper professionnel et la navigation de nuit ; Bonaire, dont la route passe au large du Venezuela ; un équipage junior
  // qui demande Sainte-Lucie.
  roques: [{fin: '2027-02-13'}, {fin: '2027-02-21', skipper: true, nuit: 'utile'}].map(plus => leger(M.programme({...soir, visiter: ['VE/archipel:Los Roques'], ...plus}))),
  roquesBarre: leger(M.programme({...soir, visiter: ['VE/archipel:Los Roques'], fin: '2027-02-13', barre: 'cotier'})),
  bonaire: leger(M.programme({...soir, fin: '2027-02-27', visiter: ['BQ/ile:Bonaire'], skipper: true, nuit: 'utile'})),
  juniorLucie: M.programme({...soir, fin: '2027-02-13', visiter: ['LC'], niveau: 'junior'}).souhaits,
  // « Passer à N nuits » tient parole : la demande relancée avec les nuits de la piste atteint la destination (les Grenadines
  // en quatre nuits depuis la marina du Marin ; le compte sur le papier, seul, s'y trompait).
  relance: (d => { const s = M.programme(d).souhaits[0], fin = new Date(Date.parse(d.debut) + s.piste.nuits * 86400000).toISOString().slice(0, 10);
    return {piste: s.piste, atteint: M.programme({...d, fin}).souhaits[0].atteint}; })({...soir, fin: '2027-02-10'}),
  // Entrer dans un pays : au port d'entrée. Nuit imposée (comme « Changer d'escale ») dans l'anse d'à côté ou à un bureau de sortie.
  entrees: {
    cumberland: M.programme({...marin, depart: k('4.06/Malgretoute'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '06:30', imposes: {0: k('Cumberland Bay')}}).erreur || '',
    ashton: M.programme({...marin, depart: k('Tyrrel Bay'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '08:00', imposes: {0: D.lieux.find(l => l.n === 'Ashton Harbour').k}}).erreur || '',
    prickly: M.programme({...marin, depart: k('Clifton Harbour'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '07:00', imposes: {0: k('Prickly Bay et chantiers')}}).erreur || '',
    clifton: M.programme({...marin, depart: k('Tyrrel Bay'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '08:00', imposes: {0: k('Clifton Harbour')}}).erreur || '',
  },
  // D129 : un port de commerce fermé aux plaisanciers reste un port d'entrée ou un repère, jamais une nuit, même imposé ; la marina d'à côté, si.
  commerce: (b => ({basseTerre: b && M.programme({...marin, depart: k('Pain de Sucre'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '08:00',
                                               imposes: {0: b.k}}).erreur || '',
    riviereSens: leger(M.programme({...marin, depart: k('Pain de Sucre'), debut: '2027-02-08', fin: '2027-02-15', heureDepart: '08:00',
                                    imposes: {0: k('Rivière-Sens')}}))}))(D.lieux.find(l => l.cm && l.n === 'Port de Basse-Terre')),
  libelles: (lib => ({
    saisies: ['Grenadines', '  grenadines ', 'grenadines (grenade)', 'sainte lucie', 'Grenade', 'mayreau', 'nulle part', 'Saint-Vincent-et-les-Grenadines'].map(s => I.trouver(s, lib.table, lib.poids)),
    noms: ['VC/archipel:Grenadines', 'GD/archipel:Grenadines', 'GD', 'GD/ile:Grenade', 'AI', 'AI/ile:Anguilla'].map(z => lib.noms[z]),
    paysVC: Object.values(lib.table).indexOf('VC') >= 0,
    uniques: Object.keys(lib.table).length === new Set(Object.values(lib.table)).size,
    poids: [lib.poids['VC/archipel:Grenadines'], lib.poids['GD/archipel:Grenadines'], lib.poids['GD'], lib.poids['GD/ile:Grenade']],
  }))(I.libelles(D)),
}));
"""


@unittest.skipUnless(shutil.which("node"), "node absent")
class Itineraire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.D, cls.F = itineraire_donnees.construire(donnees.charger())
        cls.lieux = {e["k"]: e for e in cls.D["lieux"]}
        cls.monde = [i for b, idees in page_itineraire.IDEES.items() if b != "antilles" for i in idees]
        entree = json.dumps([cls.D, (ICI.parent / "assets/itineraire.js").read_text(encoding="utf-8"), cls.monde])
        cls.R = json.loads(subprocess.run(["node", "-e", HARNAIS], input=entree, capture_output=True, text=True, check=True).stdout)

    def territoire(self, cle):
        pays = self.lieux[cle]["p"]
        return self.D["formalites"].get(pays, {}).get("t", pays)

    def navigations(self, programme):
        return [f for f in programme["jours"] if f["type"] == "navigation"]

    # --- données ---
    def test_donnees(self):
        d = self.D
        self.assertGreater(len(d["lieux"]), 700)
        self.assertEqual(len(d["aretes"][0]), 4)  # deux nœuds, part exposée, part déventée
        arlet = next(e for e in d["lieux"] if "Grande Anse d’Arlet" in e["k"])
        self.assertEqual((arlet["nuit"], arlet["t"], arlet["p"]), ("jour", "m", "MQ"))
        self.assertIn("famille", arlet["ex"])
        self.assertEqual({k for c in list(d["clearance"].values()) + list(d["formalites"].values()) for k in c} & {"source", "verifie_le"}, set())
        # D099 : les liens des formulaires en ligne sont des boutons pour le marin, pas une provenance
        self.assertEqual({k for f in d["formulaires"] for k in f} & {"source", "verifie_le"}, set())
        marigot = d["clearance"]["caraibes-gps/3.05/Baie de Marigot"]  # au mouillage : le port de commerce, pas Fort Louis (14/12)
        self.assertEqual(marigot["b"], "marigot-galisbay")
        self.assertTrue([f for f in d["formulaires"] if f["p"] == "MF" and f["b"] == marigot["b"]])  # sa clairance en ligne
        self.assertEqual(d["clearance"]["caraibes-gps/3.05/Marina Fort Louis"]["b"], "marigot-fort-louis")
        for nom, contenu in (("moteur", {k: v for k, v in d.items() if k != "formulaires"}), ("fiches", self.F)):
            public = json.dumps(contenu, ensure_ascii=False, separators=(",", ":"))
            self.assertFalse("https://" in public or "verifie_le" in public, nom)  # ni provenance ni date de vérification (CLAUDE.md §5 et §8)
            # D147 : un programme de référence n'est jamais nommé sur le site ; l'identifiant de sa ligne porte le nom de l'opérateur
            self.assertEqual([r["id"] for r in passages._lire("croisieres-reference.csv") if r["id"] in public], [], nom)
            self.assertLess(len(gzip.compress(public.encode("utf-8"))) / 1024, 470, nom)  # ce que le réseau transporte (30/12 D149 : graphes recalculés, +301 escales de Méditerranée reliées par la mer, 464 Ko ; 22/12 : +664 événements hors Antilles D134 et 75 mouillages de Croatie et d’Occitanie, 417 Ko ; 19/12 : +224 escales de Méditerranée orientale, 398 Ko ; +232 escales de la côte atlantique française, 391 Ko ; D116 : cinq bassins, 180 Ko aux Antilles seules ; D122 : +585 escales du monde dans le graphe, 357 Ko ; +68 escales de la Manche, 367 Ko)
        # Une étape existe sur le site (fondateur, 25/11/2026) : ni repère ni chantier sans fiche, donc ni Young Island ni Tobago Cays pour l'instant.
        self.assertEqual([e["k"] for e in d["lieux"] if not e.get("u") or e.get("rep") or e["t"] == "r"], [])
        self.assertFalse([e["n"] for e in d["lieux"] if e["n"].startswith("Young Island")])  # repère sans page (exemple du fondateur)

    # --- soleil et vitesses ---
    def test_reperes_de_carte(self):
        # D112 : chaque escale porte son repère (`r`), les images de ceux présents voyagent avec les données (avec et sans rose)
        import reperes
        cles = {e["r"] for e in self.D["lieux"]}
        self.assertTrue(cles <= set(reperes.CLES), cles)
        self.assertEqual({c for c in cles if reperes.FAMILLE[c] == "mouillage"} - {e["r"] for e in self.D["lieux"] if e["t"] == "m"}, set())
        self.assertEqual(set(self.D["reperes"]), {c + v for c in cles for v in ("", "-s")})
        self.assertTrue(all(s.startswith('<svg xmlns="http://www.w3.org/2000/svg"') and 'width="80"' in s for s in self.D["reperes"].values()))

    def test_soleil(self):
        lever, coucher, juin = self.R["soleil"]
        self.assertIn(lever, ("06:32", "06:33", "06:34"))
        self.assertIn(coucher, ("17:52", "17:53", "17:54", "17:55"))  # 17 h 54 en moyenne de janvier à Fort-de-France
        self.assertIn(juin, ("18:33", "18:34", "18:35", "18:36"))

    def test_vitesses_de_plan(self):
        cata, mono10, mono16, vedette, regle = self.R["vitesses"]
        self.assertEqual(cata, {"voile": 5.5, "moteur": 6.5})
        self.assertEqual(mono10, {"voile": 5, "moteur": 5.5})
        self.assertEqual(mono16, {"voile": 6.5, "moteur": 7})
        self.assertEqual(vedette, {"voile": 0, "moteur": 22})
        self.assertEqual(regle, {"voile": 7, "moteur": 8})  # l'équipage règle ses vitesses

    # --- durée d'une étape ---
    def test_etape_dans_un_canal(self):
        e = self.R["rodney"]
        self.assertAlmostEqual(e["nm"], 24.8, delta=1.5)
        self.assertTrue(4.5 <= e["heures"] <= 5.5, e)  # 6,5 nœuds dans le canal, marge de 15 % : 4 à 5 h chez les loueurs
        self.assertEqual(e["allure"], "travers")
        self.assertGreater(e["expose"], 0.6)
        self.assertTrue(60 <= e["vent"]["dir"] <= 100 and 12 <= e["vent"]["force"] <= 18)
        self.assertAlmostEqual(self.R["retourRodney"]["nm"], e["nm"], places=1)
        self.assertEqual(e["heures"] * 4 % 1, 0)  # arrondie au quart d'heure

    def test_reglages_et_bateaux(self):
        self.assertLess(self.R["rodneySansMarge"]["heures"], self.R["rodney"]["heures"])
        self.assertGreater(self.R["rodneyMono"]["heures"], self.R["rodney"]["heures"])  # un monocoque de 10 m va moins vite
        self.assertLess(self.R["rodneyVedette"]["heures"], 3.5)
        self.assertGreater(self.R["rodneyVedette"]["heures"], 24.8 / 22)  # ralentie par la mer du large

    def test_le_sens_du_vent_compte(self):
        au_vent, sous_le_vent, voile = self.R["auVent"], self.R["sousLeVent"], self.R["auVentVoile"]
        self.assertGreater(au_vent["heures"], sous_le_vent["heures"])  # même distance, pas la même durée
        self.assertGreater(au_vent["moteur"], 0.8)  # face à l'alizé, la voile avance à moins de 4 nœuds vers le but : au moteur
        self.assertEqual(voile["allure"], "louvoyage")  # réglage « toujours à la voile »
        self.assertAlmostEqual(voile["parcouru"] / voile["nm"], 1.7, delta=0.15)  # un catamaran tire des bords à 1,7 fois la distance
        self.assertGreater(voile["heures"], 12)

    def test_devent_et_mer_plate(self):
        devent, grenadines = self.R["devent"], self.R["grenadines"]
        self.assertGreater(devent["devente"], 0.7)  # la côte sous le vent de la Martinique
        self.assertEqual(devent["allure"], "moteur")
        self.assertLess(grenadines["devente"], 0.2)  # entre des îles basses : la mer est cassée, le vent passe
        self.assertLess(grenadines["moteur"], 0.3)

    # --- programme ---
    def test_programme_de_7_nuits(self):
        p = self.R["p7"]
        self.assertNotIn("erreur", p)
        self.assertEqual(self.R["p7bis"], p)  # mêmes données, même demande : même programme
        self.assertEqual([f["date"] for f in p["jours"]], [f"2027-02-{j:02d}" for j in range(6, 14)])
        self.assertEqual(len(p["escales"]), 7)
        premiere = p["jours"][0]
        self.assertEqual(premiere["departLocal"], "11:00")
        self.assertLessEqual(premiere["etape"]["heures"], 3)
        for f in self.navigations(p):
            self.assertLessEqual(f["arrivee"], f["limite"], f["vers"])
            self.assertIn(round((f["coucher"] - f["limite"]) / 60000), (60, 90), f["vers"])  # au mouillage avant la nuit
            self.assertLessEqual(f["etape"]["nm"], 60)  # équipage confirmé : jusqu'aux traversées de jour entre deux îles
            self.assertGreaterEqual(f["departLocal"], "07:00")
        for cle in p["escales"]:
            self.assertNotEqual(self.lieux[cle].get("nuit"), "jour", cle)
            self.assertNotEqual(self.lieux[cle].get("st"), "interdit", cle)
        fin = p["jours"][-1]
        self.assertEqual((fin["type"], fin["vers"]), ("retour", p["jours"][0]["de"]))
        self.assertLessEqual(fin["arriveeLocal"], "10:00")
        self.assertLessEqual(fin["etape"]["heures"], 2)
        self.assertTrue(50 <= p["total"]["nm"] <= 160, p["total"])
        self.assertEqual(len(p["variantes"]), 2)
        for variante in p["variantes"]:
            self.assertGreaterEqual(len(set(variante) - set(p["escales"])), 2)

    def test_autres_escales_possibles(self):
        choisie = next(f["nuit"] for f in self.R["p7"]["jours"] if f["j"] == 2)
        autres = self.R["alternatives"]
        self.assertEqual(len(autres), 3)
        self.assertNotIn(choisie, [a["lieu"] for a in autres])
        for a in autres:
            self.assertLessEqual(a["arrivee"], a["limite"])

    def test_equipage_junior_en_famille(self):
        p = self.R["junior"]
        self.assertNotIn("erreur", p)
        self.assertEqual((p["rythme"], p["niveau"]), ("detente", 1))
        for f in self.navigations(p):
            self.assertLessEqual(f["etape"]["nm"], 20)
            self.assertLessEqual(f["etape"]["heures"], 4)
            self.assertEqual(round((f["coucher"] - f["limite"]) / 60000), 90)
        for cle in p["escales"][:-1]:
            e = self.lieux[cle]
            self.assertGreater(e.get("cr", {}).get("approche", 10), 3, cle)  # D067 : ni délicate ni technique ; le roulis n'écarte pas
            self.assertNotIn("famille", e.get("ex", {}), cle)
        self.assertGreaterEqual(sum(f["type"] == "repos" for f in p["jours"]), 1)

    def test_formalites_au_changement_de_territoire(self):
        p = self.R["rodneyJ1"]
        self.assertNotIn("erreur", p)
        j1 = p["jours"][0]
        self.assertEqual([(f["type"], f["quand"]) for f in j1["formalites"]], [("sortie", "avant"), ("entree", "arrivee")])
        self.assertEqual(j1["formalites"][1]["bureau"], "Rodney Bay, marina")
        self.assertEqual(j1["formalites"][1]["duree"], 90)
        for programme in (p, self.R["allerExpert"], self.R["p7"], self.R["grenade"]):
            for f in programme["jours"]:
                if f.get("etape") and self.territoire(f["de"]) != self.territoire(f["vers"]):
                    types = {x["type"]: x for x in f["formalites"]}
                    self.assertIn("entree", types, f["vers"])
                    self.assertIn(f["vers"], self.D["clearance"], f["vers"])  # on entre par un bureau de clearance
                    self.assertNotEqual(self.D["clearance"][f["vers"]].get("en"), 0, f["vers"])  # un port d'entrée, pas l'anse d'à côté
                    sortie = types.get("sortie")
                    self.assertTrue(sortie, f["de"])  # aucun de ces pays ne dispense de la sortie
                    # À l'entrée (court séjour), au bureau de l'escale, ou la veille à un bureau avant une dernière nuit au mouillage.
                    self.assertTrue(sortie["quand"] == "groupee" or (sortie["lieu"] if sortie["quand"] == "faite" else f["de"]) in self.D["clearance"], f["de"])
        # De Sainte-Lucie, on rentre en Martinique par un point de clearance : l'anse voisine du bourg des Anses-d'Arlet,
        # d'où l'on va au bureau en annexe (moins de 1,5 mille) ; pas par une anse plus lointaine. Le bourg lui-même est fermé
        # au mouillage (ZMO, arrêté 2026.00033, jusqu'au 31/12/2026 au moins) : y passer la nuit est refusé.
        self.assertIn("erreur", self.R["arletBourg"])
        for programme in (self.R["petiteAnse"],):
            entree = programme["jours"][0]["formalites"][-1]
            self.assertEqual((entree["type"], entree["bureau"]), ("entree", "Les Anses-d'Arlet, Cyberbase"))
            self.assertIn(entree["quand"], ("arrivee", "lendemain"))  # 16 h 30 par le nord de Sainte-Lucie : le bureau a pu fermer
        voisine = next(e for e in self.D["lieux"] if "Petite Anse d’Arlet" in e["k"])
        self.assertTrue(0 < self.D["clearance"][voisine["k"]]["a"] <= 1.5)
        self.assertIn("erreur", self.R["anseNoire"])

    def test_pas_de_nuit_dans_un_port_de_commerce(self):
        commerce = {k for k, e in self.lieux.items() if e.get("cm")}
        visiteurs = itineraire_donnees.ports_commerce()
        self.assertEqual(commerce, {k for k, v in visiteurs.items() if v == "non"} & set(self.lieux))
        grand_bourg = next(k for k in self.lieux if "Grand-Bourg : bassin plaisance" in k)  # commerce, mais visiteurs sur réservation
        self.assertEqual(visiteurs[grand_bourg], "reservation")
        self.assertNotIn(grand_bourg, commerce)
        self.assertIn("Port de Basse-Terre", {self.lieux[k]["n"] for k in commerce})
        self.assertTrue(self.R["commerce"]["basseTerre"])  # imposé à côté de la route : refusé
        rs = self.R["commerce"]["riviereSens"]  # la marina voisine : acceptée
        self.assertNotIn("erreur", rs)
        self.assertIn("Rivière-Sens", rs["jours"][0]["nuit"])
        for nom, p in self.R.items():  # aucun programme du harnais ne dort dans un port de commerce, hors départ et retour choisis
            for q in p if isinstance(p, list) else [p]:
                nav = [f for f in (q.get("jours", []) if isinstance(q, dict) else []) if f.get("de")]
                libres = {nav[0]["de"], nav[-1]["vers"]} if nav else set()
                for f in q["jours"] if nav else []:
                    if f.get("nuit") not in libres:
                        self.assertNotIn(f.get("nuit"), commerce, nom)

    def test_entree_par_un_port_d_entree(self):
        # Hors des îles françaises, on va droit au port d'entrée : la baie du bureau, pas l'anse voisine ni l'autre versant.
        c = {self.lieux[k]["n"]: v for k, v in self.D["clearance"].items()}
        for nom in ("Cumberland Bay", "Ashton Harbour", "Mount Hartman Bay", "True Blue Bay", "Friendship Bay, sud", "Carlisle Bay",
                    "L’Esterre Bay / Paradise Beach / Lauriston Point", "Prickly Bay"):  # renommé le 23/12 (corrections.json)
            self.assertEqual(c[nom].get("en"), 0, nom)  # la sortie s'y fait en voisin, pas l'entrée ; Prickly Bay : bureau de sortie
        for nom in ("Point Bay / côté nord d’Admiralty Bay", "Princess Margaret Bay / Tony Gibbons Beach", "Lower Bay", "Malgretoute", "Rodney Bay",
                    "Falmouth Harbour", "Simpson Bay", "Petite Anse d’Arlet", "Fort-de-France, baie des Flamands / Fort Saint-Louis"):
            self.assertNotIn("en", c[nom], nom)  # même baie, bureau à pied, ou île française (déclaration en ligne)
        directs = {p for p, r in passages.formalites().items() if r["entree_directe"] == "oui"}
        aussi = {cle for b in passages.clearance() for cle in b["aussi"]}
        for cle, b in self.D["clearance"].items():
            if self.lieux[cle]["p"] in directs and b.get("a", 0) > 0.75 and cle not in aussi:
                self.assertEqual(b.get("en"), 0, cle)
        e = self.R["entrees"]
        for refuse in ("cumberland", "ashton", "prickly"):
            self.assertTrue(e[refuse], refuse)  # aucun programme n'entre par là, même imposé
        self.assertEqual(e["clifton"], "")  # Clifton est un port d'entrée
        entree = next(x for f in self.R["g14"]["jours"] for x in f.get("formalites", []) if x["type"] == "entree" and self.lieux[x["lieu"]]["p"] == "VC")
        self.assertEqual(entree["bureau"], "Port Elizabeth, Bequia")  # les Grenadines s'ouvrent par Admiralty Bay

    def test_routes_sous_le_vent(self):
        # Aux Antilles on longe les îles sous le vent (à l'ouest), sauf pour aller sur leur côte au vent (fondateur, 25/11/2026).
        baliceaux, kingstown, grenade, francois = self.R["routesAbritees"]
        self.assertLess(baliceaux, -61.16)  # Baliceaux → Malgretoute : à l'ouest de Saint-Vincent
        self.assertLess(kingstown, -61.16)
        self.assertLess(grenade, -61.62)  # Mount Hartman → Carriacou : à l'ouest de la Grenade
        self.assertGreater(francois, -60.95)  # Le François est sur la côte au vent : la route y va, par l'est

    def test_ponts_a_horaires(self):
        p = self.R["simpson"]
        self.assertNotIn("erreur", p)
        self.assertEqual(p["jours"][0]["type"], "attente")  # départ à 11 h : le pont de 10 h 30 est passé, celui de 16 h est trop tard
        sortie = next(f for f in p["jours"] if f.get("ponts"))
        self.assertEqual(sortie["ponts"][0]["nom"], "Simpson Bay Bridge")
        self.assertIn(sortie["departLocal"], ("08:30", "10:30", "16:00"))
        # Bateau à rendre à 10 h : l'ouverture de 9 h 30 ne laisse pas l'heure de marge, le programme rentre la veille.
        self.assertEqual(p["jours"][-1]["type"], "arrivee")
        retour = p["jours"][-2]
        self.assertEqual(retour["ponts"][-1]["sens"], "entree")
        self.assertIn(retour["arriveeLocal"], ("09:45", "11:45", "14:15", "17:15"))  # une ouverture d'entrée, plus un quart d'heure
        self.assertIn("escales_peu_documentees", p["alertes"])

    def test_nuit_en_mer(self):
        p = self.R["nuit"]
        self.assertNotIn("erreur", p)
        mers = [(x, f) for x, f in enumerate(p["jours"]) if f["type"] == "nuit_en_mer"]
        self.assertEqual(len(mers), 1)
        x, f = mers[0]
        self.assertTrue(60 <= f["etape"]["nm"] <= 130, f["etape"])
        self.assertTrue("15:00" <= f["departLocal"] <= "17:00" and "06:30" <= f["arriveeLocal"] <= "12:00", f)
        self.assertEqual((p["jours"][x + 1]["type"], p["jours"][x + 1]["nuit"]), ("repos", f["vers"]))  # une journée de repos à l'arrivée
        self.assertEqual(p["niveau"], 3)
        # La case « J'autorise la navigation de nuit » suffit, bateau loué compris (fondateur, 27/11/2026), sauf à un équipage amateur.
        self.assertEqual([f for f in self.R["nuitJunior"]["jours"] if f["type"] == "nuit_en_mer"], [])
        self.assertEqual(len([f for f in self.R["nuitConfirme"]["jours"] if f["type"] == "nuit_en_mer"]), 1)

    def test_retours_du_27_11(self):
        """Fondateur, 27/11/2026 : « entre Bas-du-Fort et Saint-Martin en 10 jours, il me dit que ce n'est pas possible ». Marina
        Royale est derrière le pont de Sandy Ground : la page le dit et propose le port voisin, au lieu d'« étapes trop longues ».
        En aller simple vers un port à plus d'une journée, le lendemain de l'embarquement fait route (8 nuits au lieu de 9). Un
        bateau à moteur rapide fait ses étapes à sa vitesse : quatre nuits suffisent."""
        self.assertIn("pont de Sandy Ground", self.R["royale"])
        self.assertIn("Marina Fort Louis", self.R["royale"])
        p = self.R["versSxm"]
        self.assertNotIn("erreur", p)
        self.assertEqual(p["jours"][1]["type"], "navigation")  # pas de journée à quai après l'embarquement
        self.assertTrue(p["escales"][-1].endswith("Marina Fort Louis"), p["escales"])
        # Retour vers le sud en dix nuits : rien de jour (quatre pays, entrée et sortie aux heures des bureaux) ; la page propose
        # la navigation de nuit, essayée pour de bon (une nuit en mer de Nevis à la Guadeloupe).
        self.assertEqual(self.R["pisteSxm"], {"nuits": 10, "nuit": True})
        # Calage sur les exemples du fondateur (12knots, GlobeSailor) : les Tobago Cays dès dix nuits depuis Le Marin.
        self.assertTrue(any("Petit Bateau" in c or "Petit Rameau" in c for c in self.R["g10"]), self.R["g10"])
        v = self.R["vedetteSxm"]
        self.assertNotIn("erreur", v)
        self.assertTrue(any(f.get("etape") and f["etape"]["nm"] > 60 for f in v["jours"]), v["jours"])  # au-delà des 60 milles d'un voilier

    def test_styles_et_mouillages_difficiles(self):
        """Fondateur, 27/11/2026 (D071) : quatre styles qui portent chacun un rythme (farniente 8 à 18 milles par jour, cap 25 à 50),
        et une case qui écarte les mouillages difficiles d'accès (approche délicate ou technique, souvent rouleur, débarquement
        difficile)."""
        farniente, equilibre, cap = self.R["styles"]
        self.assertLess(farniente, equilibre)
        self.assertLess(equilibre, cap)
        for cle in self.R["sansDifficiles"]:
            cr = self.lieux[cle].get("cr", {})
            if self.lieux[cle]["t"] == "m":
                self.assertFalse(cr.get("approche", 10) <= 3 or cr.get("roulis", 10) <= 3 or cr.get("debarquement", 10) <= 3, (cle, cr))

    def test_evenements_aux_dates(self):
        """Fondateur, 27/11/2026 (D074) : une escale où se tient un événement la nuit qu'on y passe gagne des points."""
        carnaval = next(e for e in self.D["ev"] if e["i"].startswith("mq/carnaval-de-fort-de-france"))
        self.assertEqual(carnaval["p"], ["2027-02-06", "2027-02-10"])
        x = self.D["ev"].index(carnaval)
        self.assertTrue(any(x in self.lieux[c].get("ev", []) for c in self.R["carnaval"]), self.R["carnaval"])

    def test_grenade_et_carriacou(self):
        p = self.R["grenade"]
        self.assertNotIn("erreur", p)
        self.assertEqual(p["niveau"], 3)  # zone de niveau 3 chez les loueurs
        self.assertTrue(any("Carriacou" in self.lieux[cle]["z"] for cle in p["escales"]), p["escales"])  # une nuit à Carriacou
        self.assertTrue(80 <= p["total"]["nm"] <= 150, p["total"])  # 104 milles dans le programme type d'un loueur

    def test_aller_simple(self):
        self.assertIn("hors de portée", self.R["allerJunior"]["erreur"])  # Sainte-Lucie → Saint-Vincent : plus de 20 milles
        for p in (self.R["allerConfirme"], self.R["allerExpert"]):
            self.assertNotIn("erreur", p)
            self.assertIn("Port Louis Marina", p["jours"][-1]["vers"])
            self.assertEqual([x["p"] for x in p["pays"]], ["LC", "VC", "GD"])  # Sainte-Luce archivée (27/11) : 1re nuit à Rodney Bay
            self.assertTrue(150 <= p["total"]["nm"] <= 230, p["total"])

    def test_destinations_souhaitees(self):
        self.assertEqual(self.D["zones"]["LC"], "Sainte-Lucie")
        self.assertEqual(self.D["zones"]["VC/archipel:Grenadines/ile:Bequia"], "Bequia")
        proche = self.R["voeuProche"]
        souhait = proche["souhaits"][0]
        self.assertEqual((souhait["cle"], souhait["atteint"], souhait["nuitsMin"], len(proche["souhaits"])), ("LC", True, 2, 1))
        self.assertGreaterEqual(souhait["nuits"], 3)  # on y reste : pas une nuit pour dire qu'on y est allé
        self.assertIn("LC", [self.lieux[cle]["p"] for cle in proche["escales"]])  # des nuits à Sainte-Lucie, pas un passage
        self.assertNotIn("souhait_non_atteint", proche["alertes"])
        loin = self.R["voeuLoin"]  # Grenade en 7 nuits depuis Le Marin : le programme sort quand même, et le dit
        self.assertNotIn("erreur", loin)
        self.assertEqual(loin["souhaits"][1], {"cle": "nulle part", "atteint": False, "inconnu": True})
        grenade = loin["souhaits"][0]
        self.assertEqual((grenade["cle"], grenade["atteint"], grenade["nuits"]), ("GD", False, 0))
        self.assertGreater(grenade["nuitsMin"], 7)  # il faudrait plus de nuits : le programme dit combien
        self.assertIn("souhait_non_atteint", loin["alertes"])

    def test_grenadines_a_portee_de_jour(self):
        # À 6,5 nœuds dans les canaux, Bequia se rejoint de jour depuis Le Marin en 14 nuits, retour compris.
        p = self.R["voeuBequia"]
        self.assertEqual((p["souhaits"][0]["cle"], p["souhaits"][0]["atteint"]), ("VC/archipel:Grenadines/ile:Bequia", True))
        self.assertIn("Cul-de-Sac du Marin", p["jours"][-1]["vers"])
        self.assertEqual([f for f in p["jours"] if f["type"] == "nuit_en_mer"], [])
        self.assertTrue(8 <= self.R["wallilabou"]["heures"] <= 9, self.R["wallilabou"])  # Saint-Vincent → Pitons, 38 milles au près
        lent = self.R["voeuBequiaLent"]  # un bateau réglé plus lent n'y arrive plus : le programme le dit
        self.assertEqual(lent["souhaits"][0]["atteint"], False)
        self.assertEqual(lent["vitesses"], {"voile": 4, "moteur": 4.5})

    def test_libelles_des_destinations(self):
        # « Grenadines » saisi seul : celles de Saint-Vincent, pas celles de la Grenade (le tour de Martinique du fondateur, D049).
        l = self.R["libelles"]
        self.assertEqual(l["saisies"], ["VC/archipel:Grenadines", "VC/archipel:Grenadines", "GD/archipel:Grenadines", "LC", "GD", "VC/archipel:Grenadines/ile:Mayreau", None, "VC/archipel:Grenadines"])
        self.assertEqual(l["noms"][:2], ["Grenadines (Saint-Vincent-et-les-Grenadines)", "Grenadines (Grenade)"])
        self.assertEqual(l["noms"][2:4], ["Grenade (pays)", "Grenade (île)"])  # le pays compte Carriacou, l'île non
        self.assertEqual(l["noms"][4:], ["Anguilla (pays)", "Anguilla (île)"])  # D084 : le pays compte Prickly Pear et Sandy Island, l'île non
        # D090 : « Saint-Vincent-et-les-Grenadines », ce sont les Grenadines ; le pays n'est pas proposé à part dans la liste.
        self.assertFalse(l["paysVC"])
        self.assertTrue(l["uniques"])  # un libellé, une zone
        self.assertGreater(l["poids"][0], l["poids"][1])
        self.assertGreater(l["poids"][2], l["poids"][3])

    def test_embarquement_du_soir(self):
        """Bateau loué, équipage à bord à 17 h : nuit au port, mise en main le lendemain matin, premier appareillage à 10 h."""
        p = self.R["g14"]
        j0, j1 = p["jours"][0], p["jours"][1]
        self.assertEqual((j0["type"], j0.get("embarquement"), j0["nuit"]), ("attente", True, j0["de"]))
        self.assertEqual(j1["departLocal"], "10:00")
        self.assertEqual(p["embarquement"], {"heure": "17:00", "soir": True, "retour": "10:00"})
        libre = self.R["p7"]  # départ à 11 h : on navigue dès le premier jour
        self.assertEqual((libre["embarquement"]["soir"], libre["jours"][0]["type"]), (False, "navigation"))

    def test_croisieres_de_reference_skipper_pro(self):
        """D147 : avec un skipper professionnel, le programme suit la croisière de référence de même durée à deux nuits près.
        Sept nuits : appareillage le soir de l'embarquement, nuit en mer vers Bequia, Mayreau ou Tobago Cays, Saint-Vincent,
        Soufrière, dernière nuit à Sainte-Anne. Dix nuits : la même trame, plus de séjours. Entre plusieurs programmes de la même
        durée, le moteur suit le plus représentatif (celui dont les nuits se retrouvent le plus chez les autres, au même rang),
        pas celui qui nomme le plus d'escales : avec la table à vingt programmes il suivait le seul des sept qui dort à quai le
        premier soir, et n'en gardait que 3 nuits sur 7 (30/12/2026)."""
        baies = lambda p: [self.lieux[c]["n"] for c in p["escales"]]
        refs = {r["id"]: r for r in self.D["refs"]}
        communes = lambda r, pairs: sum(1 for o in pairs if o is not r for a, b in zip(r["e"], o["e"]) if a and a == b)
        for cle, nuits in (("pro7", 7), ("pro10", 10)):
            p = self.R[cle]
            ref, pairs = refs[p["reference"]["id"]], [r for r in self.D["refs"] if r["sk"] and r["n"] == nuits]
            self.assertIn(ref, pairs, ref)   # un programme avec skipper, de la même durée que la demande
            self.assertEqual(communes(ref, pairs), max(communes(r, pairs) for r in pairs), ref)   # le plus représentatif
            self.assertGreaterEqual(p["reference"]["suivies"], nuits - 2 - ref["e"].count(None), p["reference"])   # une nuit « ? » ne se suit pas
            self.assertLessEqual(len(p["reference"]["ecarts"]), 2, p["reference"])
            for e in p["reference"]["ecarts"]:
                self.assertIn(e["code"], ("nuit", "inconnue", "ferme", "jour", "heures", "houle", "evenement", "choix"), e)
            self.assertEqual(p["jours"][0]["type"], "nuit_en_mer", p["jours"][0])   # on appareille le soir même, de nuit
            self.assertTrue(p["jours"][0]["departLocal"] >= "17:30", p["jours"][0])
            self.assertTrue(any("ile:Bequia" in self.lieux[c]["z"] for c in p["escales"]), baies(p))   # Bequia au matin, quel que soit le mouillage de l'île
            self.assertTrue(any("Sainte-Anne" in n for n in baies(p)[-1:]), baies(p))   # dernière nuit à Sainte-Anne, bateau rendu au Marin
            self.assertNotIn("souhait_effleure", p["alertes"])
        self.assertTrue(any("Petit Bateau" in n or "Petit Rameau" in n for n in baies(self.R["pro7"])), baies(self.R["pro7"]))   # Tobago Cays
        # L'entrée en Martinique se vise au port de retour le matin de la restitution (déclaration en ligne) : pas de « lendemain » bloquant.
        entrees = [fo for fo in self.R["pro7"]["formalites"] if fo["type"] == "entree" and self.lieux[fo["lieu"]]["p"] == "MQ"]
        self.assertEqual([fo["quand"] for fo in entrees], ["retour"], entrees)
        # Sans skipper, pas de nuit en mer le premier soir et pas de référence « pro » : la famille dort au port.
        d = self.R["debutant7"]
        self.assertEqual(d["jours"][0]["type"], "attente", d["jours"][0])
        self.assertTrue(d["reference"] is None or not refs[d["reference"]["id"]]["sk"], d["reference"])

    def test_piste_de_nuit_avec_la_reponse_du_skipper(self):
        """D147 : « l'un de nous » (barre = cotier) laisse au moteur ses pistes. La réponse était réappliquée à chaque essai
        dérivé (navigation de nuit, skipper professionnel) et l'effaçait : Los Roques restait « hors de portée » sans le geste
        « Autoriser la navigation de nuit ». Elle vaut la demande d'avant, sans skipper ni nuit : même piste."""
        avant, barre = self.R["roques"][0]["souhaits"][0], self.R["roquesBarre"]["souhaits"][0]
        self.assertFalse(barre["atteint"])
        self.assertTrue(barre["piste"] and barre["piste"]["nuit"], barre)
        self.assertEqual((barre["piste"]["nuits"], barre["piste"]["niveau"]), (avant["piste"]["nuits"], avant["piste"]["niveau"]))

    def test_grenadines_depuis_le_marin(self):
        """Calage sur vingt programmes publics de loueurs, de croisiéristes et de journaux de bord (relevé du 25/11/2026) :
        Bequia en deux ou trois jours de mer par Sainte-Lucie, la traversée de 54 milles au lever du soleil, six à huit nuits
        aux Grenadines sur quatorze en ne naviguant que de jour, 250 à 305 milles en tout."""
        p = self.R["g14"]
        souhait = p["souhaits"][0]
        self.assertTrue(souhait["atteint"])
        self.assertTrue(6 <= souhait["nuits"] <= 10, souhait)
        self.assertTrue(240 <= p["total"]["nm"] <= 310, p["total"])
        self.assertEqual([x["p"] for x in p["pays"]], ["MQ", "LC", "VC", "LC", "MQ"])  # par Sainte-Lucie, à l'aller comme au retour
        zones = {self.lieux[cle]["z"] for cle in p["escales"]}
        self.assertGreaterEqual(len({z for z in zones if z.startswith("VC/archipel:")}), 4)  # le tour de l'archipel, pas un seul mouillage
        self.assertTrue(any("ile:Mayreau" in z or z == "VC/archipel:Grenadines" for z in zones), zones)  # jusqu'au sud : Mayreau ou Union
        traversee = max(self.navigations(p), key=lambda f: f["etape"]["nm"])
        self.assertTrue(48 <= traversee["etape"]["nm"] <= 58 and traversee["aube"] and traversee["departLocal"] <= "06:45", traversee)
        self.assertTrue(9 <= self.R["pitons"]["heures"] <= 10.5, self.R["pitons"])  # 10 h chez les loueurs, 7 h 40 dans un journal de bord
        for f in self.navigations(p):
            self.assertLessEqual(f["arrivee"], f["limite"], f["vers"])
            self.assertLessEqual(f["etape"]["nm"], 60)
        self.assertEqual([c for c in p["escales"] if self.lieux[c]["t"] == "r"], [])  # un chantier n'est pas une escale de croisière
        # Formalités à chaque frontière, entrée aux Grenadines par Bequia.
        entrees = [fo for fo in p["formalites"] if fo["type"] == "entree"]
        self.assertEqual([self.lieux[fo["lieu"]]["p"] for fo in entrees], ["LC", "VC", "LC", "MQ"])
        self.assertIn("Bequia", entrees[1]["bureau"])
        # Dix jours : trois à cinq nuits sur place. Une semaine : une ou deux, et le programme dit que c'est juste.
        self.assertTrue(3 <= self.R["g9"]["souhaits"][0]["nuits"] <= 5, self.R["g9"]["souhaits"])
        semaine = self.R["g7"]
        self.assertTrue(semaine["souhaits"][0]["atteint"] and semaine["souhaits"][0]["nuits"] <= 2, semaine["souhaits"])
        self.assertIn("souhait_effleure", semaine["alertes"])
        self.assertNotIn("souhait_effleure", p["alertes"])
        self.assertEqual(semaine["souhaits"][0]["nuitsMin"], 6)
        # Un équipage junior reste près des côtes : les Grenadines sont hors de portée, et le programme le dit.
        junior = self.R["juniorLoin"]["souhaits"][0]
        self.assertEqual((junior["atteint"], junior["nuitsMin"]), (False, None))
        portee = {z["zone"]: z["nuits"] for z in self.R["portee"]}
        self.assertTrue(portee["MQ"] == 1 and portee["LC"] <= 2 < portee["VC/archipel:Grenadines"] <= 6, portee)

    def test_sans_destination_plus_long_va_aussi_loin(self):
        """Sans destination, au départ du Marin et de Nelson's Dockyard : une croisière plus longue sort du pays de départ dès
        qu'une plus courte en sortait (avant : selon l'état des fiches, 10 et 11 nuits en Martinique seule quand 7 à 9 nuits
        passaient par Sainte-Lucie ; 8 à 10 nuits à Antigua quand 7 nuits allaient à Montserrat)."""
        for base, portees in zip(("MQ", "AG"), self.R["portees"]):
            sortie = None
            for nuits, pays in zip(range(3, 15), portees):
                dehors = [p for p in pays if p != base]
                if sortie is not None:
                    self.assertTrue(dehors, f"{base} : {nuits} nuits sans en sortir, quand {sortie} nuits en sortaient")
                elif dehors:
                    sortie = nuits
            self.assertIsNotNone(sortie, base)

    def test_dominique_par_la_cote_sous_le_vent(self):
        """La Dominique depuis Le Marin : ses ports d'entrée sont classés « de jour » pour le roulis, comme sa côte sous le vent.
        On y dort quand même, et l'on rentre sous le vent (avant : par Marigot, port de pêche de la côte au vent que seule la carte
        OpenStreetMap connaît, puis La Trinité, sur la côte atlantique de la Martinique)."""
        p = self.R["dominique"]
        self.assertTrue(p["souhaits"][0]["atteint"], p["souhaits"])
        self.assertEqual([c for c in p["escales"] if self.lieux[c].get("osm")], [])  # une escale connue par son seul nom n'est pas une nuit
        self.assertIn("pays", [f.get("rouleuse") for f in p["jours"]])  # nuit rouleuse ailleurs qu'au port d'entrée

    def test_pas_d_allers_retours_entre_pays(self):
        """Deux séjours au plus dans un même pays, l'aller et le retour : un troisième coûte deux clearances de plus (avant la
        pénalité : depuis Simpson Bay, Saint-Martin hollandais quatre fois en dix nuits ; depuis Fort Louis, le côté français quatre
        fois en quatorze)."""
        for escales in self.R["allersRetours"]:
            sejours, avant = {}, None
            for cle in escales + escales[:1]:   # le retour au port de départ, le dernier matin, compte aussi
                t = self.territoire(cle)
                if t != avant:
                    sejours[t] = sejours.get(t, 0) + 1
                    avant = t
            self.assertLessEqual(max(sejours.values()), 2, [self.lieux[c]["p"] for c in escales])

    def test_passer_a_n_nuits_tient_parole(self):
        r = self.R["relance"]
        self.assertEqual((r["piste"].get("niveau"), r["piste"]["verifie"], r["atteint"]), (None, True, True), r["piste"])
        self.assertGreater(r["piste"]["nuits"], 4)

    def test_los_roques_piste_et_traversee(self):
        """Los Roques depuis Le Marin, 372 milles en ligne droite. Par étapes de jour : hors de portée, et le programme dit ce
        qu'il faudrait (avant : « hors de portée pour ce bateau et ce niveau », quel que soit le nombre de nuits, jusqu'à 30).
        La piste est la navigation de nuit, au même niveau (fondateur, 27/11/2026 : une case du formulaire, avant le skipper).
        Avec un skipper professionnel et la navigation de nuit : quinze nuits, comme le fondateur l'a fait, des traversées de
        plusieurs jours à l'aller et au retour, tirées droit (avant les arêtes du large : 456 milles par Los Testigos)."""
        defaut, skipper = self.R["roques"]
        manque = defaut["souhaits"][0]
        self.assertFalse(manque["atteint"])
        self.assertTrue(372 <= manque["milles"] <= 392, manque)
        piste = manque["piste"]
        self.assertEqual((piste["niveau"], piste["nuit"], piste["verifie"]), (None, True, True))
        self.assertTrue(10 <= piste["nuits"] <= 13 and piste["mer"]["aller"] >= 2 and 372 <= piste["mer"]["nm"] <= 392, piste)
        self.assertEqual(piste["mer"]["longes"], [])  # le pays de la destination n'est pas « longé » : son avertissement suffit
        self.assertNotIn("zone_deconseillee", defaut["alertes"])  # le programme rendu n'y va pas
        self.assertTrue(skipper["souhaits"][0]["atteint"] and skipper["skipper"], skipper["souhaits"])
        jours = skipper["jours"]
        departs = [(x, f) for x, f in enumerate(jours) if f["type"] == "nuit_en_mer"]
        self.assertEqual(len(departs), 2)  # l'aller et le retour
        for x, f in departs:
            nuits = f["nuitsEnMer"]
            self.assertGreaterEqual(nuits, 3)
            self.assertEqual([(g["type"], g.get("nuit")) for g in jours[x + 1:x + nuits]], [("en_mer", None)] * (nuits - 1))  # journées au large
            arrivee = jours[x + nuits]
            self.assertTrue(arrivee.get("apresNuitEnMer") and arrivee["nuit"] == f["vers"], arrivee)  # atterrissage, puis la nuit sur place
            self.assertTrue("06:00" <= f["arriveeLocal"] <= "17:30", f["arriveeLocal"])  # de jour
        self.assertEqual(skipper["total"]["nuitsEnMer"], sum(f["nuitsEnMer"] for _, f in departs))
        self.assertEqual((skipper["deconseilles"], "zone_deconseillee" in skipper["alertes"]), (["VE"], True))
        # Cinq nuits sur place en quinze nuits ; deux nuits au moins entre deux traversées, un jour de marge avant de rendre le bateau.
        sur_place = [f for f in jours if f.get("nuit") and self.lieux[f["nuit"]]["p"] == "VE"]
        self.assertGreaterEqual(len(sur_place), 4)
        self.assertLessEqual(departs[1][0] + departs[1][1]["nuitsEnMer"], len(jours) - 3)  # atterrissage, un jour plein, puis la restitution
        # Les nuits en mer comptent dans les nuits sans eau : le plein se fait au départ, et l'alerte le dit.
        self.assertIn("eau_a_prevoir", skipper["alertes"])
        self.assertGreaterEqual(jours[0]["avit"]["sansEau"], 10)
        # Aucune formalité pendant une autre (la sortie ne se fait pas pendant l'entrée du même jour).
        heures = sorted((fo["debut"], fo["debut"] + fo["duree"] * 60000) for fo in skipper["formalites"] if fo.get("debut"))
        self.assertTrue(all(fin <= suivant for (_, fin), (suivant, _) in zip(heures, heures[1:])), heures)
        self.assertIn("déconseill", self.D["formalites"]["VE"]["sec"])
        # L'entrée au Venezuela se fait le jour de l'atterrissage, pas celui du départ ; la sortie de Martinique, avant d'appareiller.
        x, f = departs[0]
        formalites = {(fo["type"], self.lieux[fo["lieu"]]["p"]): fo["jour"] for fo in skipper["formalites"]}
        self.assertEqual((formalites[("sortie", "MQ")], formalites[("entree", "VE")]), (x, x + f["nuitsEnMer"]))
        # Bonaire : on n'y dort pas au Venezuela, mais la route passe au large ; l'avertissement suit.
        bonaire = self.R["bonaire"]
        self.assertTrue(bonaire["souhaits"][0]["atteint"])
        self.assertEqual((bonaire["deconseilles"], bonaire["longes"], "zone_deconseillee" in bonaire["alertes"]), ([], ["VE"], True))
        # Un équipage junior qui demande Sainte-Lucie : la piste est le niveau confirmé (les traversées de jour), pas expert.
        piste = self.R["juniorLucie"][0]["piste"]
        self.assertEqual((piste["niveau"], piste["nuit"], piste["verifie"]), ("confirme", False, True))

    def test_avitaillement_et_eau(self):
        marin = next(e for e in self.D["lieux"] if "Le Marin, port de plaisance" in e["k"])
        self.assertEqual((marin["ap"], marin["av"]), ("le-marin", [2, 1, 1]))  # vivres, eau, carburant
        # Courses livrées au bateau et drives : ce qu'il faut en savoir, et l'adresse où commander quand c'est le site du service.
        livres = [s for s in self.F["ports"]["le-marin"]["s"] if s[0] in ("livraison", "drive")]
        self.assertTrue({"livraison", "drive"} <= {s[0] for s in livres})
        self.assertTrue(all(len(s) == 7 and s[5] for s in livres), livres)
        adresses = [s[6] for port in self.F["ports"].values() for s in port["s"] if len(s) > 6 and s[6]]
        self.assertGreater(len(adresses), 20)
        self.assertTrue(all("." in a and not a.startswith("http") for a in adresses))  # sans « https:// », que la page remet
        chatham = next(e for e in self.D["lieux"] if "Chatham Bay" in e["k"])
        self.assertNotIn("ap", chatham)  # ni port ni table à moins de 1,5 mille : le moteur lit la fiche
        bequia = self.F["ports"]["bequia"]
        self.assertIn("Tobago Cays", bequia["t"])  # le conseil du port
        self.assertTrue({"supermarche", "eau", "carburant"} <= {s[0] for s in bequia["s"]})
        self.assertEqual({s[4] for port in self.F["ports"].values() for s in port["s"]}, {0, 1, 2})  # officiel, pratique, à confirmer
        p = self.R["g14"]
        nuits = [f for f in p["jours"] if f.get("nuit")]
        self.assertEqual((nuits[0]["avit"]["ici"], nuits[0]["avit"]["eau"]), (True, True))  # le plein au port de départ
        self.assertTrue(any(not f["avit"]["ici"] and not f["avit"]["eau"] for f in nuits))  # une nuit au moins sur les réserves du bord
        self.assertLessEqual(p["avitaillement"]["sansEau"], p["avitaillement"]["eauMax"])
        self.assertNotIn("eau_a_prevoir", p["alertes"])

    def test_escales_classiques_et_contenu(self):
        bequia = next(e for e in self.D["lieux"] if "Port Elizabeth / Admiralty Bay" in e["k"])
        self.assertGreaterEqual(bequia["cl"], 0.9)  # presque tous les programmes relevés y font étape (une liste d'îles ne compte pas)
        fiche = self.F["escales"][bequia["k"]]
        self.assertEqual((fiche["c"], len(fiche["ph"])), ("Port Elizabeth", 3))
        photo = fiche["ph"][0]  # identifiant, largeur, hauteur, auteur, licence, page du crédit
        self.assertEqual((photo[1], len(photo), photo[4][:2]), (960, 6, "CC"))
        self.assertTrue(photo[5].startswith("commons.wikimedia.org/wiki/File:"))
        self.assertTrue(0 < len(fiche["tx"]) <= 241 and 0 < len(fiche["te"]) <= 321)
        self.assertTrue(fiche["cv"])  # ses critères rédigés (le paysage « très beau » venait de Waterway Guide : retiré, D148)
        self.assertIn("tres_beau", self.F["lib"]["cv"]["paysage"][1])
        self.assertEqual(self.F["lib"]["ac"]["randonnee"][1], "footprints")  # libellé, icône
        salt = next(e for e in self.D["lieux"] if "Salt Whistle" in e["k"])
        self.assertEqual((salt["p"], salt["cl"]), ("VC", 0.68))  # 15 programmes sur 22 dorment à Mayreau, la plupart ici
        self.assertNotIn("cl", next(e for e in self.D["lieux"] if "Anse Chastanet" in e["k"]))  # jamais nommée par un programme
        self.assertEqual(self.F["zones"]["VC"]["m"][:9], "Dollar EC")
        self.assertEqual(self.F["zones"]["VC/archipel:Grenadines"]["n"][:4], "les ")  # « les Grenadines » : l'article pour les titres

    def test_photos_qui_montrent_l_escale(self):
        """La vue d'une journée est une photo de l'escale vue du bateau : couvertures choisies à l'œil, sinon photos au bon
        cadre dont le titre ne dit pas un sujet rapproché ; faute de quoi la page dessine une planche de carte."""
        par_nom = {e["n"]: self.F["escales"].get(e["k"], {}) for e in self.D["lieux"]}
        marin = par_nom["Le Marin, port de plaisance"]["ph"]
        self.assertEqual(len(marin), 1)  # la vue de la baie, pas l'école ni la bibliothèque du bourg
        self.assertNotIn("ph", par_nom["Saline Bay, ouest"])  # chèvres, orchestre, cimetière : aucune ne montre le mouillage
        self.assertNotIn("ph", par_nom["Blue Lagoon, Saint-Vincent"])
        choisies = json.loads(itineraire_donnees.COUVERTURES.read_text(encoding="utf-8"))["escales"]
        existantes = {p["id"] for photos in json.loads((ICI.parent / "contenu/photos-escales.json").read_text(encoding="utf-8")).values() for p in photos}
        self.assertEqual([i for ids in choisies.values() for i in ids if i not in existantes], [])  # la table ne garde pas une photo retirée de la fiche
        for cle, fiche in self.F["escales"].items():
            for photo in fiche.get("ph", []) if cle not in choisies else []:
                self.assertTrue(1.2 <= photo[1] / photo[2] <= 2.1, photo[0])  # ni portrait ni panorama
        cotes = json.loads((ICI.parent / "contenu/cotes.json").read_text(encoding="utf-8"))["anneaux"]
        self.assertGreater(len(cotes), 300)  # les côtes des planches, près des escales
        self.assertTrue(all(len(a) >= 8 and len(a) % 2 == 0 for a in cotes))
        bequia = [a for a in cotes if any(-61300 <= a[i] <= -61150 and 12950 <= a[i + 1] <= 13100 for i in range(0, len(a), 2))]
        self.assertTrue(bequia)

    def test_idees_des_cinq_bassins(self):
        # D116 : chaque idée hors des Antilles se calcule, atteint sa destination et passe par plusieurs escales dès cinq nuits.
        for idee, p in zip(self.monde, self.R["monde"]):
            self.assertNotIn("erreur", p, idee[0])
            self.assertEqual([s["cle"] for s in p["souhaits"] if not s["atteint"]], [], idee[0])
            self.assertGreaterEqual(len({f["nuit"] for f in p["jours"] if f.get("nuit")} - {idee[2]}), 2 if idee[4] >= 5 else 1, idee[0])  # le Pacifique : une ou deux escales par île
            self.assertNotIn("souhait_non_atteint", p["alertes"], idee[0])
        tonga = self.R["antimeridien"]["tonga"]  # Vanua Levu - Vava'u : la route passe 180° sans faire le tour de la Terre
        self.assertTrue(tonga and 398 < tonga["nm"] < 450, tonga)  # 398 milles à vol d’oiseau
        self.assertEqual(*self.R["antimeridien"]["soleil"])
        for idee, alertes in zip(self.monde, self.R["mondeNoel"]):  # B2 du 16/12 : l'alizé de Noël est antillais
            self.assertNotIn("vents_de_noel", alertes, idee[0])

    def test_idees_de_croisiere_et_sources(self):
        cles, zones = {e["k"] for e in self.D["lieux"]}, self.D["zones"]
        for titre, _, depart, visiter, nuits, _ in page_itineraire.toutes_idees():
            self.assertIn(depart, cles, titre)
            self.assertTrue(all(z in zones or z in cles for z in visiter.split(",")), titre)  # une zone ou une escale (D116)
            self.assertTrue(1 <= nuits <= 30)
        # D036 : aucun texte montré par le script ne nomme une source (les titres de vidéos restent ceux de leur auteur).
        montre = json.dumps([{k: v for k, v in fiche.items() if k != "vi"} for fiche in self.F["escales"].values()]
                            + [self.F["ports"], self.F["zones"], list(self.D["clearance"].values()), list(self.D["formalites"].values())], ensure_ascii=False)
        self.assertEqual(re.findall(referentiel.SOURCES_CITEES, montre, re.I)[:5], [])
        self.assertEqual(re.findall(r"(?i)doyle (?:signale|rapporte)|mes sources|sources (?:consultées|lues)|rapports non datés|un guide mentionne", montre)[:5], [])
        # Un texte de guide en attente de réécriture ne passe pas dans le programme : la vie à terre vient avec sa réécriture.
        fiches = itineraire_donnees.fiches_publiees(donnees.charger())
        for cle, (_, fiche) in fiches.items():
            brutes = [x for _, x in (fiche.get("guide_source") or {}).get("colonnes") or []]
            if len(brutes) > 1 and fiche["guide"]["colonnes"][1][1] == brutes[1]:
                self.assertNotIn("te", self.F["escales"].get(cle, {}), cle)
        for fiche in self.F["escales"].values():
            for photo in fiche.get("ph", []):
                self.assertTrue(photo[3].strip() and photo[4] and (photo[5] or photo[4] == "Portolea"), photo[0])  # auteur, licence, page : le crédit qu'exigent les licences (Portolea : pas de page)

    def test_sans_date_la_saison(self):
        p = self.R["sansDate"]
        self.assertNotIn("erreur", p)
        self.assertTrue(p["datesSupposees"])
        self.assertEqual(p["jours"][0]["date"], "2027-07-10")  # un samedi de juillet
        self.assertEqual((p["meteo"]["source"], p["meteo"]["mois"]), ("saison", 7))
        self.assertIn("saison_cyclonique", p["alertes"])
        hiver = self.R["p7"]
        self.assertFalse(hiver["datesSupposees"])
        self.assertEqual(hiver["meteo"]["mois"], 2)
        self.assertTrue(60 <= hiver["meteo"]["vent"]["dir"] <= 100)

    def test_saisons_et_donnees_pauvres(self):
        self.assertIn("saison_cyclonique", self.R["aout"]["alertes"])
        self.assertGreater(self.R["aout"]["jours"][0]["limite"] - self.R["p7"]["jours"][0]["limite"], 0)
        noel = self.R["noel"]
        self.assertIn("vents_de_noel", noel["alertes"])
        self.assertEqual(noel["rythme"], "detente")  # un cran de moins pour un équipage junior
        self.assertIn("escales_peu_documentees", self.R["bimini"]["alertes"])
        self.assertIn("inconnue", self.R["inconnu"]["erreur"])

    def page(self):
        """Titres, destinations à portée et saisie des destinations, par les fonctions de itineraire-page.js (D116 suite, recette 16/12)."""
        if not hasattr(Itineraire, "P"):
            from test_itineraire_page import fonction
            script = (ICI.parent / "assets/itineraire-page.js").read_text(encoding="utf-8")
            noms = ("titreVoyage", "zoneCommune", "enumere", "nomLocal", "pays", "avecArticle", "articleFr", "a", "de", "deLe", "lieu", "fiche",
                    "court", "aPortee", "autresNoms", "simple", "rang", "classer")
            code = r"""
const [D, F, source] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
global.window = {portolea: {}};
eval(source);
const I = window.portolea.itineraire, moteur = I.creer(D), LANGUE = 'fr', FR = true;
const T = (s, o) => s.replace(/\{(\w+)\}/g, (_, x) => o[x]);
""" + "\n".join(fonction(script, n) for n in noms) + r"""
const lib = I.libelles(D), poids = lib.poids, cata = {type: 'cata', longueur: 12.8, tirant: 1.3};
const k = n => D.lieux.find(l => l.n === n).k;
const demande = (n, nuits) => ({depart: k(n), nuits: nuits, mois: 6, annee: 2027, bateau: cata, heureDepart: '17:00'});
const candidats = Object.keys(lib.table).map(t => ({t: t, n: D.zones[lib.table[t]], z: '', g: 'zone', k: lib.table[t], a: autresNoms(lib.table[t])}));
const titres = [['Port de Plaisance de Bonifacio', 7], ['Horta', 7], ['Port Denarau', 10], ['Ala Wai Boat Harbor', 7], ['Le Marin, port de plaisance', 7],
  ['Le Marin, port de plaisance', 14], ['Clifton – Anchorage Yacht Club', 5], ['Dinner Key Marina', 7], ['Simpson Bay Marina', 7]];
console.log(JSON.stringify({
  titres: titres.map(([n, nuits]) => titreVoyage(moteur.programme(demande(n, nuits)))),
  portee: [['Port de Plaisance de Bonifacio', 14], ['Horta', 7], ['Le Marin, port de plaisance', 7]].map(([n, nuits]) => aPortee(demande(n, nuits)).map(z => z.zone)),
  saisies: ['Corse', 'corse', 'Corsica', 'Korsika', 'elbe', 'Elba', 'baleares', 'Balearic Islands', 'Grenadines'].map(s => (classer(s, candidats)[0] || {}).k || null),
}));
"""
            entree = json.dumps([self.D, self.F, (ICI.parent / "assets/itineraire.js").read_text(encoding="utf-8")])
            Itineraire.P = json.loads(subprocess.run(["node", "-e", code], input=entree, capture_output=True, text=True, check=True).stdout)
        return Itineraire.P

    def test_titre_de_la_zone_parcourue(self):
        # Recette du 16/12 : sept nuits au sud de la Corse ne s'appellent plus « Autour de France » (18/12 : avec les ports corses remplis, elles restent en Corse) ; l'île, l'archipel ou la région
        # qui contient toutes les nuits, avec son article ; aux Antilles, la Martinique reste la Martinique (ses régions sont des côtes).
        self.assertEqual(self.page()["titres"], [
            "Autour de la Corse", "Autour des Açores", "Autour des Fidji", "Autour de Hawaï",
            "Martinique et Sainte-Lucie",  # 31/12 : fonds et houle de Sainte-Lucie lus (volume 4) : la semaine passe par Marigot Bay, Soufrière, Rodney Bay
            "Martinique, Sainte-Lucie et Saint-Vincent-et-les-Grenadines", "Autour des Grenadines",  # les Tobago Cays vont avec les Grenadines
            "Autour de la Floride", "Sint Maarten, Saint-Martin et Saint-Barthélemy"])
        self.assertEqual(self.F["zones"]["FR/ile:Corse"]["n"], "la Corse")
        self.assertEqual(self.D["np"]["US/region:Floride"]["en"], "Florida")

    def test_iles_principales_en_espagnol(self):
        # « Maó — Minorque » sur la page espagnole (31/12) : Wikidata a rangé « Menorca » dans son libellé « mul », commun à toutes
        # les langues, et retiré le libellé es ; etl/noms_zones.noms le reprend. Les îles principales ont leur nom espagnol.
        iles = {"ES/region:Îles Baléares/ile:Minorque": "Menorca", "ES/region:Îles Baléares/ile:Majorque": "Mallorca", "FR/ile:Corse": "Córcega",
                "IT/region:Sardaigne": "Cerdeña", "IT/region:Sicile": "Sicilia", "GR/region:Crète/ile:Crète": "Creta", "MT/ile:Malte": "Malta",
                "MQ": "Martinica", "GP": "Guadalupe", "LC/ile:Sainte-Lucie": "Santa Lucía", "DM/ile:Dominique": "Dominica",
                "GD/ile:Grenade": "Granada", "MF/ile:Saint-Martin": "San Martín", "PR/ile:Porto Rico": "Puerto Rico"}
        self.assertEqual({z: self.D["np"].get(z, {}).get("es") for z in iles}, iles)

    def test_destinations_a_portee_dans_chaque_bassin(self):
        # Recette du 16/12 : hors des Antilles aussi, des îles à portée (l'île d'Elbe depuis Bonifacio, Pico depuis Horta), sous leur région.
        bonifacio, horta, marin = self.page()["portee"]
        self.assertIn("IT/region:Toscane/archipel:Archipel toscan/ile:Île d'Elbe", bonifacio)
        self.assertNotIn("FR/ile:Corse", bonifacio)  # celle du départ
        self.assertIn("PT/region:Açores/ile:Pico", horta)
        self.assertEqual(marin[:5], ["LC", "VC/archipel:Grenadines", "VC/ile:Saint-Vincent", "DM", "VC/archipel:Tobago Cays"])  # Antilles : inchangé

    def test_destination_saisie_sans_accent_ou_dans_une_autre_langue(self):
        # Recette du 16/12 : « Corsica », « Elba », « baleares » proposent la Corse, l'île d'Elbe, les Baléares.
        corse, elbe, baleares = "FR/ile:Corse", "IT/region:Toscane/archipel:Archipel toscan/ile:Île d'Elbe", "ES/region:Îles Baléares"
        self.assertEqual(self.page()["saisies"], [corse, corse, corse, corse, elbe, elbe, baleares, baleares, "VC/archipel:Grenadines"])
        script = (ICI.parent / "assets/itineraire-page.js").read_text(encoding="utf-8")
        self.assertIn("if (!destinations[n]) destinations[n] = alias[n];", script)  # « Corsica » validé sans passer par la liste


if __name__ == "__main__":
    unittest.main()
