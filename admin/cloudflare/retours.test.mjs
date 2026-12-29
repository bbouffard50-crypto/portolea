// Vue « Retours » (D143) en ligne : mêmes requêtes Supabase et mêmes réponses que admin/retours.py —
// node --test admin/cloudflare/retours.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
const { lister, enregistrer } = await import("./retours.js");
const ICI = new URL(".", import.meta.url).pathname;
const ENV = { SUPABASE_URL: "https://x.supabase.co", SUPABASE_SERVICE: "service-test" };
const ID = "11111111-1111-1111-1111-111111111111";

const PYTHON = `
import json, sys
sys.path.insert(0, ${JSON.stringify(ICI + "..")})
import retours
entree = json.load(sys.stdin)
appels = []
def appeler(chemin, methode="GET", corps=None, prefer=None, config=None):
    appels.append([methode, chemin, corps, prefer])
    return entree["reponse"]
retours.moderation.appeler = appeler
try:
    r = retours.lister({}) if entree["e"] is None else retours.enregistrer(entree["e"], {})
except ValueError as err:
    r = {"erreur": str(err)}
print(json.dumps({"r": r, "appels": appels}, ensure_ascii=False))
`;

async function js(e, reponse) {
  const appels = [];
  globalThis.fetch = async (url, o) => {
    appels.push([o.method, url.replace(ENV.SUPABASE_URL, ""), o.body === undefined ? null : JSON.parse(o.body), o.headers.Prefer ?? null]);
    return new Response(reponse === null ? "" : JSON.stringify(reponse));
  };
  let r;
  try { r = e === null ? await lister(ENV) : await enregistrer(ENV, e); } catch (err) { r = { erreur: err.message }; }
  return { r, appels };
}

const CAS = [
  ["lire", null, [{ id: ID, texte: "x" }]],
  ["lire une table vide", null, null],
  ["ajouter", { canal: "facebook", nature: "critique", auteur: " Jane ", texte: " 401 anchorages? ", lien: "", recu_le: "", repondu_le: "", cree_le: "2020-01-01" }, [{ id: ID }]],
  ["ajouter sans texte", { canal: "mail", nature: "question", texte: " " }, []],
  ["corriger", { id: ID, reponse: "repondu", reponse_texte: "Merci", repondu_le: "", suite: "utilise", suite_note: "Fiche corrigée" }, [{ id: ID }]],
  ["corriger un inconnu", { id: ID, suite: "utilise" }, []],
  ["supprimer", { id: ID, supprimer: true }, null],
  ["supprimer sans id", { supprimer: true }, null],
  ["identifiant forgé", { id: `${ID}&select=*`, supprimer: true }, null],
];

for (const [nom, e, reponse] of CAS) {
  test(`retours, ${nom} : comme le Python`, async () => {
    const py = JSON.parse(execFileSync("python3", ["-c", PYTHON], { input: JSON.stringify({ e, reponse }) }).toString());
    assert.deepEqual(await js(e, reponse), py);
  });
}
