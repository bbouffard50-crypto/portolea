// Lot 4a de l'admin sur Cloudflare (D096) : tracés de Google Earth (import KML/KMZ, etl/zones_mouillages.py et
// serveur.importer_kml ; « À rattacher », serveur.trace) et report d'un lieu proposé par un membre (admin/proposition.reporter).

import { CHAMPS_LIEU, centroide, commitFichiers, courants, ecrireCorrections, genreRepere, lireCorrections, parCle, poser, preparerLieu,
  verifierLieu, anneau, ponton, zone as zoneVerifiee, reperes as reperesVerifies } from "./fiches.js";
import { FichierCSV, colonnesFondateur } from "./csv.js";
import { colonneFondateur, formulaireDu, poserLigne } from "./bref.js";

const CORRECTIONS = "data/admin/corrections.json";
const CSV = { mouillage: "data/review/attributs-mouillages.csv", port: "data/review/attributs-ports.csv" };
const erreur = (m) => new RangeError(m);

// ---- Noms (zones_mouillages._norm, _segments, _trouver) ----
const PREFIXE = /^(mouill?age|ponton|zone)\s+/, ARTICLE = /^(de la |de l'|des |du |de |d'|l'|les |le |la )/;
const SANS_NOM = /^$|sans titre|untitled/;
export const norm = (t) => String(t ?? "").normalize("NFD").replace(/\p{Mn}/gu, "").toLowerCase()
  .replace(/’/g, "'").replace(/-/g, " ").replace(/\s+/g, " ").trim();
const segments = (nom) => {
  const formes = new Set([norm(nom)]);
  for (const s of String(nom).split(/\s*[/,]\s*/)) { formes.add(norm(s)); formes.add(norm(s).replace(ARTICLE, "")); }
  formes.delete("");
  return formes;
};
const repr = (s) => (s.includes("'") && !s.includes('"') ? `"${s}"` : `'${s.replace(/\\/g, "\\\\").replace(/'/g, "\\'")}'`); // repr() de Python

function trouver(nom, cour, noms) {
  const n = norm(nom);
  if (noms && Object.hasOwn(noms, n)) {
    if (!noms[n]) throw erreur(`${repr(nom)} : à attribuer dans noms.csv`);
    if (!Object.hasOwn(cour, noms[n])) throw erreur(`${repr(nom)} : clé inconnue dans noms.csv (${noms[n]})`);
    return noms[n];
  }
  if (Object.hasOwn(cour, nom)) return nom;
  const sansPrefixe = n.replace(PREFIXE, "").replace(ARTICLE, "");
  let cles = Object.keys(cour).filter((k) => norm(cour[k].nom) === n);
  if (!cles.length) cles = Object.keys(cour).filter((k) => sansPrefixe && segments(cour[k].nom).has(sansPrefixe));
  if (cles.length !== 1) throw erreur(!cles.length ? `lieu inconnu : ${repr(nom)}` : `${repr(nom)} répond à plusieurs lieux (${cles.join(", ")}) : donner la clé`);
  return cles[0];
}

// ---- Empreinte d'un tracé (corrections.empreinte_trace) : json.dumps de Python, puis SHA-256 ----
const flottant = (x) => (Number.isInteger(x) ? `${x}.0` : String(x));
const pyJSON = (v) => (Array.isArray(v) ? `[${v.map(pyJSON).join(", ")}]` : flottant(v));
async function empreinte(E, genre, coords) {
  const forme = genre === "Polygon" ? anneau(E, coords) : ponton(E, coords);
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${genre}\x1f${pyJSON(forme)}`));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, "0")).join("").slice(0, 12);
}

// ---- KML et KMZ ----
const ENTITES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };
const texteXML = (t) => t.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, (_, c) => c.replace(/&/g, "\u0000"))
  .replace(/&(#x[0-9a-f]+|#\d+|\w+);/gi, (m, e) => (e[0] === "#" ? String.fromCodePoint(e[1].toLowerCase() === "x" ? parseInt(e.slice(2), 16) : +e.slice(1)) : ENTITES[e] ?? m))
  .replace(/\u0000/g, "&");
const balise = (nom) => new RegExp(`<(?:[\\w.-]+:)?${nom}\\b[^>]*?(?:/>|>([\\s\\S]*?)</(?:[\\w.-]+:)?${nom}\\s*>)`);

/** zones_mouillages.lire_kml : les Placemark en Features GeoJSON (Polygon ou Point, propriété « name »). */
export function lireKML(texte) {
  texte = texte.replace(/<!--[\s\S]*?-->/g, "");
  if (!/<(?:[\w.-]+:)?kml\b|<(?:[\w.-]+:)?Document\b|<(?:[\w.-]+:)?Placemark\b/.test(texte)) throw erreur("Fichier Google Earth illisible : pas de KML.");
  const features = [];
  for (const [pm] of texte.matchAll(/<(?:[\w.-]+:)?Placemark\b[\s\S]*?<\/(?:[\w.-]+:)?Placemark\s*>/g)) {
    const n = pm.match(balise("name"));
    const nom = n ? texteXML(n[1] ?? "") || null : null;
    for (const g of pm.matchAll(/<(?:[\w.-]+:)?(Polygon|Point)\b[^>]*>([\s\S]*?)<\/(?:[\w.-]+:)?\1\s*>/g)) {
      const [, genre, corps] = g;
      const ext = genre === "Polygon" ? corps.match(balise("outerBoundaryIs")) : null;
      const c = ((ext && ext[1]) || corps).match(balise("coordinates"));
      const pts = (c && c[1] ? texteXML(c[1]) : "").split(/\s+/).filter(Boolean).map((t) => t.split(",").slice(0, 2).map((v) => {
        const x = Number(v);
        if (v.trim() === "" || Number.isNaN(x)) throw erreur(`Fichier Google Earth illisible : coordonnée ${repr(v)}`);
        return x;
      }));
      if (genre === "Polygon") features.push({ type: "Feature", properties: { name: nom }, geometry: { type: "Polygon", coordinates: [pts] } });
      else if (pts.length) features.push({ type: "Feature", properties: { name: nom }, geometry: { type: "Point", coordinates: pts[0] } });
    }
  }
  return { type: "FeatureCollection", features };
}

/** Le premier .kml d'une archive KMZ (zip : répertoire central, puis données « stored » ou « deflate »). */
export async function kmlDuKMZ(octets) {
  const v = new DataView(octets.buffer, octets.byteOffset, octets.byteLength);
  let fin = -1;
  for (let i = octets.length - 22; i >= Math.max(0, octets.length - 65558); i--) if (v.getUint32(i, true) === 0x06054b50) { fin = i; break; }
  if (fin < 0) throw erreur("Fichier Google Earth illisible : KMZ abîmé.");
  let p = v.getUint32(fin + 16, true);
  const n = v.getUint16(fin + 10, true), dec = new TextDecoder();
  for (let k = 0; k < n; k++) {
    if (v.getUint32(p, true) !== 0x02014b50) break;
    const methode = v.getUint16(p + 10, true), taille = v.getUint32(p + 20, true);
    const ln = v.getUint16(p + 28, true), le = v.getUint16(p + 30, true), lc = v.getUint16(p + 32, true), local = v.getUint32(p + 42, true);
    const nom = dec.decode(octets.subarray(p + 46, p + 46 + ln));
    p += 46 + ln + le + lc;
    if (!nom.toLowerCase().endsWith(".kml")) continue;
    const debut = local + 30 + v.getUint16(local + 26, true) + v.getUint16(local + 28, true);
    const brut = octets.subarray(debut, debut + taille);
    if (methode === 0) return dec.decode(brut);
    if (methode !== 8) throw erreur("Fichier Google Earth illisible : compression inconnue.");
    return dec.decode(await new Response(new Blob([brut]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).arrayBuffer());
  }
  throw erreur("Fichier Google Earth illisible : pas de .kml dans le KMZ.");
}

// ---- planifier, appliquer (zones_mouillages) ----
async function planifier(E, geojson, corr, cour, noms, fichier) {
  const poses = new Set();
  for (const x of Object.values(cour)) {
    for (const a of x.zone || []) poses.add(await empreinte(E, "Polygon", a));
    for (const r of x.reperes || []) poses.add(await empreinte(E, "Point", [r.lon, r.lat]));
  }
  const vus = new Set([...corr.a_rattacher.map((t) => t.id), ...corr.traces_ignorees, ...poses]);
  const parLieu = {}, aRattacher = [];
  for (const f of geojson.features || []) {
    const props = f.properties || {}, geom = f.geometry || {}, nom = props.name || "";
    let morceaux;
    if (geom.type === "Polygon") morceaux = [["Polygon", geom.coordinates[0]]];
    else if (geom.type === "MultiPolygon") morceaux = geom.coordinates.map((p) => ["Polygon", p[0]]);
    else if (geom.type === "Point") morceaux = [["Point", geom.coordinates.slice(0, 2)]];
    else throw erreur(`${nom || "repère sans nom"} : un polygone ou un point attendu, pas ${geom.type ?? "None"}`);
    let cle = null, raison = "";
    try { cle = trouver(props.cle || props.lieu || nom, cour, noms); } catch (err) {
      if (!(err instanceof RangeError)) throw err;
      raison = SANS_NOM.test(norm(nom)) ? "sans nom" : err.message;
    }
    for (const [genre, coords] of morceaux) {
      const id = await empreinte(E, genre, coords);
      const cible = cle || corr.rattachements[id];
      if (cible) {
        const t = (parLieu[cible] ||= { zone: [], reperes: [] });
        if (genre === "Polygon") t.zone.push(coords);
        else t.reperes.push({ nom, genre: genreRepere(nom), lon: coords[0], lat: coords[1] });
      } else if (!vus.has(id)) {
        vus.add(id);
        aRattacher.push({ id, nom, raison, fichier, geometrie: { type: genre, coordinates: coords } });
      }
    }
  }
  return [parLieu, aRattacher];
}

function appliquerTraces(inst, parLieu, aRattacher, corr, cour, aujourdhui) {
  const E = inst.edition, sources = parCle(E.lieux), zones = parCle(E.zones);
  for (const [cle, t] of Object.entries(parLieu)) {
    const x = cour[cle];
    const source = Object.hasOwn(sources, cle) ? { ...sources[cle], statut_publication: "publie" } : null;
    const entree = { ...Object.fromEntries(CHAMPS_LIEU.map((k) => [k, x[k] ?? null])), zone: t.zone.length ? t.zone : x.zone ?? null,
      reperes: t.reperes.length ? t.reperes : x.reperes ?? null };
    poser(corr, "lieux", cle, verifierLieu(E, entree, source, zones), source, aujourdhui);
  }
  corr.a_rattacher.push(...aRattacher);
}

export const montrer = (v) => { // serveur._montrer
  if (Array.isArray(v)) v = v.map(String).join(", ");
  v = v === null || v === undefined || v === "" ? "—" : String(v);
  return [...v].length <= 60 ? v : [...v].slice(0, 57).join("") + "…";
};

/** serveur.importer_kml : aperçu, puis avec « appliquer » l'écriture (corrections.json, un commit). */
export async function importerKML(env, inst, e, aujourdhui) {
  const nom = String(e.fichier || "trace.kml").split(/[\\/]/).pop();
  const suffixe = (nom.match(/\.[^.]*$/) || [""])[0].toLowerCase();
  if (![".kml", ".kmz"].includes(suffixe)) throw erreur("Un fichier .kml ou .kmz exporté de Google Earth (Fichier › Exporter en fichier KML).");
  let geojson;
  try {
    const b = atob(String(e.kml).split(",").pop()), octets = new Uint8Array(b.length);
    for (let i = 0; i < b.length; i++) octets[i] = b.charCodeAt(i);
    geojson = lireKML(suffixe === ".kmz" ? await kmlDuKMZ(octets) : new TextDecoder("utf-8", { fatal: true }).decode(octets));
  } catch (err) {
    if (err instanceof RangeError && err.message.startsWith("Fichier Google Earth")) throw err;
    throw erreur(`Fichier Google Earth illisible : ${err.message}`);
  }
  const E = inst.edition;
  return commitFichiers(env, "import", [CORRECTIONS], async (t) => {
    const corr = lireCorrections(t[CORRECTIONS]);
    const cour = courants(inst, corr)[1];
    const [parLieu, aRattacher] = await planifier(E, geojson, corr, cour, inst.noms_traces, nom);
    const changements = [];
    for (const [cle, tr] of Object.entries(parLieu)) {
      const x = cour[cle], details = [];
      if (tr.zone.length && JSON.stringify(zoneVerifiee(E, tr.zone)) !== JSON.stringify(x.zone || [])) details.push(`Zone : ${(x.zone || []).length} → ${tr.zone.length} polygone(s)`);
      if (tr.reperes.length && JSON.stringify(reperesVerifies(E, tr.reperes)) !== JSON.stringify(x.reperes || [])) {
        details.push(`Repères : ${montrer((x.reperes || []).map((r) => r.nom))} → ${montrer(tr.reperes.map((r) => r.nom))}`);
      }
      if (details.length) changements.push({ genre: "lieu", action: "modifier", cle, nom: x.nom, details });
    }
    const erreurs = [];
    try { appliquerTraces(inst, parLieu, aRattacher, structuredClone(corr), cour, aujourdhui); } catch (err) {
      if (!(err instanceof RangeError)) throw err;
      erreurs.push(err.message);
    }
    const res = { changements, erreurs, a_rattacher: aRattacher.map((x) => ({ nom: x.nom || "sans nom", raison: x.raison, genre: x.geometrie.type })) };
    if (!e.appliquer) return { res };
    if (erreurs.length) throw erreur(erreurs[0]);
    appliquerTraces(inst, parLieu, aRattacher, corr, cour, aujourdhui);
    return { res: { ...res, corr }, fichiers: { [CORRECTIONS]: ecrireCorrections(corr) } };
  });
}

/** serveur.trace : un tracé à rattacher → « rattacher » à un lieu, « creer » un mouillage en brouillon, ou « ignorer ». */
export async function trace(env, inst, e, aujourdhui) {
  return commitFichiers(env, "trace", [CORRECTIONS], async (t) => {
    const corr = lireCorrections(t[CORRECTIONS]);
    const tr = corr.a_rattacher.find((x) => x.id === e.id);
    if (!tr) throw erreur("Tracé inconnu : déjà traité ?");
    const geom = tr.geometrie;
    let cle = null;
    if (e.action === "ignorer") corr.traces_ignorees.push(tr.id);
    else if (e.action === "rattacher" || e.action === "creer") {
      const cour = courants(inst, corr)[1];
      let nouvelle;
      if (e.action === "rattacher") {
        const x = Object.hasOwn(cour, e.cle ?? "") ? cour[e.cle] : null;
        if (!x) throw erreur("Lieu inconnu.");
        nouvelle = { k: x.ext_key, ...Object.fromEntries(CHAMPS_LIEU.map((k) => [k, x[k] ?? null])) };
      } else {
        const nom = String(e.nom || "").split(/\s+/).filter(Boolean).join(" ");
        if (!nom) throw erreur("Donnez un nom au nouveau mouillage.");
        const [lat, lon] = geom.type === "Polygon" ? centroide([geom.coordinates]) : [geom.coordinates[1], geom.coordinates[0]];
        const c = Math.cos(lat * Math.PI / 180);
        let proche = null, d0 = Infinity;
        for (const x of Object.values(cour)) {
          if (x.lat === null || x.lat === undefined) continue;
          const d = (x.lat - lat) ** 2 + ((x.lon - lon) * c) ** 2;
          if (d < d0) { d0 = d; proche = x; }
        }
        nouvelle = { k: null, nom, sous_type: "Point de mouillage publié", zone_key: proche.zone_key, lat, lon, coord_status: "ok",
          statut_publication: "brouillon", nature_repere: "mouillage", note: `Tracé Google Earth (${tr.fichier})` };
      }
      if (geom.type === "Polygon") nouvelle.zone = [...(nouvelle.zone || []), geom.coordinates];
      else nouvelle.reperes = [...(nouvelle.reperes || []), { nom: SANS_NOM.test(norm(tr.nom)) ? "" : tr.nom, genre: genreRepere(tr.nom),
        lon: geom.coordinates[0], lat: geom.coordinates[1] }];
      let valeurs, source;
      [cle, valeurs, source] = preparerLieu(inst, nouvelle, corr, cour);
      poser(corr, "lieux", cle, valeurs, source, aujourdhui);
      corr.rattachements[tr.id] = cle;
    } else throw erreur("Action inconnue.");
    corr.a_rattacher = corr.a_rattacher.filter((x) => x.id !== tr.id);
    return { res: { k: cle, corr }, fichiers: { [CORRECTIONS]: ecrireCorrections(corr) } };
  });
}

// ---- Lieu proposé par un membre → colonnes du fondateur (proposition.reporter) ----
const PORT = { vhf: "vhf", places: "places_visiteurs", tirant_m: "tirant_poste" };
const texteProp = (v) => (Array.isArray(v) ? v.map(String).join(";") : v === true ? "True" : v === false ? "False" : String(v));

function valeursProposition(inst, type, contenu) {
  if (type === "port_marina") {
    const port = contenu.port || {};
    const v = Object.fromEntries(Object.entries(PORT).filter(([k]) => port[k] !== null && port[k] !== undefined && port[k] !== "").map(([k, c]) => [c, texteProp(port[k])]));
    if (port.genre === "quai") v.nature = "quai";
    return v;
  }
  const champs = new Set(inst.bref.regles.mouillage.champs), v = {};
  for (const bloc of ["faits", "criteres"]) {
    for (const [c, x] of Object.entries(contenu[bloc] || {})) {
      if (champs.has(c) && !(x === null || x === undefined || x === "" || (Array.isArray(x) && !x.length))) v[c] = texteProp(x);
    }
  }
  for (const s of contenu.services || []) if (champs.has(`svc_${s}`)) v[`svc_${s}`] = "sur_place";
  return v;
}

export async function reporter(env, inst, e) {
  const cle = e.k;
  return commitFichiers(env, "reporter", [CORRECTIONS, CSV.mouillage, CSV.port], async (t) => {
    const lieu = (cle && courants(inst, lireCorrections(t[CORRECTIONS]))[1][cle]) || null;
    if (!lieu) throw erreur("Lieu inconnu.");
    const genre = lieu.type === "port_marina" ? "port" : "mouillage";
    const csv = new FichierCSV(t[CSV[genre]]);
    const ligne = colonnesFondateur(csv.ligne(cle) || {});
    let n = 0;
    const refuses = [];
    for (const [champ, valeur] of Object.entries(valeursProposition(inst, lieu.type, e.contenu && typeof e.contenu === "object" ? e.contenu : {}))) {
      if (ligne[champ]) continue;
      let v;
      try { v = colonneFondateur(inst, genre, champ, valeur, ""); } catch (err) {
        if (!(err instanceof RangeError)) throw err;
        refuses.push(champ);
        continue;
      }
      if (v) { ligne[champ] = v; n++; }
    }
    if (!n) return { res: { n, refuses } };
    poserLigne(inst, csv, genre, cle, ligne, await formulaireDu(env, inst, cle, genre));
    return { res: { n, refuses }, fichiers: { [CSV[genre]]: csv.texte() } };
  });
}
