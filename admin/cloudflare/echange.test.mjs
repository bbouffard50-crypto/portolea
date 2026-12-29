// Lot 4b (D096) : export et import d'un fichier de fiches, croisés avec serveur.exporter et serveur.importer sur les mêmes
// fichiers — node --test admin/cloudflare/echange.test.mjs (instantané : python3 instantane.py)
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname, RACINE = `${ICI}../../`;
const INST = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));
const X = await import("./echange.js");
const JOUR = "2026-12-13";
const CHEMINS = { m: "data/review/attributs-mouillages.csv", p: "data/review/attributs-ports.csv", c: "data/admin/corrections.json",
  v: "site/contenu/videos-escales.json", ph: "site/contenu/photos-escales.json" };

const PYTHON = `
import json, sys, tempfile, datetime, pathlib, importlib.util as u
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
sp = u.spec_from_file_location("adm", ${JSON.stringify(ICI + "../serveur.py")}); s = u.module_from_spec(sp); sp.loader.exec_module(s)
import attributs_mouillages as amf, attributs_ports as apf
entree = json.load(sys.stdin)
d = pathlib.Path(tempfile.mkdtemp())
CH = {k: d / k for k in ("m", "p", "c", "v", "ph")}
for k, t in entree["fichiers"].items(): open(CH[k], "w", encoding="utf-8", newline="").write(t)
am, ap, spo = s.attributs_mouillage, s.attributs_port, s.services_port
am.CORRECTIONS = CH["m"]; am.corrections.__defaults__ = (CH["m"],)
ap.CORRECTIONS = spo.CORRECTIONS = CH["p"]; ap.corrections.__defaults__ = (CH["p"],); spo.corrections.__defaults__ = (CH["p"],)
s.corrections.FICHIER = CH["c"]
s.fiche_auto.VIDEOS_VALIDEES = CH["v"]; s.fiche_auto.PHOTOS_VALIDEES = CH["ph"]
class Jour(datetime.date):
    @classmethod
    def today(cls): return datetime.date(2026, 12, 13)
s.corrections.date = Jour
n = iter(range(1, 1000)); s.corrections.nouvelle_cle = lambda: f"portolea/test{next(n):04d}"
s.etat = lambda: None; s.tableau = lambda: None
if entree.get("normaliser"):
    amf.ecrire(am.corrections()); apf.ecrire(ap.corrections(CH["p"]), CH["p"])
res = []
for op in entree["ops"]:
    try:
        if op["route"] == "export":
            r = s.exporter(set(op["cles"]) if op.get("cles") is not None else None)
        else:
            r = {k: v for k, v in s.importer(op["e"]).items() if k not in ("etat", "tableau")}
        res.append(r)
    except ValueError as e:
        res.append({"erreur": str(e)})
print(json.dumps({"res": res, "fichiers": {k: open(p, encoding="utf-8", newline="").read() for k, p in CH.items()}}, ensure_ascii=False))
`;
const python = (entree) => JSON.parse(execFileSync("python3", ["-c", PYTHON], { input: JSON.stringify(entree), maxBuffer: 1e9 }).toString().trim().split("\n").pop());

