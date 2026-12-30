// Vue « Concurrents et partenaires » (D145) en ligne : même lecture que admin/partenaires.py — node --test admin/cloudflare/partenaires.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
const { lister, lireTexteCSV } = await import("./partenaires.js");
const ICI = new URL(".", import.meta.url).pathname;
const FICHIER = `${ICI}../../data/campagne/concurrents-partenaires.csv`;
const ENTETE = "nom,type,site,apport,derniere_action,derniere_date,prochaine_action,prochaine_date,statut";

const python = (texte) => JSON.parse(execFileSync("python3", ["-c", `
import json, sys
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
import partenaires
try:
    r = partenaires.lire_texte(sys.stdin.read())
except ValueError as err:
    r = {"erreur": str(err)}
print(json.dumps(r, ensure_ascii=False))`], { input: texte }).toString());
const js = (texte) => { try { return lireTexteCSV(texte); } catch (err) { return { erreur: err.message }; } };

test("le fichier du dépôt : même résultat qu'en Python", () => {
  const texte = readFileSync(FICHIER, "utf8");
  assert.deepEqual(js(texte), python(texte));
  assert.ok(js(texte).acteurs.some((a) => a.nom === "Sailserver ApS"));
});

test("tri et refus : mêmes que Python", () => {
  for (const lignes of [["B,concurrent,,x,,,,,observe", "A,concurrent,,x,,,,2027-02-01,a_faire", "C,partenaire,,x,,,,,observe"],
    ["X,concurrent,,écrire à contact@exemple.com,,,,,observe"], ["X,ami,,x,,,,,observe"], ["X,concurrent,,x,,30/12/2026,,,observe"], ["X,concurrent,,x"]]) {
    const texte = [ENTETE, ...lignes].join("\r\n") + "\r\n";
    assert.deepEqual(js(texte), python(texte));
  }
});

test("lister lit le fichier sur main", async () => {
  let vu;
  globalThis.fetch = async (url) => { vu = url; return new Response(`${ENTETE}\r\nNavily,concurrent,,x,,,,,observe\r\n`); };
  const r = await lister({ GITHUB_JETON: "t" });
  assert.match(vu, /\/contents\/data\/campagne\/concurrents-partenaires\.csv\?ref=main$/);
  assert.equal(r.acteurs[0].nom, "Navily");
});
