// Sources d'une fiche : le Worker écrit les deux CSV octet pour octet comme admin/sources_lieu.py et lit l'état de la
// surveillance comme lui — node --test admin/cloudflare/sources_lieu.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname;
const RACINE = `${ICI}../../`;
if (!existsSync(`${ICI}genere/instantane.json`)) execFileSync("python3", [`${ICI}instantane.py`]);
const INST = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));
const S = await import("./sources_lieu.js");
const F = await import("./fiches.js");
// Le fichier du moment, sa seconde moitié passée devant : il n'est pas toujours trié (etl/completer_fiches.py ajoute ses adresses
// à la fin jusqu'à l'inventaire suivant), et une adresse ajoutée doit y prendre la même place des deux côtés.
const TRIE = readFileSync(`${RACINE}data/review/sources-reference.csv`, "utf-8").split("\r\n").slice(0, -1);
const SOURCES = [TRIE[0], ...TRIE.slice(TRIE.length >> 1), ...TRIE.slice(1, TRIE.length >> 1)].join("\r\n") + "\r\n";
const RECHERCHE = readFileSync(`${RACINE}data/review/sources-reference-recherche.csv`, "utf-8");
const CORR = readFileSync(`${RACINE}data/admin/corrections.json`, "utf-8");
const ETAT = { pages: { "https://a.example/x": { intervalle: 7, echecs: 0, vu: "2026-12-14", code: 200, empreintes: ["ab"], prochain: "2026-12-21", change: "2026-12-14", v: 2 } },
  changements: [{ date: "2026-12-01", url: "https://a.example/x", fiches: [["lieu", "k", "n", "port"]], extraits: ["vieux {«}"], pertinents: 1, nouveaux: 1 },
    { date: "2026-12-14", url: "https://a.example/x", fiches: [], extraits: ["Tarif \"2026\" : é".repeat(40)], pertinents: 1, nouveaux: 1 }],
  passage: { date: "2026-12-17" } };

// Le Python sur les mêmes gestes, CSV dans un dossier temporaire.
const PYTHON = `
import json, sys, tempfile, datetime, pathlib, importlib.util as u
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
sp = u.spec_from_file_location("adm", ${JSON.stringify(ICI + "../serveur.py")}); s = u.module_from_spec(sp); sp.loader.exec_module(s)
e = json.load(sys.stdin); d = pathlib.Path(tempfile.mkdtemp())
s.sources_lieu.SOURCES, s.sources_lieu.RECHERCHE = d / "s.csv", d / "r.csv"
s.sources_lieu.SOURCES.write_bytes(e["sources"].encode()); s.sources_lieu.RECHERCHE.write_bytes(e["recherche"].encode())
class Jour(datetime.date):
    @classmethod
    def today(cls): return datetime.date(2026, 12, 18)
s.sources_lieu.date = Jour
res = []
for op in e["ops"]:
    try: s.agir_source(op); res.append(None)
    except ValueError as err: res.append(str(err))
lire = s.sources_lieu.lire(e["cles"], etat=e["etat"])
print(json.dumps({"res": res, "sources": s.sources_lieu.SOURCES.read_bytes().decode(), "recherche": s.sources_lieu.RECHERCHE.read_bytes().decode(), "lire": lire}, ensure_ascii=False))
`;

function js(ops, cles) {
  const corr = F.lireCorrections(CORR);
  let textes = { sources: SOURCES, recherche: RECHERCHE };
  const res = ops.map((op) => {
    try {
      const r = S.agirTextes(INST, corr, textes, op, "2026-12-18");
      textes = { sources: r.sources, recherche: r.recherche ?? textes.recherche };
      return null;
    } catch (err) { if (!(err instanceof RangeError)) throw err; return err.message; }
  });
  return { res, ...textes, lire: S.lireSources(textes.sources, JSON.stringify(ETAT), cles) };
}

test("mêmes fichiers et même liste que le Python", () => {
  const lieu = INST.edition.lieux.find((x) => SOURCES.includes(`,${x.ext_key},`) && /^[\w/ -]+$/.test(x.ext_key));
  const cles = [lieu.ext_key];
  const zones = Object.fromEntries(INST.edition.zones.map((z) => [z.ext_key, z]));
  for (let z = zones[lieu.zone_key]; z; z = zones[z.parent]) cles.push(z.ext_key);
  const pays = cles.at(-1), deLieu = S.lireSources(SOURCES, null, [lieu.ext_key]);
  const ops = [
    { action: "ajouter", cle: lieu.ext_key, url: "https://a.example/x", genre: "port" },
    { action: "ajouter", cle: pays, url: "https://pays.example/agenda,été", genre: "evenements" },
    { action: "ajouter", cle: lieu.ext_key, url: "https://a.example/x/", genre: "port" }, // déjà là
    { action: "ajouter", cle: "inconnue", url: "https://b.example/", genre: "port" },
    { action: "ne_plus_suivre", cle: lieu.ext_key, url: deLieu[0].url },
    { action: "retirer", cle: lieu.ext_key, url: deLieu.find((x) => x.origine !== "recherche")?.url ?? "https://absente.example/" },
    { action: "suivre", cle: lieu.ext_key, url: deLieu[0].url },
    { action: "retirer", cle: pays, url: "https://pays.example/agenda,été" },
    { action: "ne_plus_suivre", cle: lieu.ext_key, url: "https://a.example/x" },
  ];
  const p = JSON.parse(execFileSync("python3", ["-c", PYTHON],
    { input: JSON.stringify({ sources: SOURCES, recherche: RECHERCHE, ops: ops.map((o) => ({ ...o, cles })), cles, etat: ETAT }), maxBuffer: 64e6 }).toString());
  const j = js(ops, cles);
  assert.deepEqual(j.res, p.res);
  assert.equal(j.res.filter((x) => x === null).length, 6);
  assert.equal(j.sources, p.sources);
  assert.equal(j.recherche, p.recherche);
  assert.deepEqual(j.lire, p.lire);
  const x = j.lire.find((s) => s.url === "https://a.example/x");
  assert.equal(x.statut, "ecarte");
  assert.equal(x.changement.date, "2026-12-14");
  assert.equal([...x.changement.extrait].length, 300);
});

test("le Worker ne lit que les lignes de la fiche, sous les 10 ms", () => {
  const cles = [INST.edition.lieux[0].ext_key, INST.edition.lieux[0].zone_key];
  // l'état du 29/12/2026 : 1 900 pages de 600 octets (33 empreintes en moyenne), 1,1 Mo
  const page = { ...ETAT.pages["https://a.example/x"], empreintes: Array(33).fill("0123456789") };
  const etat = JSON.stringify({ ...ETAT, pages: Object.fromEntries(Array.from({ length: 3000 }, (_, i) => [`https://p${i}.example/`, page])) });
  const geste = () => {
    const t = performance.now();
    S.lireSources(SOURCES, etat, cles);
    S.agirTextes(INST, F.lireCorrections(CORR), { sources: SOURCES, recherche: RECHERCHE }, { action: "ajouter", cle: cles[0], url: "https://neuve.example/", genre: "port" }, "2026-12-18");
    return performance.now() - t;
  };
  const ms = Math.min(...Array.from({ length: 5 }, geste)); // le meilleur de 5 : un seul passage mesure aussi la charge de la machine
  assert.ok(ms < 10, `${ms} ms`);
});