function faux(fichiers) {
  const depot = Object.fromEntries(Object.entries(CHEMINS).map(([k, c]) => [c, fichiers[k]]));
  let enAttente = null;
  const ancien = globalThis.fetch;
  globalThis.fetch = async (url, o = {}) => {
    const chemin = String(url).replace(/^https:\/\/api\.github\.com\/repos\/[^/]+\/[^/]+/, "").split("?")[0];
    if (chemin === "/git/ref/heads/main") return Response.json({ object: { sha: "b" } });
    if (chemin.startsWith("/contents/")) { const c = decodeURIComponent(chemin.slice(10)); return c in depot ? new Response(depot[c]) : new Response("{}", { status: 404 }); }
    if (chemin.startsWith("/git/commits/")) return Response.json({ tree: { sha: "t" } });
    if (chemin === "/git/trees") { enAttente = JSON.parse(o.body).tree; return Response.json({ sha: "t2" }); }
    if (chemin === "/git/commits") return Response.json({ sha: "c" });
    if (chemin === "/git/refs/heads/main") { for (const x of enAttente) depot[x.path] = x.content; return Response.json({}); }
    throw new Error(`appel inattendu : ${chemin}`);
  };
  const env = { GITHUB_JETON: "j", ASSETS: { fetch: async (r) => new Response(readFileSync(`${ICI}genere${new URL(r.url).pathname.replace("/donnees", "")}`)) } };
  return { env, fin: () => { globalThis.fetch = ancien; }, fichiers: () => Object.fromEntries(Object.entries(CHEMINS).map(([k, c]) => [k, depot[c]])) };
}

const sansDate = (x) => { const { exporte_le, ...r } = x; return r; };
const sansFiche = (x, neufs) => ({ ...x, lieux: x.lieux.map(({ fiche, ...l }) => (neufs.has(l.cle) ? { ...l, info: (({ texte_des_guides, ...i }) => i)(l.info) } : l)),
  zones: x.zones.map(({ fiche, ...z }) => z) });

const lus = Object.fromEntries(Object.entries(CHEMINS).map(([k, c]) => [k, readFileSync(RACINE + c, "utf-8")]));
const videos = JSON.parse(lus.v), idx = INST.bref.index;
const mo = Object.keys(idx).find((k) => idx[k][0] === "mouillage");
const po = Object.keys(idx).find((k) => idx[k][0] === "port");
const deux = Object.keys(videos).find((k) => videos[k].length >= 2 && idx[k]);
const zoneV = Object.keys(videos).find((k) => videos[k].length && INST.edition.zones.some((z) => z.ext_key === k));
const simple = INST.edition.lieux.find((x) => !idx[x.ext_key] && x.type === "mouillage").ext_key;
const zone = INST.edition.zones.find((z) => z.niveau === "ile").ext_key;
const CLES = [mo, po, deux, simple, zone, zoneV].filter(Boolean);
// le lieu créé par l'import se pose à côté de `mo` : une position hors des bassins de son pays est refusée (D114), et le
// premier mouillage de l'index n'est plus aux Antilles
const PRES = INST.edition.lieux.find((x) => x.ext_key === mo);

test("export : les mêmes fiches que le Python, instantané et fichiers du moment", async () => {
  const py = python({ fichiers: lus, ops: [{ route: "export", cles: CLES }] });
  const f = faux(lus);
  try {
    const j = await X.exporterTout(f.env, INST, CLES);
    assert.deepEqual(sansDate(j), sansDate(py.res[0]));
    let pire = 0, lieux = 0;
    for (let n = 0; n !== null;) { // une requête par partie : CPU de la plus lourde (10 ms permis par Cloudflare)
      for (let i = 0; i < 3; i++) await X.exporter(f.env, INST, n);
      const u = process.cpuUsage(), r = JSON.parse(await X.exporter(f.env, INST, n)), d = process.cpuUsage(u);
      pire = Math.max(pire, (d.user + d.system) / 1000);
      lieux += r.lieux.length;
      n = r.suivante;
    }
    console.log(`export complet : ${lieux} lieux, partie la plus lourde ${pire.toFixed(1)} ms de CPU (avec JSON.parse du test)`);
    assert.ok(lieux >= INST.edition.lieux.length, String(lieux));
  } finally { f.fin(); }
});

