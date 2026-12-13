// Lot 4b de l'admin sur Cloudflare (D096) : export et import d'un fichier de fiches (serveur.exporter, serveur.importer).
// L'export part de l'instantané du déploiement (genere/export.txt : texte des guides et contenu des pages, en lecture seule) ;
// ce que l'import sait modifier (formulaire, services, bref, vidéos) et les crédits photo sont relus sur GitHub.

import { commitFichiers, courants, ecrireCorrections, ecrireJSON, lireCorrections, lireTexte, parCle, poser, preparerLieu, preparerZone } from "./fiches.js";
import { FichierCSV, colonnesFondateur } from "./csv.js";
import { colonneFondateur, formulaireDu, poserLigne, poserServices, servicesLegacy, verifierServices } from "./bref.js";
import { idVideo, infosVideo } from "./medias.js";
import { montrer } from "./traces.js";

const CORRECTIONS = "data/admin/corrections.json", PHOTOS = "site/contenu/photos-escales.json", VIDEOS = "site/contenu/videos-escales.json";
const CSV = { mouillage: "data/review/attributs-mouillages.csv", port: "data/review/attributs-ports.csv" };
const FORMAT = "portolea-fiches", MAX_VIDEOS = 3;
const CHAMPS_FICHE = ["nom", "sous_type", "zone_key", "lat", "lon", "coord_status", "nature_repere", "zone", "note", "statut_publication",
  "description", "activites", "reperes"];
const LIBELLES = { nom: "Nom", sous_type: "Type", zone_key: "Île ou zone", lat: "Latitude", lon: "Longitude", coord_status: "Position",
  note: "Note", statut_publication: "Publication", description: "Description", activites: "Activités", parent: "Rattachement",
  texte: "Texte", nature_repere: "Nature du repère", zone: "Zone", reperes: "Repères" };
const SITE = "https://portolea.com";
const erreur = (m) => new RangeError(m);
const a = (o, k) => Object.hasOwn(o, k);
const str = (v) => (v === null || v === undefined ? "None" : v === true ? "True" : v === false ? "False" : String(v));

export const formulaire = (x) => ({ nom: x.nom, sous_type: x.sous_type || "", zone_key: x.zone_key, lat: x.lat ?? null, lon: x.lon ?? null,
  coord_status: x.coord_status, note: x.note || "", statut_publication: x.statut_publication, description: x.description || "",
  activites: x.activites || [], nature_repere: x.nature_repere || "", zone: x.zone || [], reperes: x.reperes || [] });
const formulaireZone = (z) => ({ nom: z.nom, parent: z.parent || "", texte: z.texte || "", activites: z.activites || [] });
const champsServices = (inst) => inst.services.flatMap(([c, , tarif]) => (tarif ? [c, `${c}_tarif`] : [c]));

/** donnees.slug */
const slug = (t) => String(t).replace(/[’'](?=s\b)/g, "").replace(/[’']/g, "-").normalize("NFKD").replace(/[^\x00-\x7f]/g, "")
  .toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");

async function partie(env, n) { // genere/export/n.txt : {clé : [l|z, clé, ligne m, bref, bref0, ligne p, services, texte des guides, fiche]}
  const r = await env.ASSETS.fetch(new Request(`https://assets.local/donnees/export/${n}.txt`));
  if (!r.ok) throw new Error(`Partie de l'export introuvable : ${n}`);
  const par = new Map();
  for (const l of (await r.text()).split("\n")) if (l) { const c = l.split("\t"); par.set(c[1], c); }
  return par;
}

/** La ligne brute du CSV de `cle` (champ entre guillemets ou non, comme ecrireCSV), ou null. */
const brute = (csv, cle) => { const i = csv.indice(cle); return i > 0 ? csv.lignes[i] : null; };
const brefVivant = (bref0, F) => Object.fromEntries(Object.entries(bref0).map(([c, v]) => [c, a(F, c) ? (F[c] === "-" ? "" : F[c]) : v]));
const servicesVivants = (inst, F) => { const s = servicesLegacy(F); return Object.fromEntries(champsServices(inst).map((c) => [c, s[c] ?? ""])); };
const credits = (photos, cle) => (photos[cle] || []).map((p) => `${p.auteur} (${p.licence})`);
const liens = (videos, cle) => (videos[cle] || []).map((v) => `https://www.youtube.com/watch?v=${v.id}`);

