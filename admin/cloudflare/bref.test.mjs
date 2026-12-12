// Lot 2b (D096) : En bref, services des ports, écarts des avis, croisés avec admin/serveur.py et etl/attributs_*.py
// sur les mêmes fichiers — node --test admin/cloudflare/bref.test.mjs (2 à 3 minutes : le Python relit les guides)
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname, RACINE = `${ICI}../../`;
if (!existsSync(`${ICI}genere/bref`)) execFileSync("python3", [`${ICI}instantane.py`]);
const INST = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));
const B = await import("./bref.js");
const F = await import("./fiches.js");
const { ecarts, ecartsAvis } = await import("./evaluation.js");
const { score } = await import("./supabase.js");
const JOUR = "2026-12-13";
const CHEMINS = { m: "data/review/attributs-mouillages.csv", p: "data/review/attributs-ports.csv", d: "data/review/descriptions.csv",
  c: "data/admin/corrections.json", a: "data/admin/arbitrages.json" };

// ---- Le Python : fichiers dans un dossier temporaire, chemins des modules détournés, date fixée ----
const PYTHON = `
import json, sys, tempfile, datetime, pathlib, importlib.util as u
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
sp = u.spec_from_file_location("adm", ${JSON.stringify(ICI + "../serveur.py")}); s = u.module_from_spec(sp); sp.loader.exec_module(s)
import attributs_mouillages as amf, attributs_ports as apf
entree = json.load(sys.stdin)
d = pathlib.Path(tempfile.mkdtemp())
CH = {"m": d / "m.csv", "p": d / "p.csv", "d": d / "d.csv", "c": d / "c.json", "a": d / "a.json"}
for k, t in entree["fichiers"].items():
    if t is not None: open(CH[k], "w", encoding="utf-8", newline="").write(t)
am, ap, spo, fa = s.attributs_mouillage, s.attributs_port, s.services_port, s.fiche_auto
am.CORRECTIONS = CH["m"]; am.corrections.__defaults__ = (CH["m"],)
ap.CORRECTIONS = spo.CORRECTIONS = CH["p"]; ap.corrections.__defaults__ = (CH["p"],); spo.corrections.__defaults__ = (CH["p"],)
fa.DESCRIPTIONS = CH["d"]; fa.lire_descriptions.__defaults__ = (CH["d"],); fa.ecrire_descriptions.__defaults__ = (CH["d"],); fa.descriptions.cache_clear()
s.corrections.FICHIER = CH["c"]; s.ARBITRAGES = CH["a"]
class Jour(datetime.date):
    @classmethod
    def today(cls): return datetime.date(2026, 12, 13)
s.corrections.date = amf.date = Jour
avis = entree.get("avis")
if avis is not None: s.evaluation.lire_avis = lambda: avis
if entree.get("normaliser"):
    amf.ecrire(am.corrections()); apf.ecrire(ap.corrections(CH["p"]), CH["p"])
res = []
for op in entree["ops"]:
    try:
        if op["route"] == "bref": res.append(s.enregistrer_bref(op["e"]))
        elif op["route"] == "lieu": res.append(s.enregistrer_lieu(op["e"]))
        elif op["route"] == "services": res.append(s.services(op["k"]))
        elif op["route"] == "ecart": res.append(s.arbitrer(op["e"]))
        elif op["route"] == "ecarts": res.append(s.ecarts_avis())
        elif op["route"] == "affiche":  # ce que le formulaire montre (attributs avec le fondateur)
            k = op["k"]
            if op["genre"] == "port":
                c = apf.connus()[k]; a = ap.attributs(k, c[2], c[3], c[1], ap.corrections(CH["p"]), nom=c[0])
            else:
                a = am.attributs(k, fa.passages().get(k), am.corrections())
            res.append({c: v for c, v in a.items() if not c.startswith("_") and isinstance(v, str)})
    except ValueError as e:
        res.append({"erreur": str(e)})
print(json.dumps({"res": res, "fichiers": {k: (open(p, encoding="utf-8", newline="").read() if p.exists() else None) for k, p in CH.items()}},
                 ensure_ascii=False, default=list))
`;
const python = (entree) => JSON.parse(execFileSync("python3", ["-c", PYTHON], { input: JSON.stringify(entree), maxBuffer: 256e6 }).toString()
  .trim().split("\n").pop()); // services_ports.run écrit « n ports dans … » avant

