// Essai réel des sources d'une fiche dans l'admin en ligne : les routes de worker.js, contre GitHub, sur une branche
// jetable copiée de main (main n'est jamais écrit). Lit le CSV et l'état de la surveillance (branche donnees), ajoute une
// adresse, ne la suit plus, la suit de nouveau, la retire : un commit par geste, puis les deux CSV redeviennent ceux de
// main, octet pour octet. La branche est supprimée à la fin, même en cas d'échec.
//   node admin/cloudflare/essai_sources_en_ligne.mjs      (jeton : gh auth token, ou GITHUB_JETON)
// Ne couvre pas : Cloudflare Access, mot de passe et session (inchangés), ni les droits du jeton du Worker.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

const ICI = new URL(".", import.meta.url).pathname;
if (!existsSync(`${ICI}genere/instantane.json`)) execFileSync("python3", [`${ICI}instantane.py`]);
const INST = JSON.parse(readFileSync(`${ICI}genere/instantane.json`, "utf-8"));
const { ROUTES } = await import("./worker.js");
const { DEPOT, github } = await import("./fiches.js");

const B = `essai-sources-${Date.now()}`;
const env = { GITHUB_JETON: process.env.GITHUB_JETON || execFileSync("gh", ["auth", "token"]).toString().trim() };
const vraiFetch = globalThis.fetch;
const brut = { brut: true, headers: { Accept: "application/vnd.github.raw+json" } };
const fichier = (c, ref = B) => github(env, `/contents/${c}?ref=${ref}`, brut);
const CSV = ["data/review/sources-reference.csv", "data/review/sources-reference-recherche.csv"];

const base = (await github(env, "/git/ref/heads/main")).object.sha;
await github(env, "/git/refs", { method: "POST", body: JSON.stringify({ ref: `refs/heads/${B}`, sha: base }) });
globalThis.fetch = (url, o) => vraiFetch(String(url).replace("ref=main", `ref=${B}`).replace(/\/git\/(refs?)\/heads\/main$/, `/git/$1/heads/${B}`), o);
let etape = "début";
try {
  const avant = await Promise.all(CSV.map((c) => fichier(c)));
  const lieu = INST.edition.lieux.find((x) => avant[0].includes(`,${x.ext_key},`) && /^[\w/ -]+$/.test(x.ext_key));
  const zones = Object.fromEntries(INST.edition.zones.map((z) => [z.ext_key, z]));
  const cles = [lieu.ext_key];
  for (let z = zones[lieu.zone_key]; z; z = zones[z.parent]) cles.push(z.ext_key);
  const q = new URLSearchParams(cles.map((c) => ["cle", c]));

  etape = "lire";
  const lu = await ROUTES["GET /api/sources-lieu"](env, INST, q);
  assert.ok(lu.sources.length > 0, "aucune source lue");
  assert.ok(lu.sources.some((s) => s.vu), "aucun passage de la surveillance lu (branche donnees)");
  assert.deepEqual([...new Set(lu.sources.map((s) => s.cle))], cles.filter((c) => lu.sources.some((s) => s.cle === c)), "ordre fiche → zones → pays");

  const url = `https://essai-portolea.example/${B}`;
  const geste = async (action, attendu) => {
    etape = action;
    const r = await ROUTES["POST /api/source-lieu"](env, INST, { action, cle: lieu.ext_key, url, genre: "port", cles });
    const s = r.sources.find((x) => x.url === url);
    assert.equal(s?.statut, attendu, `${action} : statut ${s?.statut}`);
    const [sources, recherche] = await Promise.all(CSV.map((c) => fichier(c)));
    assert.equal(sources.includes(url), attendu !== undefined, `${action} : sources-reference.csv`);
    assert.equal(recherche.includes(url), attendu !== undefined, `${action} : sources-reference-recherche.csv`);
  };
  await geste("ajouter", "valide");
  await geste("ne_plus_suivre", "ecarte");
  await geste("suivre", "valide");
  await geste("retirer", undefined);

  etape = "retour à l'identique";
  const apres = await Promise.all(CSV.map((c) => fichier(c)));
  assert.equal(apres[0], avant[0]);
  assert.equal(apres[1], avant[1]);
  const commits = await github(env, `/compare/${base}...${B}`);
  assert.equal(commits.ahead_by, 4, "un commit par geste");
  console.log(`OK : ${lu.sources.length} sources lues pour « ${lieu.nom} » (${cles.length} niveaux), 4 gestes, 4 commits sur ${B}, CSV revenus à l'identique.`);
} catch (err) {
  console.error(`ÉCHEC à l'étape « ${etape} » : ${err.message}`);
  process.exitCode = 1;
} finally {
  globalThis.fetch = vraiFetch;
  await github(env, `/git/refs/heads/${B}`, { method: "DELETE", absent: true }).catch(() => {});
  console.log(`Branche ${B} supprimée (${DEPOT}).`);
}
