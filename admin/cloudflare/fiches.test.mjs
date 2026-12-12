// Lot 2a (D096) : édition des fiches croisée avec admin/serveur.py et etl/corrections.py — node --test admin/cloudflare/fiches.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname;
if (!existsSync(`${ICI}genere/instantane.json`)) execFileSync("python3", [`${ICI}instantane.py`]);
const INST = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));
const F = await import("./fiches.js");
const CORR = readFileSync(`${ICI}../../data/admin/corrections.json`, "utf-8");
const JOUR = "2026-12-12";

// Le Python sur les mêmes opérations : corrections dans un fichier temporaire, date et nouvelle clé fixées.
const PYTHON = `
import json, sys, tempfile, datetime, pathlib, importlib.util as u
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
sp = u.spec_from_file_location("adm", ${JSON.stringify(ICI + "../serveur.py")}); s = u.module_from_spec(sp); sp.loader.exec_module(s)
entree = json.load(sys.stdin)
d = tempfile.mkdtemp(); f = pathlib.Path(d) / "corrections.json"; f.write_text(entree["corr"], encoding="utf-8")
s.corrections.FICHIER = f
class Jour(datetime.date):
    @classmethod
    def today(cls): return datetime.date(2026, 12, 12)
s.corrections.date = Jour
n = iter(range(1, 1000)); s.corrections.nouvelle_cle = lambda: f"portolea/test{next(n):04d}"
res = []
for op in entree["ops"]:
    try:
        if op["route"] == "lignes":  # enregistrer_lignes sans etat() ni tableau() (lents), même logique
            zones, lieux_src = s.sources(); zc, lc = s.imp.load(); lc, zc = {x["ext_key"]: x for x in lc}, {z["ext_key"]: z for z in zc}
            corr = s.corrections.lire(); a, err = [], []
            for rub, lignes in (("lieux", op["e"].get("lieux", [])), ("zones", op["e"].get("zones", []))):
                for l in lignes:
                    try: a.append((rub, *(s.preparer_lieu(l, zones, lieux_src, corr, lc) if rub == "lieux" else s.preparer_zone(l, zones, zc))))
                    except ValueError as e: err.append(f"{l.get('nom') or l.get('k')} : {e}")
            if err: raise ValueError(" ".join(err))
            for rub, k, v, src in a: s.corrections.poser(corr, rub, k, v, src)
            s.corrections.ecrire(corr); res.append(len(a))
        else:
            res.append({"lieu": s.enregistrer_lieu, "zone": s.enregistrer_zone}[op["route"]](op["e"]))
    except ValueError as e:
        res.append({"erreur": str(e)})
etat = s.etat() if entree.get("etat") else None
print(json.dumps({"res": res, "corr": f.read_text(encoding="utf-8"), "etat": etat}, ensure_ascii=False))
`;
const python = (corr, ops, avecEtat = false) => JSON.parse(execFileSync("python3", ["-c", PYTHON],
  { input: JSON.stringify({ corr, ops, etat: avecEtat }), maxBuffer: 64e6 }).toString());

function js(corrTexte, ops) {
  let n = 0;
  const avant = globalThis.crypto.randomUUID;
  globalThis.crypto.randomUUID = () => `test${String(++n).padStart(4, "0")}-0000-0000-0000-000000000000`;
  const corr = F.lireCorrections(corrTexte), res = [];
  try {
    for (const op of ops) {
      const copie = structuredClone(corr);
      try {
        const r = { lieu: F.enregistrerLieu, zone: F.enregistrerZone, lignes: F.enregistrerLignes }[op.route](INST, copie, structuredClone(op.e), JOUR);
        Object.assign(corr, copie);
        res.push(r);
      } catch (err) {
        if (!(err instanceof RangeError)) throw err;
        res.push({ erreur: err.message });
      }
    }
  } finally { globalThis.crypto.randomUUID = avant; }
  return { res, corr: F.ecrireCorrections(corr), etat: F.etat(INST, corr) };
}

// Un lieu tel que le formulaire l'envoie (admin.js, enregistrerLieu)
const etat0 = F.etat(INST, F.lireCorrections(CORR));
const formulaire = (x, autres = {}) => ({ k: x.k, nom: x.nom, sous_type: x.sous_type, zone_key: x.zone, lat: x.lat, lon: x.lon, coord_status: x.coord,
  note: x.note, statut_publication: x.pub, nature_repere: x.nature, zone: x.polygone, reperes: x.reperes, description: x.description, activites: x.activites, ...autres });
