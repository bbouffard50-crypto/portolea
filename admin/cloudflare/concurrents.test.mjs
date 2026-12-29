// Vue « Concurrents » en ligne : même texte que admin/concurrents.py, octet pour octet — node --test admin/cloudflare/concurrents.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { agirListe, ecrireListe, lireListe, verifierMention } from "./concurrents.js";

const ICI = new URL(".", import.meta.url).pathname;
const VRAI = readFileSync(new URL("../../data/campagne/concurrents.json", import.meta.url), "utf8");
const MENTION = { date: "2026-12-22", source: "Grenada Cruisers", auteur: "Ian W.", citation: "SailClear has all crew passport details",
  url: "https://www.facebook.com/groups/1404986086293180/posts/27936290316069396/" };
const ENTREE = { id: "sailclear", nom: "SailClear", url: "https://www.sailclear.com", type: "outil officiel", couverture: ["Caraïbes"],
  modele: "gratuit", forces: ["Pré-déclaration unique"], faiblesses: [], position_portolea: "Portolea y renvoie." };

function python(texte, entree) {
  return execFileSync("python3", ["-c", `import sys, json; sys.path.insert(0, ${JSON.stringify(ICI + "..")}); import concurrents
from datetime import date
e = json.load(sys.stdin); print(concurrents.agir_texte(e["texte"], e["entree"], date(2026, 12, 23))[0], end="")`],
  { input: JSON.stringify({ texte, entree }) }).toString();
}

test("chaque geste écrit le même texte que le Python", () => {
  const gestes = [
    { action: "enregistrer", concurrent: ENTREE },
    { action: "enregistrer", concurrent: { ...ENTREE, id: "windy", nom: "Windy", type: "météo", modele: "", couverture: ["monde", "Caraïbes"], forces: [" A ", "", "B"] } },
    { action: "mention", id: "windy", mention: MENTION },
    { action: "mention", id: "windy", mention: { ...MENTION, date: "2026-12-24", citation: "plus récente", auteur: "", url: "" } },
    { action: "mention", id: "windy", mention: { ...MENTION, date: "2026-12-20", citation: "plus ancienne" } },
    { action: "mention", id: "windy", index: 2, mention: { ...MENTION, date: "2026-12-21", citation: "remplacée — « guillemets » et \\ barre" } },
    { action: "enregistrer", concurrent: { ...ENTREE, nom: "SailClear (eSeaClear)", position_portolea: "Changé." } },
  ];
  let js = "[]", py = "[]";
  for (const g of gestes) {
    js = ecrireListe(agirListe(lireListe(js), g, "2026-12-23"));
    py = python(py, g);
    assert.equal(js, py, JSON.stringify(g));
  }
  const l = lireListe(js);
  assert.deepEqual(l.map((c) => c.id), ["windy", "sailclear"]);
  assert.deepEqual(l[0].mentions.map((m) => m.citation.split(" ")[0]), ["plus", "SailClear", "remplacée"]);
  assert.equal(l[1].mentions.length, 0);
});

test("refus : citation longue, nom complet, type inconnu, mention ou concurrent inconnus", () => {
  const seize = Array(16).fill("mot").join(" ");
  assert.throws(() => verifierMention({ ...MENTION, citation: seize }), /15 mots au plus \(16\)/);
  assert.throws(() => verifierMention({ ...MENTION, auteur: "Ian Wilson" }), /prénom et initiale/);
  assert.equal(verifierMention({ ...MENTION, auteur: "Marc-André J." }).auteur, "Marc-André J.");
  const l = lireListe(ecrireListe(agirListe([], { action: "enregistrer", concurrent: ENTREE }, "2026-12-23")));
  assert.throws(() => agirListe(l, { action: "enregistrer", concurrent: { ...ENTREE, type: "forum" } }, "2026-12-23"), /Type/);
  assert.throws(() => agirListe(l, { action: "mention", id: "sailclear", index: 3, mention: MENTION }, "2026-12-23"), /Mention inconnue/);
  assert.throws(() => agirListe(l, { action: "mention", id: "navily", mention: MENTION }, "2026-12-23"), /Concurrent inconnu/);
  assert.throws(() => agirListe(l, { action: "supprimer" }, "2026-12-23"), /Action inconnue/);
});

test("le vrai fichier : lisible, trié, en forme canonique", () => {
  const l = lireListe(VRAI);
  assert.ok(l.length >= 12);
  assert.equal(l[0].id, "sailclear");
  assert.equal(ecrireListe(l), VRAI);
});