async function lireTout(env, avecCSV) {
  const [c, p, v, m, po] = await Promise.all([lireTexte(env, CORRECTIONS), lireTexte(env, PHOTOS), lireTexte(env, VIDEOS),
    avecCSV ? lireTexte(env, CSV.mouillage) : null, avecCSV ? lireTexte(env, CSV.port) : null]);
  return { corr: lireCorrections(c), photos: JSON.parse(p), videos: JSON.parse(v), m, po };
}

function lieuExporte(inst, L, x, c, csvM, csvP, zonesC) {
  const E = inst.edition, cle = x.ext_key;
  let s = JSON.stringify({ cle, ...formulaire(x), videos: liens(L.videos, cle) }).slice(0, -1);
  if (x.type === "port_marina") {
    const r = brute(csvP, cle);
    s += `,"services":${c[6] && r === (c[5] ? JSON.parse(c[5]) : null) ? c[6] : JSON.stringify(servicesVivants(inst, colonnesFondateur(csvP.ligne(cle) || {})))}`;
  }
  if (c[4]) {
    const r = brute(csvM, cle);
    s += `,"bref":${r === (c[2] ? JSON.parse(c[2]) : null) ? c[3] : JSON.stringify(brefVivant(JSON.parse(c[4]), colonnesFondateur(csvM.ligne(cle) || {})))}`;
  }
  const zone = parCle(E.zones)[x.zone_key] || zonesC[x.zone_key] || {};
  const info = { type: E.libelles[x.type], pays: E.pays[zone.pays], fiche: (inst.lieux[cle] || [])[1] ?? null, photos: credits(L.photos, cle) };
  if (c[7]) info.texte_des_guides = JSON.parse(c[7]);
  return `${s},"info":${JSON.stringify(info)}${c[8] ? `,"fiche":${c[8]}` : ""}}`;
}

/** serveur.exporter, une partie à la fois (10 ms de CPU par requête) : {zones, lieux, suivante} ; la dernière (n = parties) donne
 * l'aide, les lieux créés depuis le déploiement et, sans `cles`, les tracés à rattacher. La page assemble le fichier. */
export async function exporter(env, inst, n = 0, cles = null) {
  const { parties, partie: ou } = inst.export, voulues = cles && new Set(cles);
  const prochaine = (k) => { // la partie suivante qui contient une clé voulue (toutes sans `cles`), ou la dernière
    if (!voulues) return k;
    let m = parties;
    for (const c of voulues) if (a(ou, c) && ou[c] >= k && ou[c] < m) m = ou[c];
    return m;
  };
  n = prochaine(Number(n) || 0);
  const L = await lireTout(env, n < parties);
  const E = inst.edition, [zonesC, lieuxC] = courants(inst, L.corr);
  const zones = [], lieux = [];
  if (n >= parties) {
    for (const x of Object.values(lieuxC)) {
      if (!a(ou, x.ext_key) && (!voulues || voulues.has(x.ext_key))) lieux.push(lieuExporte(inst, L, x, [], null, null, zonesC));
    }
    const r = await env.ASSETS.fetch(new Request("https://assets.local/donnees/export/aide.json"));
    return `{"zones":[],"lieux":[${lieux.join(",")}],"aide":${await r.text()}${voulues ? "" : `,"a_rattacher":${JSON.stringify(L.corr.a_rattacher)}`},"suivante":null}`;
  }
  const par = await partie(env, n), csvM = new FichierCSV(L.m), csvP = new FichierCSV(L.po), zonesE = parCle(E.zones);
  for (const [cle, c] of par) {
    if (voulues && !voulues.has(cle)) continue;
    if (c[0] === "z") {
      const z = zonesE[cle];
      const info = { niveau: z.niveau, pays: E.pays[z.pays], page: E.chemins_zones[cle], photos: credits(L.photos, cle) };
      zones.push(`${JSON.stringify({ cle, ...formulaireZone(zonesC[cle]), videos: liens(L.videos, cle), info }).slice(0, -1)}${c[8] ? `,"fiche":${c[8]}` : ""}}`);
    } else if (a(lieuxC, cle)) lieux.push(lieuExporte(inst, L, lieuxC[cle], c, csvM, csvP, zonesC));
  }
  return `{"zones":[${zones.join(",")}],"lieux":[${lieux.join(",")}],"suivante":${prochaine(n + 1)}}`;
}

