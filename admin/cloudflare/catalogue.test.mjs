// Tout lieu publié sur le site se retrouve dans la liste des lieux de l'admin en ligne (/api/etat), sous son nom corrigé et avec
// l'adresse de sa page. Le 16/12/2026, « Clifton – Bougainvilla Dock » (ajouté le 15/12) manquait : l'instantané de l'admin
// date de son dernier déploiement (copier.sh), et un lieu absent de l'instantané n'a pas de ligne même si corrections.json
// le renomme. Ce test refait l'instantané des lieux depuis le dépôt : node --test admin/cloudflare/catalogue.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { etatTexte, lireCorrections } from "./fiches.js";

const ICI = new URL(".", import.meta.url).pathname;
const edition = JSON.parse(execFileSync("python3", ["-c",
  "import json, sys, instantane as i; sys.stdout.write(json.dumps(i.edition(i.serveur.donnees.charger()), ensure_ascii=False))"],
  { cwd: ICI, maxBuffer: 1 << 28, encoding: "utf-8" }));
const corr = lireCorrections(readFileSync(`${ICI}../../data/admin/corrections.json`, "utf-8"));
const lignes = JSON.parse(etatTexte({ edition, site: "https://portolea.com", services: [] }, corr)).lieux;
const parCle = new Map(lignes.map((x) => [x.k, x]));

test("chaque page de lieu du site a sa ligne dans l'admin, avec son adresse", () => {
  const manquants = Object.entries(edition.chemins_lieux).filter(([k, url]) => parCle.get(k)?.url !== url).map(([k]) => k);
  assert.ok(Object.keys(edition.chemins_lieux).length > 1000);
  assert.deepEqual(manquants, []);
});

test("Clifton – Bougainvilla Dock (Union Island) se trouve par son nom", () => {
  const x = lignes.find((l) => l.nom === "Clifton – Bougainvilla Dock");
  assert.ok(x, "absent de la liste de l'admin");
  assert.equal(x.k, "guides-gp-vc-gd/grenadines-1-bequia-union.md/Clifton : Bougainvilla Dock");
  assert.equal(x.type, "port_marina");
  assert.equal(x.pub, "publie");
  assert.equal(x.url, "/fr/saint-vincent-et-les-grenadines/union-island/clifton-bougainvilla-dock/");
});
