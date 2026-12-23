// Lot 3 (D096) : « Mettre à jour le site » et « Mettre en production » sur un faux GitHub — node --test admin/cloudflare/publier.test.mjs
// (la lecture de la vue a été comparée à admin/publications.py sur le vrai dépôt le 13/12 : mêmes versions, écarts, blocages, constructions)
import { test } from "node:test";
import assert from "node:assert/strict";

const P = await import("./publier.js");
const DEV = "d".repeat(40), PROD = "p".repeat(40), MAIN = "m".repeat(40);

function faux({ pv = null, branches = {}, runs = [] } = {}) {
  const appels = [];
  const ancien = globalThis.fetch;
  globalThis.fetch = async (url, o = {}) => {
    const chemin = String(url).replace(/^https:\/\/api\.github\.com\/repos\/[^/]+\/[^/]+/, ""), m = o.method || "GET";
    appels.push(`${m} ${chemin}`);
    const raw = (o.headers || {}).Accept === "application/vnd.github.raw+json";
    const c = (sha, t) => Response.json({ sha, commit: { message: `${t}\n\ncorps`, committer: { date: "2026-12-13T10:00:00Z" } } });
    if (chemin === "/contents/dev-commit.txt?ref=donnees") return new Response(`${DEV}\n`);
    if (chemin === "/commits/main" || chemin === `/commits/${MAIN}`) return c(MAIN, "Main");
    if (chemin === `/commits/${DEV}`) return c(DEV, "Dev");
    if (chemin === "/commits/prod") return c(PROD, "Prod");
    if (chemin.startsWith("/commits?")) return Response.json([{ commit: { committer: { date: "2026-12-13T09:00:00Z" } } }]);
    if (chemin.startsWith("/compare/")) return Response.json({ commits: [{ sha: "a".repeat(40), commit: { message: "Un" } }] });
    if (chemin === "/contents/docs/recettes?ref=main") return Response.json(pv ? [{ name: "2026-12-12-autre00.md" }, { name: `2026-12-13-${DEV.slice(0, 7)}.md` }] : []);
    if (chemin.startsWith("/contents/docs/recettes/") && raw) return new Response(`# Recette\n**VERDICT : ${pv}** — tout passe\n`);
    if (chemin === "/actions/runs?per_page=100") return Response.json({ workflow_runs: runs });
    if (chemin === "/actions/runs/9/jobs") return Response.json({ jobs: [{ id: 91, name: "recette / construire", status: "completed", conclusion: "failure" },
      { id: 92, name: "publier", status: "completed", conclusion: "skipped" }] });
    if (chemin.match(/^\/actions\/runs\/\d+\/jobs$/)) return Response.json({ jobs: [{ name: "construire", status: "in_progress" }] });
    if (chemin === "/actions/jobs/91/logs") return new Response(null, { status: 302, headers: { location: "https://stockage.test/journal.txt" } });
    if (String(url) === "https://stockage.test/journal.txt") { if ((o.headers || {}).Authorization) return new Response("", { status: 401 }); return new Response("2026-12-13T08:30:20.08Z BLOQUANT [tests] Test site en échec : test_x  'Traceback (most recent'\n"
      + "2026-12-13T08:30:20.09Z ROUGE : recette/sorties/ci/rapport.md\n2026-12-13T08:30:20.10Z ##[error]Process completed with exit code 1.\n"); }
    if (chemin === "/git/ref/heads/main") return Response.json({ object: { sha: MAIN } });
    const b = chemin.match(/^\/git\/refs\/heads\/(.+)$/);
    if (b && m === "PATCH") { if (!(b[1] in branches)) return new Response("{}", { status: 422 }); branches[b[1]] = JSON.parse(o.body).sha; return Response.json({}); }
    if (b && m === "DELETE") { if (!(b[1] in branches)) return new Response("{}", { status: 422 }); delete branches[b[1]]; return new Response(null, { status: 204 }); }
    if (chemin === "/git/refs" && m === "POST") { const x = JSON.parse(o.body); branches[x.ref.slice(11)] = x.sha; return Response.json({}); }
    throw new Error(`appel inattendu : ${m} ${chemin}`);
  };
  return { env: { GITHUB_JETON: "j" }, appels, branches, fin: () => { globalThis.fetch = ancien; } };
}