/** Le fichier entier, parties assemblées (tests ; la page fait de même). */
export async function exporterTout(env, inst, cles = null) {
  const res = { format: FORMAT, version: 1, exporte_le: "", aide: null, zones: [], lieux: [] };
  for (let n = 0; n !== null;) {
    const r = JSON.parse(await exporter(env, inst, n, cles));
    res.zones.push(...r.zones); res.lieux.push(...r.lieux);
    if (r.aide) { res.aide = r.aide; if (r.a_rattacher) res.a_rattacher = r.a_rattacher; }
    n = r.suivante;
  }
  return res;
}

// ---- Import ----

const egal = (x, y) => JSON.stringify(x) === JSON.stringify(y) || (typeof x === "number" && typeof y === "number" && Math.abs(x - y) < 1e-7);
function ecarts(avant, apres) { // serveur._ecarts
  const voir = (c, v) => (c === "zone" ? `${v.length} polygone(s), ${v.reduce((s, x) => s + x.length, 0)} sommets`
    : c === "reperes" ? montrer(v.map((r) => r.nom)) : montrer(v));
  return Object.keys(apres).filter((c) => !egal(avant[c], apres[c])).map((c) => `${LIBELLES[c]} : ${voir(c, avant[c])} → ${voir(c, apres[c])}`);
}
const listeBref = (v) => new Set(String(v).split(";").map((x) => x.trim()).filter(Boolean)); // attributs_mouillage._liste
const memes = (x, y) => x.size === y.size && [...x].every((v) => y.has(v));