// ---- Le Worker : un faux GitHub (API contents et Git), les formulaires de l'instantané, un faux Supabase ----
function faux(fichiers, avisSupabase = []) {
  const depot = Object.fromEntries(Object.entries(CHEMINS).filter(([k]) => fichiers[k] !== null).map(([k, c]) => [c, fichiers[k]]));
  let enAttente = null, commits = 0;
  const ancien = globalThis.fetch;
  globalThis.fetch = async (url, o = {}) => {
    url = String(url);
    if (url.startsWith("https://supabase.test/")) return new Response(JSON.stringify(new URL(url).searchParams.get("offset") === "0" ? avisSupabase : []));
    const m = url.match(/^https:\/\/api\.github\.com\/repos\/[^/]+\/[^/]+(\/.*)$/);
    if (!m) throw new Error(`appel inattendu : ${url}`);
    const [chemin] = m[1].split("?");
    if (chemin === "/git/ref/heads/main") return Response.json({ object: { sha: `base${commits}` } });
    if (chemin.startsWith("/contents/") && !o.method) {
      const c = decodeURIComponent(chemin.slice(10));
      if (!(c in depot)) return new Response("{}", { status: 404 });
      return (o.headers || {}).Accept === "application/vnd.github.raw+json" ? new Response(depot[c])
        : Response.json({ sha: "s", content: Buffer.from(depot[c]).toString("base64") });
    }
    if (chemin.startsWith("/git/commits/")) return Response.json({ tree: { sha: "t" } });
    if (chemin === "/git/trees") { enAttente = JSON.parse(o.body).tree; return Response.json({ sha: "t2" }); }
    if (chemin === "/git/commits") return Response.json({ sha: "c" });
    if (chemin === "/git/refs/heads/main") { for (const x of enAttente) depot[x.path] = x.content; commits++; return Response.json({}); }
    throw new Error(`appel GitHub inattendu : ${o.method || "GET"} ${chemin}`);
  };
  const env = { GITHUB_JETON: "j", SUPABASE_URL: "https://supabase.test", SUPABASE_SERVICE: "s",
    ASSETS: { fetch: async (r) => new Response(readFileSync(`${ICI}genere${new URL(r.url).pathname.replace("/donnees", "")}`)) } };
  return { env, depot, commits: () => commits, fin: () => { globalThis.fetch = ancien; },
    fichiers: () => Object.fromEntries(Object.entries(CHEMINS).map(([k, c]) => [k, depot[c] ?? null])) };
}

async function js(f, ops) {
  const res = [];
  for (const op of ops) {
    try {
      if (op.route === "bref") res.push(await B.enregistrerBref(f.env, INST, structuredClone(op.e), JOUR));
      else if (op.route === "lieu") res.push((await B.enregistrerLieuServices(f.env, INST, structuredClone(op.e), F.enregistrerLieu, JOUR)).k);
      else if (op.route === "services") res.push(await B.lireServices(f.env, INST, op.k));
      else if (op.route === "ecart") res.push(await B.arbitrer(f.env, INST, structuredClone(op.e)));
      else if (op.route === "ecarts") res.push(await B.ecartsEnLigne(f.env, INST));
      else if (op.route === "affiche") res.push((await B.lireBref(f.env, INST, op.k)).valeurs);
    } catch (err) {
      if (!(err instanceof RangeError)) throw err;
      res.push({ erreur: err.message });
    }
  }
  return res;
}