test("import JSON : mêmes aperçus, mêmes erreurs, mêmes fichiers, puis même export (hors contenu des pages)", async () => {
  const N = python({ fichiers: lus, normaliser: true, ops: [] }).fichiers;
  const base = python({ fichiers: N, ops: [{ route: "export", cles: CLES }] }).res[0];
  const L = Object.fromEntries(base.lieux.map((l) => [l.cle, l])), Z = Object.fromEntries(base.zones.map((z) => [z.cle, z]));
  const R = INST.bref.regles.mouillage, b = L[mo].bref;
  const champ = Object.keys(R.permis).find((c) => R.permis[c] && R.permis[c].length > 1 && !INST.bref.multiples.includes(c) && c !== "amarrage");
  const autre = R.permis[champ].find((v) => v !== b[champ]);
  const svc = INST.services[0][0];
  const ok = { format: "portolea-fiches", zones: [{ cle: zone, texte: "Un texte d'essai.", activites: ["plongee"].filter((x) => INST.edition.activites.some((a) => a[0] === x)) },
      ...(zoneV ? [{ cle: zoneV, videos: [] }] : [])],
    lieux: [{ cle: mo, note: "Note d'essai", bref: { [champ]: autre } },
      { cle: po, services: { [svc]: "non" } },
      ...(deux ? [{ cle: deux, videos: [...Z[deux]?.videos || L[deux].videos].reverse() }] : []),
      { cle: simple, activites: [], nom: `${L[simple].nom} bis` },
      { nom: "Anse d'essai", zone_key: L[mo].zone_key, lat: PRES.lat + 0.01, lon: PRES.lon + 0.01 },
      { cle: mo, bref: L[mo].bref }] };
  const faux_ = { format: "portolea-fiches", zones: [{ cle: "nulle/part" }], lieux: [{ cle: "inconnu/x" }, { cle: simple, services: {} },
    { cle: mo, bref: { inconnu: "x", autre: "y" } }, { nom: L[mo].nom, zone_key: L[mo].zone_key }, 3, { cle: mo, lat: 99 }] };
  const ops = [
    { route: "import", e: { contenu: "{pas du json" } },
    { route: "import", e: { contenu: JSON.stringify({ format: "autre" }) } },
    { route: "import", e: { contenu: JSON.stringify(faux_) } },
    { route: "import", e: { contenu: JSON.stringify(faux_), appliquer: true } },
    { route: "import", e: { contenu: JSON.stringify(ok) } },
    { route: "import", e: { contenu: JSON.stringify(ok), appliquer: true } },
    { route: "import", e: { contenu: JSON.stringify(ok) } }, // réimporté : plus rien, sauf le nouveau point
  ];
  const py = python({ fichiers: N, ops: [...ops, { route: "export", cles: [...CLES, "portolea/test0001", "portolea/test0002"] }] });
  const f = faux(N);
  let n = 0;
  const avant = globalThis.crypto.randomUUID;
  globalThis.crypto.randomUUID = () => `test${String(++n).padStart(4, "0")}-0000-0000-0000-000000000000`;
  try {
    const j = [];
    for (const op of ops) {
      try { const { corr, ...r } = await X.importer(f.env, INST, structuredClone(op.e), JOUR); j.push(r); } catch (err) {
        if (!(err instanceof RangeError)) throw err;
        j.push({ erreur: err.message });
      }
    }
    // une entrée qui n'est pas un objet : Python et JS n'écrivent pas la même chose (repr / JSON)
    const illisible = (r) => ({ ...r, erreurs: r.erreurs && r.erreurs.map((x) => (x.startsWith("entrée illisible") ? "entrée illisible" : x)) });
    assert.deepEqual(j.map(illisible), py.res.slice(0, ops.length).map(illisible));
    assert.ok(j[5].changements.length >= 5, JSON.stringify(j[5]));
    for (const k of ["c", "m", "p", "v"]) assert.equal(f.fichiers()[k], py.fichiers[k], k);
    const neufs = new Set(["portolea/test0001", "portolea/test0002"]);
    const je = await X.exporterTout(f.env, INST, [...CLES, ...neufs]);
    assert.deepEqual(sansFiche(sansDate(je), neufs), sansFiche(sansDate(py.res.at(-1)), neufs));
  } finally { globalThis.crypto.randomUUID = avant; f.fin(); }
});
