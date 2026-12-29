// Lot 4a (D096) : import KML/KMZ, tracés à rattacher, lieu proposé, croisés avec admin/serveur.py, etl/zones_mouillages.py et
// admin/proposition.py sur les mêmes fichiers — node --test admin/cloudflare/traces.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname, RACINE = `${ICI}../../`;
if (!existsSync(`${ICI}genere/bref`)) execFileSync("python3", [`${ICI}instantane.py`]);
const INST = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));
const T = await import("./traces.js");
const F = await import("./fiches.js");
const JOUR = "2026-12-13";
const CHEMINS = { m: "data/review/attributs-mouillages.csv", p: "data/review/attributs-ports.csv", c: "data/admin/corrections.json" };

const PYTHON = `
import json, sys, tempfile, datetime, pathlib, importlib.util as u
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
sp = u.spec_from_file_location("adm", ${JSON.stringify(ICI + "../serveur.py")}); s = u.module_from_spec(sp); sp.loader.exec_module(s)
import attributs_mouillages as amf, attributs_ports as apf, proposition
entree = json.load(sys.stdin)
d = pathlib.Path(tempfile.mkdtemp())
CH = {"m": d / "m.csv", "p": d / "p.csv", "c": d / "c.json"}
for k, t in entree["fichiers"].items(): open(CH[k], "w", encoding="utf-8", newline="").write(t)
am, ap, spo = s.attributs_mouillage, s.attributs_port, s.services_port
am.CORRECTIONS = CH["m"]; am.corrections.__defaults__ = (CH["m"],)
ap.CORRECTIONS = spo.CORRECTIONS = CH["p"]; ap.corrections.__defaults__ = (CH["p"],); spo.corrections.__defaults__ = (CH["p"],)
s.corrections.FICHIER = CH["c"]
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
        r = {"import": s.importer, "trace": s.trace, "reporter": proposition.reporter}[op["route"]](op["e"])
        if isinstance(r, dict): r = {k: v for k, v in r.items() if k not in ("etat", "tableau")}
        res.append(r)
    except ValueError as e:
        res.append({"erreur": str(e)})
print(json.dumps({"res": res, "fichiers": {k: open(p, encoding="utf-8", newline="").read() for k, p in CH.items()}}, ensure_ascii=False))
`;
const python = (entree) => JSON.parse(execFileSync("python3", ["-c", PYTHON], { input: JSON.stringify(entree), maxBuffer: 256e6 }).toString().trim().split("\n").pop());

function faux(fichiers) {
  const depot = Object.fromEntries(Object.entries(CHEMINS).map(([k, c]) => [c, fichiers[k]]));
  let enAttente = null, commits = 0;
  const ancien = globalThis.fetch;
  globalThis.fetch = async (url, o = {}) => {
    const chemin = String(url).replace(/^https:\/\/api\.github\.com\/repos\/[^/]+\/[^/]+/, "").split("?")[0];
    if (chemin === "/git/ref/heads/main") return Response.json({ object: { sha: `b${commits}` } });
    if (chemin.startsWith("/contents/")) { const c = decodeURIComponent(chemin.slice(10)); return c in depot ? new Response(depot[c]) : new Response("{}", { status: 404 }); }
    if (chemin.startsWith("/git/commits/")) return Response.json({ tree: { sha: "t" } });
    if (chemin === "/git/trees") { enAttente = JSON.parse(o.body).tree; return Response.json({ sha: "t2" }); }
    if (chemin === "/git/commits") return Response.json({ sha: "c" });
    if (chemin === "/git/refs/heads/main") { for (const x of enAttente) depot[x.path] = x.content; commits++; return Response.json({}); }
    throw new Error(`appel inattendu : ${chemin}`);
  };
  const env = { GITHUB_JETON: "j", ASSETS: { fetch: async (r) => new Response(readFileSync(`${ICI}genere${new URL(r.url).pathname.replace("/donnees", "")}`)) } };
  return { env, commits: () => commits, fin: () => { globalThis.fetch = ancien; }, fichiers: () => Object.fromEntries(Object.entries(CHEMINS).map(([k, c]) => [k, depot[c]])) };
}