const lus = Object.fromEntries(Object.entries(CHEMINS).map(([k, c]) => [k, existsSync(RACINE + c) ? readFileSync(RACINE + c, "utf-8") : null]));
const N = python({ fichiers: lus, normaliser: true, ops: [] }).fichiers; // CSV réécrits une fois par le Python : point de départ commun

const etat0 = F.etat(INST, F.lireCorrections(N.c));
const ligne = (k) => etat0.lieux.find((x) => x.k === k);
const formulaire = (x, autres = {}) => ({ k: x.k, nom: x.nom, sous_type: x.sous_type, zone_key: x.zone, lat: x.lat, lon: x.lon, coord_status: x.coord,
  note: x.note, statut_publication: x.pub, nature_repere: x.nature, zone: x.polygone, reperes: x.reperes, description: x.description, activites: x.activites, ...autres });
const idx = Object.entries(INST.bref.index);
const descs = new Set(F.lireCorrections && lus.d.split("\r\n").slice(1).map((r) => r.split(",")[0]));
const A = idx.find(([k, [g]]) => g === "mouillage" && descs.has(k) && ligne(k)?.coord === "ok" && !ligne(k).polygone.length)[0];
const P = idx.find(([k, [g]]) => g === "port" && ligne(k)?.coord === "ok")[0];
const P2 = idx.filter(([k, [g]]) => g === "port" && ligne(k)?.coord === "ok")[3][0];

test("En bref et services : mêmes réponses et mêmes fichiers que le Python, en un commit par enregistrement", async () => {
  const f = faux(N);
  try {
    const [va, vp] = await js(f, [{ route: "affiche", k: A }, { route: "affiche", k: P }]);
    // le formulaire montre les valeurs du moment, comme le codespace (hors textes dont il retire les sources citées)
    const [pa, pp] = python({ fichiers: N, ops: [{ route: "affiche", k: A, genre: "mouillage" }, { route: "affiche", k: P, genre: "port" }] }).res;
    for (const [v, p, genre] of [[va, pa, "mouillage"], [vp, pp, "port"]]) {
      for (const c of INST.bref.regles[genre].champs) if (c !== "relu" && !["statut_detail", "prix_detail"].includes(c)) assert.equal(v[c], p[c] ?? "", `${genre} ${c}`);
    }
    const l = ligne(A);
    const eA = { ...va, lat: String(l.lat), lon: String(l.lon), coord_status: "approx", description: l.description, fond: "roche",
      amarrage: "ancre;bouee?", statut_detail: "  Zone   protégée,  « 20 nœuds » ", relu: "oui", desc_terre: "Petit bourg, épicerie \"Chez Lou\"\nquai" };
    const ePort = { ...vp, svc_eau_quai: "absent", relu: "oui", surete_note: "Gardien la nuit" };
    const ops = [
      { route: "bref", e: { k: A, valeurs: eA } },
      { route: "bref", e: { k: A, valeurs: { ...eA, fond: "lave" } } },
      { route: "bref", e: { k: "nulle/part", valeurs: {} } },
      { route: "bref", e: { k: P, valeurs: ePort } },
      { route: "bref", e: { k: P, valeurs: ePort } }, // rien de changé : pas de commit
      { route: "lieu", e: formulaire(ligne(P2), { services: { essence: "", gazole: "non", eau: "oui", eau_tarif: "payant", douches: "?", douches_tarif: "", toilettes: "oui", toilettes_tarif: "gratuit" } }) },
      { route: "services", k: P2 },
      { route: "lieu", e: formulaire(ligne(P2), { services: { eau: "peut-être" } }) },
      { route: "services", k: "nulle/part" },
      { route: "affiche", k: A, genre: "mouillage" },
    ];
    const j = await js(f, ops);
    const p = python({ fichiers: N, ops });
    const sansRelus = (r) => r.map((x, i) => (ops[i].route === "affiche" ? null : x && typeof x === "object" && "relus" in x ? "relus" : x));
    assert.deepEqual(sansRelus(j), sansRelus(p.res));
    assert.equal(j[0].relus, p.res[0].relus);
    assert.equal(j[9].fond, "roche");
    assert.equal(j[9].desc_terre, "Petit bourg, épicerie \"Chez Lou\"\nquai");
    for (const k of ["m", "p", "d", "c"]) assert.equal(f.fichiers()[k], p.fichiers[k], `fichier ${k}`);
    assert.equal(f.commits(), 3); // A (CSV, descriptions, corrections en un), P, P2 (corrections + CSV des ports)
  } finally { f.fin(); }
});