test("Mettre à jour le site : main part sur deployer-dev (créée si absente)", async () => {
  for (const branches of [{ "deployer-dev": "x" }, {}]) {
    const f = faux({ branches });
    try {
      assert.deepEqual(await P.construire(f.env), { ok: true, en_ligne: true });
      assert.equal(f.branches["deployer-dev"], MAIN);
    } finally { f.fin(); }
  }
});

test("Mettre en production : seulement sur recette verte du commit de dev, branche promouvoir refaite", async () => {
  let f = faux();
  try {
    const m = await P.mesurer(f.env);
    assert.deepEqual(m.blocages, ["La vérification automatique de la version ddddddd n'est pas faite."]);
    await assert.rejects(P.promouvoir(f.env, { sha: DEV }), /pas faite/);
    assert.ok(!f.appels.some((a) => a.includes("promouvoir")));
  } finally { f.fin(); }
  f = faux({ pv: "ROUGE" });
  try { await assert.rejects(P.promouvoir(f.env, { sha: DEV }), /pas verte \(2026-12-13-ddddddd\.md\)/); } finally { f.fin(); }
  f = faux({ pv: "VERT", runs: [{ id: 7, name: "Publier le contenu", status: "in_progress", head_sha: MAIN, event: "push", created_at: "2026-12-13T10:00:00Z", updated_at: "x", html_url: "u" }] });
  try {
    const m = await P.mesurer(f.env);
    assert.equal(m.recette.verdict, "VERT");
    assert.deepEqual(m.executions[0].etapes, [{ nom: "construire", etat: "en cours" }]);
    await assert.rejects(P.promouvoir(f.env, { sha: DEV }), /Publier le contenu.*attendre sa fin/);
  } finally { f.fin(); }
  f = faux({ pv: "VERT", branches: { promouvoir: DEV } });
  try {
    await assert.rejects(P.promouvoir(f.env, { sha: "autre" }), /Le site d'essai a changé/);
    assert.deepEqual(await P.promouvoir(f.env, { sha: DEV }), { ok: true, commit: "ddddddd" });
    assert.equal(f.branches.promouvoir, DEV);
    const i = f.appels.indexOf("DELETE /git/refs/heads/promouvoir");
    assert.ok(i >= 0 && f.appels[i + 1] === "POST /git/refs");
  } finally { f.fin(); }
});

test("File de mise en production : commit promu lu dans le titre, raisons d'une recette rouge, verdict par version", async () => {
  const f = faux({ pv: "VERT", runs: [{ id: 9, name: "Promouvoir en production 0332676abc", display_title: "Promouvoir en production 0332676abc",
    status: "completed", conclusion: "failure", head_sha: MAIN, event: "workflow_dispatch", created_at: "2026-12-13T08:10:00Z", updated_at: "x", html_url: "u" }] });
  try {
    const m = await P.mesurer(f.env);
    const r = m.executions[0];
    assert.equal(r.nom, "Promouvoir en production");
    assert.equal(r.commit, "0332676");
    assert.equal(r.etat, "échec");
    assert.deepEqual(r.raisons, ["[tests] Test site en échec : test_x"]);
    assert.deepEqual(m.prod.en_attente, [{ court: "aaaaaaa", titre: "Un", recette: null }]);
  } finally { f.fin(); }
});

test("Dev en retard sur la production : rien à mettre en production, pas de recette réclamée", () => {
  const dev = { sha: "a".repeat(40), court: "aaaaaaa" }, prod = { sha: "b".repeat(40), court: "bbbbbbb" };
  assert.match(P.blocages(dev, prod, null, [], [])[0], /contient déjà/);
  assert.match(P.blocages(dev, prod, null, [], [{ court: "aaaaaaa" }])[0], /pas faite/);
});
