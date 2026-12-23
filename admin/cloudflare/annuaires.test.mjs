// Vue « Annuaires » : node --test admin/cloudflare/annuaires.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { classer, groupe } from "./annuaires.js";
import { lireCSV } from "./csv.js";

test("groupe : les préfixes de statut d'etl/annuaires.py", () => {
  assert.equal(groupe("publié le 22/12 (compte Portolea)"), "en_ligne");
  assert.equal(groupe("soumis : PR ouverte le 22/12"), "soumis");
  assert.equal(groupe("envoyé le 22/12 par e-mail (…)"), "soumis");
  assert.equal(groupe("écarté — payant sans option gratuite"), "ecartes");
  assert.equal(groupe("en attente : compte à créer par le fondateur"), "a_faire");
  assert.equal(groupe("validé (fondateur)"), "a_faire");
  assert.equal(groupe(""), "a_faire");
});

test("le vrai CSV : chaque ligne dans un groupe, chaque à-faire dit qui, champs longs écartés", () => {
  const { lignes } = lireCSV(readFileSync(new URL("../../data/campagne/annuaires.csv", import.meta.url), "utf8"));
  const g = classer(lignes);
  assert.equal(Object.values(g).flat().length, lignes.length);
  assert.ok(g.en_ligne.length >= 4 && g.soumis.length >= 5 && g.ecartes.length >= 50, JSON.stringify(Object.fromEntries(Object.entries(g).map(([k, v]) => [k, v.length]))));
  for (const x of g.a_faire) assert.ok(["toi", "Claude"].includes(x.qui), x.annuaire);
  assert.ok(g.a_faire.some((x) => x.qui === "toi") && g.a_faire.some((x) => x.qui === "Claude"));
  assert.ok(!("texte_long" in g.en_ligne[0]) && !g.a_faire[0].url_soumission.includes(" "));
});