test("écarts des avis : Garder, Adopter, Attendre comme serveur.arbitrer, liste à jour sans redéploiement", async () => {
  const S = score(INST);
  const pire = (genre, cle) => { const c = S.grilles[genre].criteres.find((x) => x[0] === cle); return c[3].reduce((m, v) => (S.note_valeur[`${cle}|${v}`] ?? 99) < (S.note_valeur[`${cle}|${m}`] ?? 99) ? v : m); };
  const aM = Object.entries(INST.fiches).find(([k, x]) => k !== A && x.genre === "mouillage" && x.crit.roulis && x.crit.roulis[1] > 5 && x.faits.fond && !x.faits.fond.includes("roche"))[0];
  const aP = Object.entries(INST.fiches).find(([k, x]) => k !== P && k !== P2 && x.genre === "port" && x.crit.surete && x.crit.surete[1] > 5)[0];
  const ligneSb = (id, k, criteres, faits) => ({ id, ext_key: k, note: 2, visite: "2026-11-01", cree_le: "2026-11-20T10:00:00Z", criteres, conditions: {}, faits, profils: { role: "membre" } });
  const rows = [ligneSb(1, aM, { roulis: pire("mouillage", "roulis") }, { fond: ["roche"] }), ligneSb(2, aP, { surete: pire("port", "surete") }, {})];
  const avis = {}; // trié par lieu, comme evaluation.lire_avis (export trié) et publies()
  for (const r of [...rows].sort((x, y) => (x.ext_key < y.ext_key ? -1 : 1))) (avis[r.ext_key] ||= []).push({ id: r.id, note: r.note, visite: "2026-11", confiance: false, criteres: r.criteres, conditions: {}, faits: r.faits });
  const liste = ecartsAvis({ ...S, arbitrages: {} }, avis).ecarts;
  assert.ok(liste.length >= 3, JSON.stringify(liste));
  const fait = liste.find((x) => x.k === aM && x.type === "fait"), secM = liste.find((x) => x.k === aM && x.type === "securite"), secP = liste.find((x) => x.k === aP);
  const ops = [
    { route: "ecarts" },
    { route: "ecart", e: { k: aM, cle: secM.cle, decision: "garder" } },
    { route: "ecart", e: { k: aM, cle: fait.cle, decision: "adopter" } },
    { route: "ecart", e: { k: aP, cle: secP.cle, decision: "attendre" } },
    { route: "ecart", e: { k: aM, cle: "inconnue", decision: "garder" } },
    { route: "ecart", e: { k: aM, cle: fait.cle, decision: "danser" } },
    { route: "ecart", e: { k: "nulle/part", cle: fait.cle, decision: "garder" } },
    { route: "ecarts" },
  ];
  const f = faux(N, rows);
  try {
    const j = await js(f, ops);
    const p = python({ fichiers: N, avis, ops });
    assert.deepEqual(j, p.res);
    assert.equal(j[7].ecarts.length, 0);
    for (const k of ["m", "p", "a"]) assert.equal(f.fichiers()[k], p.fichiers[k], `fichier ${k}`);
    assert.equal(f.commits(), 3);
  } finally { f.fin(); }
});
