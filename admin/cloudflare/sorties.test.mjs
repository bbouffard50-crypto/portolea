// Vue « Clics » (D119) : node --test admin/cloudflare/sorties.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { lignes, lire } from "./sorties.js";

const INST = { edition: { lieux: [{ ext_key: "k1", nom: "Marigot Bay" }],
  chemins_lieux: { k1: "/fr/sainte-lucie/marigot-bay/" } } };

test("une ligne par clé, avec le nom et l'adresse de la fiche ; les clés mal formées sont ignorées", () => {
  const r = lignes([{ name: "2026-12-16|clearance|sailclear.com|sainte-lucie/marigot-bay", metadata: { n: 3 } },
    { name: "2026-12-17|reservation|marina.com|inconnue/x", metadata: { n: 1 } }, { name: "2026-12|ancienne" }], INST);
  assert.deepEqual(r, [
    { jour: "2026-12-17", type: "reservation", domaine: "marina.com", fiche: "inconnue/x", n: 1, nom: "inconnue/x", url: null },
    { jour: "2026-12-16", type: "clearance", domaine: "sailclear.com", fiche: "sainte-lucie/marigot-bay", n: 3, nom: "Marigot Bay",
      url: "/fr/sainte-lucie/marigot-bay/" }]);
});

test("lit toutes les pages de l'espace KV", async () => {
  const pages = [{ keys: [{ name: "2026-12-16|clearance|a.com|x", metadata: { n: 2 } }], list_complete: false, cursor: "c2" },
    { keys: [{ name: "2026-12-15|clearance|a.com|x", metadata: { n: 1 } }], list_complete: true }];
  const curseurs = [];
  const env = { SORTIES: { list: async (o) => { curseurs.push(o.cursor); return pages.shift(); } } };
  const r = await lire(env, INST);
  assert.deepEqual(curseurs, [undefined, "c2"]);
  assert.deepEqual(r.lignes.map((l) => [l.jour, l.n]), [["2026-12-16", 2], ["2026-12-15", 1]]);
});

test("sans l'espace KV, un message clair", async () => {
  await assert.rejects(lire({}, INST), /SORTIES/);
});