async function js(f, ops) {
  let n = 0;
  const avant = globalThis.crypto.randomUUID;
  globalThis.crypto.randomUUID = () => `test${String(++n).padStart(4, "0")}-0000-0000-0000-000000000000`;
  const res = [];
  try {
    for (const op of ops) {
      try {
        const e = structuredClone(op.e);
        let r = op.route === "import" ? await T.importerKML(f.env, INST, e, JOUR) : op.route === "trace" ? await T.trace(f.env, INST, e, JOUR) : await T.reporter(f.env, INST, e);
        if (r && r.corr) { const { corr, ...reste } = r; r = reste; }
        res.push(r);
      } catch (err) {
        if (!(err instanceof RangeError)) throw err;
        res.push({ erreur: err.message });
      }
    }
  } finally { globalThis.crypto.randomUUID = avant; }
  return res;
}

const lus = Object.fromEntries(Object.entries(CHEMINS).map(([k, c]) => [k, readFileSync(RACINE + c, "utf-8")]));
const N = python({ fichiers: lus, normaliser: true, ops: [] }).fichiers;
const etat0 = F.etat(INST, F.lireCorrections(N.c));
const dataURL = (texte, type = "application/vnd.google-earth.kml+xml") => `data:${type};base64,${Buffer.from(texte).toString("base64")}`;

// un KML réel, un sommet déplacé (le tracé change donc d'empreinte et redevient une zone à poser), et un KML fabriqué
const reel = readFileSync(`${RACINE}data/raw/caraibes/traces/2026-11-24-martinique-2.kml`, "utf-8");
const bouge = reel.replace(/(<coordinates>\s*)(-?\d+\.\d+)/, (_, a, x) => `${a}${(Number(x) + 0.0001).toFixed(7)}`);
const m = etat0.lieux.find((x) => x.type === "mouillage" && x.coord === "ok" && x.lat > 12 && x.lat < 18 && !x.polygone.length);
const p = (lon, lat) => `${lon},${lat},0`;
const fabrique = `<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Essai</name>
<Placemark><name>${m.nom.replace(/&/g, "&amp;")}</name><Polygon><outerBoundaryIs><LinearRing><coordinates>
${p(m.lon - 0.001, m.lat - 0.001)} ${p(m.lon + 0.001, m.lat - 0.001)} ${p(m.lon + 0.001, m.lat + 0.001)} ${p(m.lon - 0.001, m.lat - 0.001)}
</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>
<Placemark><name>Ponton du bourg</name><Point><coordinates>${p(m.lon + 0.002, m.lat)}</coordinates></Point></Placemark>
<Placemark><name>Polygone sans titre</name><Polygon><outerBoundaryIs><LinearRing><coordinates>
${p(-61.01, 14.41)} ${p(-61.003, 14.41)} ${p(-61.003, 14.42)}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>
<Placemark><name><![CDATA[Bouée & corps-mort d'Ailleurs]]></name><Point><coordinates>${p(-61.05, 14.45)}</coordinates></Point></Placemark>
<Placemark><name>Mouillage Nulle Part</name><Point><coordinates>${p(-61.06, 14.46)}</coordinates></Point></Placemark>
</Document></kml>`;
// hors de tous les bassins : chaque axe est contrôlé seul, et 10° E, 50° N passe depuis les bassins de D114 (longitude de la
// Méditerranée, latitude de l'Atlantique) ; aucun bassin ne monte à 85° N
const hors = fabrique.replace(`${p(-61.06, 14.46)}`, `${p(10, 85)}`);