/** serveur.importer (fichier JSON) : aperçu {changements, erreurs} ; avec « appliquer », un commit → {…, corr}. */
export async function importer(env, inst, e, aujourdhui) {
  let fichier;
  try { fichier = JSON.parse(e.contenu || ""); } catch { throw erreur("Ce fichier n'est pas un JSON lisible."); }
  if (!fichier || typeof fichier !== "object" || Array.isArray(fichier) || fichier.format !== FORMAT) {
    throw erreur("Ce fichier n'est pas un export de fiches Portolea (bouton « Exporter »).");
  }
  const E = inst.edition, idx = inst.bref.index, infos = {}; // vidéos demandées une fois à YouTube, même si le commit est refait
  const chemins = [CORRECTIONS, CSV.mouillage, CSV.port, VIDEOS];
  const r = await commitFichiers(env, "import", chemins, async (t) => {
    const corr = lireCorrections(t[CORRECTIONS]);
    const [zonesC, lieuxC] = courants(inst, corr);
    const csvM = new FichierCSV(t[CSV.mouillage]), csvP = new FichierCSV(t[CSV.port]), videos = JSON.parse(t[VIDEOS]);
    const brefs = await instantaneBref(env, inst, fichier);
    const deja = new Map(Object.values(lieuxC).map((x) => [`${x.zone_key}\u0000${slug(x.nom)}`, x.ext_key]));
    const plan = { services: {}, bref: {}, videos: {} }, changements = [], erreurs = [];

    async function planVideos(cle, liste) {
      if (!Array.isArray(liste)) throw erreur("« videos » : une liste de liens YouTube");
      const ids = [...new Set(liste.map(idVideo))];
      if (ids.length > MAX_VIDEOS) throw erreur("trois vidéos au plus (D009)");
      const actuelles = new Map((videos[cle] || []).map((v) => [v.id, v]));
      if (JSON.stringify(ids) === JSON.stringify([...actuelles.keys()])) return [];
      const l = [];
      for (const i of ids) l.push(actuelles.get(i) || (infos[i] ||= await infosVideo(env, i)));
      plan.videos[cle] = l;
      return [`Vidéos : ${actuelles.size} → ${ids.length}`];
    }

    async function lieu(f) {
      let cle = f.cle || null;
      if (cle && !a(lieuxC, cle)) throw erreur("clé inconnue");
      const x = cle ? lieuxC[cle] : null;
      const base = x ? formulaire(x) : { sous_type: "Point de mouillage publié", note: "", statut_publication: "brouillon", description: "",
        activites: [], coord_status: f.lat === null || f.lat === undefined || f.lat === "" ? "nc" : "ok" };
      const entree = { k: cle, ...base, ...Object.fromEntries(CHAMPS_FICHE.filter((c) => a(f, c)).map((c) => [c, f[c]])) };
      if (!cle) {
        const autre = deja.get(`${entree.zone_key}\u0000${slug(entree.nom || "")}`);
        if (autre) throw erreur(`ce lieu existe déjà (${autre}) : donner sa clé pour le modifier`);
      }
      const [k, valeurs, source] = preparerLieu(inst, entree, corr, lieuxC);
      cle = k;
      const zone = parCle(E.zones)[valeurs.zone_key];
      const details = x ? ecarts(formulaire(x), formulaire(valeurs)) : [`Nouveau point : ${E.pays[zone.pays]}, ${valeurs.statut_publication}`];
      poser(corr, "lieux", cle, valeurs, source, aujourdhui);
      deja.set(`${valeurs.zone_key}\u0000${slug(valeurs.nom)}`, cle);
      if (a(f, "services")) {
        if (valeurs.type !== "port_marina") throw erreur("« services » ne vaut que pour un port ou une marina");
        const choix = verifierServices(inst, f.services && typeof f.services === "object" ? f.services : {});
        const actuel = servicesLegacy(colonnesFondateur(csvP.ligne(cle) || {}));
        if (JSON.stringify(Object.entries(choix).sort()) !== JSON.stringify(Object.entries(actuel).sort())) {
          plan.services[cle] = choix;
          details.push(`Services : ${montrer(Object.entries(choix).map(([k2, v]) => `${k2} ${v}`))}`);
        }
      }
      if (a(f, "bref")) {
        if (!a(idx, cle) || idx[cle][0] !== "mouillage") throw erreur("« bref » ne vaut que pour un mouillage qui a sa fiche");
        if (!f.bref || typeof f.bref !== "object" || Array.isArray(f.bref)) throw erreur("« bref » : un objet {champ : valeur}");
        const champs = inst.bref.regles.mouillage.champs;
        const inconnus = Object.keys(f.bref).filter((c) => !champs.includes(c)).sort();
        if (inconnus.length) throw erreur(`champ de bref inconnu : ${inconnus.join(", ")}`);
        const actuel = brefVivant(brefs.get(cle).bref0, colonnesFondateur(csvM.ligne(cle) || {}));
        const voulu = { ...actuel, ...Object.fromEntries(Object.entries(f.bref).map(([c, v]) => [c, str(v)])) };
        const change = Object.keys(actuel).filter((c) => (inst.bref.multiples.includes(c) ? !memes(listeBref(voulu[c]), listeBref(actuel[c])) : voulu[c] !== actuel[c]));
        if (change.length) {
          const auto = brefs.get(cle).auto;
          for (const c of change) colonneFondateur(inst, "mouillage", c, voulu[c], auto[c] ?? "");
          plan.bref[cle] = voulu;
          details.push(`Bref : ${change.map((c) => `${c} ${montrer(actuel[c])} → ${montrer(voulu[c])}`).join(", ")}`);
        }
      }
      if (a(f, "videos")) details.push(...(await planVideos(cle, f.videos)));
      return { genre: "lieu", action: x ? "modifier" : "creer", cle, nom: valeurs.nom, details };
    }

    async function zone(f) {
      const z = (f.cle && a(zonesC, f.cle)) ? zonesC[f.cle] : null;
      if (!z) throw erreur("zone inconnue (l'import ne crée pas de zone)");
      const entree = { k: z.ext_key, ...formulaireZone(z), ...Object.fromEntries(["nom", "parent", "texte", "activites"].filter((c) => a(f, c)).map((c) => [c, f[c]])) };
      const [cle, valeurs, source] = preparerZone(inst, entree, zonesC);
      const details = ecarts(formulaireZone(z), formulaireZone(valeurs));
      poser(corr, "zones", cle, valeurs, source, aujourdhui);
      if (a(f, "videos")) details.push(...(await planVideos(cle, f.videos)));
      return { genre: "zone", action: "modifier", cle, nom: valeurs.nom, details };
    }

    for (const [rubrique, traiter] of [["zones", zone], ["lieux", lieu]]) {
      for (const f of fichier[rubrique] || []) {
        try {
          if (!f || typeof f !== "object" || Array.isArray(f)) throw new TypeError("illisible");
          const c = await traiter(f);
          if (c.details.length) changements.push(c);
        } catch (err) {
          if (!(err instanceof RangeError || err instanceof TypeError)) throw err;
          erreurs.push(f && typeof f === "object" && !Array.isArray(f) ? `${f.nom || f.cle || "?"} : ${err.message}` : `entrée illisible : ${JSON.stringify(f)}`.slice(0, 120));
        }
      }
    }
    const res = { changements, erreurs };
    if (!e.appliquer) return { res };
    if (erreurs.length) throw erreur(`${erreurs.length} fiche(s) refusée(s) : rien n'est importé.`);
    const fichiers = { [CORRECTIONS]: ecrireCorrections(corr) };
    for (const [cle, choix] of Object.entries(plan.services)) {
      const ligne = poserServices(inst, csvP, cle, choix);
      if (ligne) poserLigne(inst, csvP, "port", cle, ligne, await formulaireDu(env, inst, cle, "port"));
    }
    if (Object.keys(plan.services).length) fichiers[CSV.port] = csvP.texte();
    for (const [cle, voulu] of Object.entries(plan.bref)) { // attributs_mouillages.enregistrer : la ligne du fondateur refaite
      const f = brefs.get(cle), ligne = {};
      for (const c of inst.bref.regles.mouillage.champs) {
        if (!a(voulu, c)) continue;
        const v = colonneFondateur(inst, "mouillage", c, voulu[c], f.auto[c] ?? "");
        if (v) ligne[c] = v;
      }
      poserLigne(inst, csvM, "mouillage", cle, ligne, f.formulaire);
    }
    if (Object.keys(plan.bref).length) fichiers[CSV.mouillage] = csvM.texte();
    if (Object.keys(plan.videos).length) fichiers[VIDEOS] = ecrireJSON({ ...videos, ...plan.videos });
    return { res: { ...res, corr }, fichiers };
  });
  return r;
}

/** Pour les mouillages dont le fichier touche le bref : `bref0` (instantané de l'export) et le formulaire (automatique, autos). */
async function instantaneBref(env, inst, fichier) {
  const cles = (fichier.lieux || []).filter((f) => f && typeof f === "object" && f.bref && f.cle && a(inst.bref.index, f.cle) && inst.bref.index[f.cle][0] === "mouillage").map((f) => f.cle);
  const res = new Map();
  if (!cles.length) return res;
  const parties = new Map();
  for (const cle of cles) {
    const n = inst.export.partie[cle];
    if (n !== undefined && !parties.has(n)) parties.set(n, await partie(env, n));
    const c = (parties.get(n) || new Map()).get(cle) || [];
    const f = await formulaireDu(env, inst, cle, "mouillage");
    res.set(cle, { bref0: c[4] ? JSON.parse(c[4]) : {}, auto: f.auto, formulaire: f });
  }
  return res;
}