const mouillage = etat0.lieux.find((x) => x.type === "mouillage" && x.coord === "ok" && !x.modifie_le);
const port = etat0.lieux.find((x) => x.type === "port_marina" && x.coord === "ok" && !x.modifie_le);
const corrige = etat0.lieux.find((x) => x.modifie_le && x.type === "mouillage" && x.coord === "ok");
const ile = etat0.zones.find((z) => z.niveau === "ile" && etat0.zones.some((p) => p.k === z.parent && p.niveau !== "pays"));
const pays = etat0.zones.find((z) => z.niveau === "pays");
const source = INST.edition.lieux.find((x) => x.ext_key === corrige.k);

const OPS = [
  { route: "lieu", e: formulaire(mouillage, { nom: `  ${mouillage.nom} (relu)  `, note: "Vu le 12/12", activites: ["snorkeling", "plongee"] }) },
  { route: "lieu", e: formulaire(mouillage, { zone: [[[-61.0, 14.4], [-61.01, 14.4], [-61.01, 14.41], [-61.0, 14.4]]], nature_repere: "mouillage" }) },
  { route: "lieu", e: formulaire(port, { reperes: [{ nom: "Ponton du bourg", lon: port.lon, lat: port.lat }, { nom: "Épave du Roraima", lon: "-61.2", lat: "14.6" },
    { nom: "", genre: "plage", lon: -61.3, lat: 14.5 }], description: "Quai d’accueil." }) },
  { route: "lieu", e: formulaire(corrige, { nom: source.nom, sous_type: source.sous_type, lat: source.lat, lon: source.lon, coord_status: source.coord_status,
    note: source.note, statut_publication: "publie", zone_key: source.zone_key, nature_repere: "", zone: [], reperes: [], description: "", activites: [] }) },
  { route: "lieu", e: { nom: "Nouveau mouillage", sous_type: etat0.types.find((t) => t[1] === "mouillage")[0], zone_key: mouillage.zone, coord_status: "nc",
    statut_publication: "brouillon", ponton: [-61.1, 14.5] } },
  { route: "lieu", e: formulaire(mouillage, { lat: 95 }) },
  { route: "lieu", e: formulaire(mouillage, { lat: "95.5" }) },
  { route: "lieu", e: formulaire(mouillage, { lat: "" }) },
  { route: "lieu", e: formulaire(mouillage, { nom: "   " }) },
  { route: "lieu", e: formulaire(mouillage, { nom: "é".repeat(151) }) },
  { route: "lieu", e: formulaire(mouillage, { sous_type: "Sous-marin" }) },
  { route: "lieu", e: formulaire(mouillage, { zone_key: "constructor" }) },
  { route: "lieu", e: formulaire(mouillage, { activites: ["ski"] }) },
  { route: "lieu", e: formulaire(mouillage, { coord_status: "peut-etre" }) },
  { route: "lieu", e: formulaire(mouillage, { zone: [[-61, 14.4], [-61.01, 14.4]] }) },
  { route: "lieu", e: formulaire(mouillage, { reperes: [{ nom: "x", genre: "volcan", lon: -61, lat: 14 }] }) },
  { route: "lieu", e: { ...formulaire(mouillage), k: "inconnu/1" } },
  { route: "zone", e: { k: ile.k, nom: `${ile.nom} (île)`, parent: ile.parent, texte: "Une île.", activites: ["plage"] } },
  { route: "zone", e: { k: ile.k, nom: ile.nom, parent: pays.k === ile.pays ? "inconnue" : pays.k } },
  { route: "zone", e: { k: pays.k, nom: "Autre nom", texte: "Le pays." } },
  { route: "zone", e: { k: "nulle/part" } },
  { route: "lignes", e: { lieux: [formulaire(port, { note: "Ligne 1" }), formulaire(mouillage, { lat: 1 })], zones: [{ k: ile.k, nom: "" }] } },
  { route: "lignes", e: { lieux: [formulaire(port, { note: "Ligne 1", statut_publication: "brouillon" })], zones: [{ k: ile.k, nom: "Île relue", parent: ile.parent }] } },
];

test("éditions : mêmes réponses et même fichier de corrections que le Python, octet pour octet", () => {
  const j = js(CORR, OPS), p = python(CORR, OPS, true);
  assert.deepEqual(j.res, p.res);
  if (j.corr !== p.corr) { const i = [...j.corr].findIndex((c, n) => c !== p.corr[n]); assert.fail(JSON.stringify([j.corr.slice(i - 300, i + 80), p.corr.slice(i - 300, i + 80)])); }
  assert.deepEqual({ ...j.etat, site: null, services: null }, { ...p.etat, site: null, services: null });
  assert.ok(j.res.filter((r) => r && r.erreur).length >= 12, "les refus sont couverts");
});