test("import KML et KMZ, puis tracés à rattacher : mêmes aperçus, mêmes erreurs, même fichier que le Python", async () => {
  const zip = execFileSync("python3", ["-c", "import sys,zipfile,io,base64;b=io.BytesIO();z=zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED);z.writestr('doc.kml',sys.stdin.read());z.close();print(base64.b64encode(b.getvalue()).decode())"],
    { input: bouge }).toString().trim();
  const ops = [
    { route: "import", e: { kml: dataURL(reel), fichier: "martinique-2.kml" } },
    { route: "import", e: { kml: `data:application/vnd.google-earth.kmz;base64,${zip}`, fichier: "bouge.kmz" } },
    { route: "import", e: { kml: dataURL(hors), fichier: "hors.kml", appliquer: true } },
    { route: "import", e: { kml: dataURL("pas du xml"), fichier: "x.kml" } },
    { route: "import", e: { kml: dataURL(fabrique), fichier: "notes.txt" } },
    { route: "import", e: { kml: dataURL(fabrique), fichier: "essai.kml" } },
    { route: "import", e: { kml: `data:application/vnd.google-earth.kmz;base64,${zip}`, fichier: "bouge.kmz", appliquer: true } },
    { route: "import", e: { kml: dataURL(fabrique), fichier: "essai.kml", appliquer: true } },
    { route: "import", e: { kml: dataURL(fabrique), fichier: "essai.kml" } }, // réimporté : rien de nouveau
  ];
  const f = faux(N);
  try {
    const j = await js(f, ops);
    const py = python({ fichiers: N, ops });
    const sansMessage = (r) => r.map((x, i) => (i === 3 && x.erreur ? x.erreur.startsWith("Fichier Google Earth illisible") : x)); // message du lecteur XML : propre à chacun
    assert.deepEqual(sansMessage(j), sansMessage(py.res));
    assert.ok(j[5].changements.length >= 1 && j[5].a_rattacher.length === 4, JSON.stringify(j[5]));
    assert.equal(f.fichiers().c, py.fichiers.c);
    // les tracés à rattacher que l'import vient de poser : rattacher, créer, écarter
    const ids = F.lireCorrections(py.fichiers.c).a_rattacher.filter((t) => t.fichier === "essai.kml").map((t) => t.id);
    const ops2 = [
      { route: "trace", e: { id: ids[0], action: "creer", nom: "  Anse   d'essai " } },
      { route: "trace", e: { id: ids[1], action: "rattacher", cle: m.k } },
      { route: "trace", e: { id: ids[2], action: "creer", nom: "" } },
      { route: "trace", e: { id: ids[2], action: "danser" } },
      { route: "trace", e: { id: ids[2], action: "ignorer" } },
      { route: "trace", e: { id: ids[2], action: "ignorer" } },
      { route: "trace", e: { id: "inconnu", action: "rattacher", cle: "nulle/part" } },
    ];
    const f2 = faux(py.fichiers);
    try {
      const j2 = await js(f2, ops2);
      const p2 = python({ fichiers: py.fichiers, ops: ops2 });
      assert.deepEqual(j2, p2.res);
      assert.equal(f2.fichiers().c, p2.fichiers.c);
    } finally { f2.fin(); }
  } finally { f.fin(); }
});

test("lieu proposé par un membre : ses valeurs vont dans les colonnes vides du fondateur, comme proposition.reporter", async () => {
  const mo = Object.entries(INST.bref.index).find(([, [g]]) => g === "mouillage")[0];
  const po = Object.entries(INST.bref.index).find(([, [g]]) => g === "port")[0];
  const ops = [
    { route: "reporter", e: { k: mo, contenu: { faits: { fond: ["sable", "herbier"], capacite: "petite", profondeur: 4.0, inconnu: "x", amarrage: "dirigeable" },
      criteres: { roulis: "calme", eau: "" }, services: ["boulangerie", "teleportation"], conditions: { force: "calme" } } } },
    { route: "reporter", e: { k: po, contenu: { port: { vhf: 9, places: 12.0, tirant_m: 2.5, genre: "quai", telephone: "+596" } } } },
    { route: "reporter", e: { k: mo, contenu: {} } },
    { route: "reporter", e: { k: "nulle/part", contenu: {} } },
  ];
  const f = faux(N);
  try {
    const j = await js(f, ops);
    const py = python({ fichiers: N, ops });
    assert.deepEqual(j, py.res);
    for (const k of ["m", "p"]) assert.equal(f.fichiers()[k], py.fichiers[k], k);
    assert.equal(f.commits(), 2);
  } finally { f.fin(); }
});