test("etat() sans modification : le même que le Python, et etatTexte() (rapide) le même que etat()", () => {
  assert.deepEqual(JSON.parse(F.etatTexte(INST, F.lireCorrections(CORR))), etat0);
  const p = python(CORR, [], true);
  assert.deepEqual({ ...etat0, site: null, services: null }, { ...p.etat, site: null, services: null }); // services : lot 2b
});

test("le fichier relu puis réécrit sans changement reste identique (pas de commit vide)", () => {
  const canon = F.ecrireCorrections(F.lireCorrections(CORR));
  assert.equal(F.ecrireCorrections(F.lireCorrections(canon)), canon);
  const py = execFileSync("python3", ["-c", "import json,sys;print(json.dumps(json.loads(sys.stdin.read()),ensure_ascii=False,indent=1,sort_keys=True))"], { input: CORR }).toString();
  assert.equal(canon, py);
});

test("GitHub : lecture, commit avec le sha lu, nouvel essai après un conflit", async () => {
  let fichier = F.ecrireCorrections(F.lireCorrections(CORR)), sha = "s1", conflits = 1;
  const commits = [];
  globalThis.fetch = async (url, o = {}) => {
    assert.match(String(url), /^https:\/\/api\.github\.com\/repos\/bbouffard50-crypto\/portolea\/contents\/data\/admin\/corrections\.json/);
    assert.equal(o.headers.Authorization, "Bearer jeton");
    assert.ok(o.headers["User-Agent"]);
    if (!o.method) return new Response(JSON.stringify({ sha, content: Buffer.from(fichier).toString("base64").replace(/(.{60})/g, "$1\n") }));
    const corps = JSON.parse(o.body);
    if (conflits-- > 0) { sha = "s2"; return new Response("{}", { status: 409 }); } // quelqu'un a poussé entre-temps
    assert.equal(corps.sha, sha);
    assert.equal(corps.branch, "main");
    fichier = Buffer.from(corps.content, "base64").toString();
    commits.push(corps.message);
    sha = "s3";
    return new Response("{}");
  };
  const env = { GITHUB_JETON: "jeton" };
  const { res } = await F.modifier(env, "lieu", (c) => F.enregistrerLieu(INST, c, formulaire(mouillage, { note: "Après conflit" }), JOUR));
  assert.equal(res, mouillage.k);
  assert.deepEqual(commits, ["Admin en ligne : lieu"]);
  assert.equal(F.lireCorrections(fichier).lieux[mouillage.k].note, "Après conflit");
  await F.modifier(env, "lieu", (c) => F.enregistrerLieu(INST, c, formulaire(mouillage, { note: "Après conflit" }), JOUR));
  assert.equal(commits.length, 1, "rien de changé : pas de commit");
});

test("routes du Worker : /api/etat lu sur GitHub, /api/lieu commité, services refusés, /api/tableau servi tel quel", async () => {
  let fichier = CORR, commits = 0;
  const ancien = globalThis.fetch;
  globalThis.fetch = async (url, o = {}) => {
    if (String(url).startsWith("https://api.github.com/")) {
      if (!o.method) return new Response(JSON.stringify({ sha: "s", content: Buffer.from(fichier).toString("base64") }));
      fichier = Buffer.from(JSON.parse(o.body).content, "base64").toString(); commits++;
      return new Response("{}");
    }
    return ancien(url, o);
  };
  // les routes elles-mêmes, sans Access ni session (worker.test.mjs teste ces verrous)
  const env = { GITHUB_JETON: "j", ASSETS: { fetch: async () => new Response('{"lieux":{},"zones":{}}') } };
  const routes = (await import("./worker.js")).ROUTES;
  const e = JSON.parse(await (await routes["GET /api/etat"](env, INST)).text());
  assert.equal(e.lieux.length, etat0.lieux.length);
  const r = JSON.parse(await (await routes["POST /api/lieu"](env, INST, formulaire(port, { note: "Par le Worker" }))).text());
  assert.equal(r.k, port.k);
  assert.equal(r.etat.lieux.find((x) => x.k === port.k).note, "Par le Worker");
  assert.equal(commits, 1);
  await assert.rejects(routes["POST /api/lieu"](env, INST, formulaire(port, { services: { eau: "oui" } })), /lot 2b/);
  assert.equal(await (await routes["GET /api/tableau"](env)).text(), '{"lieux":{},"zones":{}}');
  globalThis.fetch = ancien;
});
