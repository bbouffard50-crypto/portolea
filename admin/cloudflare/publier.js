// Lot 3 de l'admin sur Cloudflare (D096) : « Mettre à jour le site » (serveur.construire en ligne : main part sur la branche
// deployer-dev, qui lance « Déployer dev ») et la vue « Publications » avec « Mettre en production » (admin/publications.py,
// D095), lus par l'API GitHub au lieu de git et gh. La règle D087 ne change pas : jamais de production sans recette verte
// du commit qui est sur dev ; le Worker la revérifie avant de pousser la branche `promouvoir`.

import { DEPOT, ErreurGitHub, github } from "./fiches.js";

const WORKFLOWS = { "Déployer dev": "dev", "Promouvoir en production": "prod", "Publier le contenu": "prod", "Site de nuit": "dev et prod" };
const ETATS = { success: "réussi", failure: "échec", cancelled: "annulé", skipped: "sauté", timed_out: "trop long" };
const BRUT = { absent: true, brut: true, headers: { Accept: "application/vnd.github.raw+json" } };
const erreur = (m) => new RangeError(m);
const titre = (message) => message.split("\n")[0];

/** Pousse `sha` sur la branche `nom` (créée au besoin) ; `recreer` : l'efface d'abord, pour qu'un même commit relance. */
async function pousserBranche(env, nom, sha, recreer = false) {
  if (recreer) await github(env, `/git/refs/heads/${nom}`, { method: "DELETE", absent: true, brut: true });
  else {
    const r = await github(env, `/git/refs/heads/${nom}`, { method: "PATCH", body: JSON.stringify({ sha, force: true }) });
    if (!r.conflit) return;
  }
  const r = await github(env, "/git/refs", { method: "POST", body: JSON.stringify({ ref: `refs/heads/${nom}`, sha }) });
  if (r.conflit) throw new ErreurGitHub(`La branche ${nom} n'a pas pu être poussée : rien n'est lancé.`);
}

/** serveur.construire en ligne : {ok, en_ligne}. */
export async function construire(env) {
  const main = (await github(env, "/git/ref/heads/main")).object.sha;
  await pousserBranche(env, "deployer-dev", main);
  return { ok: true, en_ligne: true };
}

async function commit(env, ref) {
  const c = await github(env, `/commits/${encodeURIComponent(ref)}`, { absent: true });
  return c && !c.conflit ? { sha: c.sha, court: c.sha.slice(0, 7), titre: titre(c.commit.message), date: c.commit.committer.date } : null;
}

async function ecart(env, de, vers) { // les commits de `vers` absents de `de`, du plus récent au plus ancien
  const c = await github(env, `/compare/${de}...${vers}`, { absent: true });
  return c && c.commits ? c.commits.reverse().map((x) => ({ court: x.sha.slice(0, 7), titre: titre(x.commit.message) })) : [];
}

async function publieLe(env, fichier) {
  const l = await github(env, `/commits?sha=donnees&path=${encodeURIComponent(fichier)}&per_page=1`, { absent: true });
  return l && l.length ? l[0].commit.committer.date : null;
}

export function verdict(texte) {
  const m = texte.match(/VERDICT\s*:\s*(VERT|ROUGE)/);
  return m ? m[1] : null;
}

async function recette(env, sha, noms) { // le dernier procès-verbal de ce commit (docs/recettes/<date>-<7 caractères>.md, sur main)
  const pv = noms.filter((n) => n.endsWith(`-${sha.slice(0, 7)}.md`)).sort();
  if (!pv.length) return null;
  const fichier = pv[pv.length - 1];
  const texte = await github(env, `/contents/docs/recettes/${encodeURIComponent(fichier)}?ref=main`, BRUT);
  const ligne = texte.split("\n").find((x) => x.includes("VERDICT")) || "";
  return { fichier, verdict: verdict(texte), resume: [...ligne.replace(/\*/g, "").trim()].slice(0, 300).join("") };
}

const etatDe = (x) => (["queued", "waiting", "pending", "requested"].includes(x.status) ? "en file"
  : x.status !== "completed" ? "en cours" : ETATS[x.conclusion] || x.conclusion || "?");

// promouvoir.yml met le commit promu au bout du titre (run-name), que GitHub donne aussi comme nom : on l'enlève.
const nomDe = (run) => run.name.startsWith("Promouvoir en production") ? "Promouvoir en production" : run.name;
// Promotion lancée à la main : head_sha est la tête de main, le commit promu est dans le titre.
const commitPromu = (run) => run.event === "push" ? run.head_sha.slice(0, 7)
  : ((run.display_title || run.name).match(/ ([0-9a-f]{7,40})$/) || [])[1]?.slice(0, 7) || null;

const resumer = (run) => ({ id: run.id, nom: nomDe(run), cible: WORKFLOWS[nomDe(run)], etat: etatDe(run),
  debut: run.run_started_at || run.created_at, fin: run.status === "completed" ? run.updated_at : null,
  commit: nomDe(run) === "Promouvoir en production" ? commitPromu(run) : run.head_sha.slice(0, 7), lien: run.html_url,
  par: { schedule: "la nuit", push: "l'admin", workflow_dispatch: "à la main" }[run.event] || run.event });

// Les défauts bloquants d'une promotion refusée, lus dans le journal des étapes en échec (lignes BLOQUANT de
// recette/robot.py, sinon ##[error]). Jamais d'erreur : sans journal lisible, la vue montre le lien « détail ».
export async function raisons(env, jobs) {
  try {
    // GitHub renvoie (302) vers un stockage signé qui refuse l'en-tête Authorization (401) : on suit à la main, sans jeton.
    const journaux = await Promise.all(jobs.filter((j) => j.conclusion === "failure").map(async (j) => {
      const r = await fetch(`https://api.github.com/repos/${DEPOT}/actions/jobs/${j.id}/logs`, { redirect: "manual",
        headers: { Authorization: `Bearer ${env.GITHUB_JETON}`, "User-Agent": "portolea-admin", "X-GitHub-Api-Version": "2022-11-28" } });
      const lieu = r.headers.get("location");
      return lieu ? (await fetch(lieu)).text() : r.ok ? r.text() : "";
    }));
    const lignes = journaux.flatMap((t) => (t || "").split("\n")).map((l) => l.replace(/^\S+Z\s/, "").trim());
    const bloquants = lignes.filter((l) => l.startsWith("BLOQUANT ")).map((l) => l.slice(9).split(/\s+['"]/)[0].trim());
    const erreurs = lignes.filter((l) => l.startsWith("##[error]") && !/exit code/.test(l)).map((l) => l.slice(9).trim());
    return [...new Set(bloquants.length ? bloquants : erreurs)].slice(0, 8);
  } catch {
    return [];
  }
}

async function executions(env) {
  try {
    const runs = (await github(env, "/actions/runs?per_page=100")).workflow_runs.filter((x) => Object.hasOwn(WORKFLOWS, nomDe(x))).slice(0, 12);
    const res = runs.map(resumer);
    const promotion = res.find((x) => x.nom === "Promouvoir en production");
    await Promise.all(res.filter((x) => x.etat === "en cours" || x.etat === "en file" || x === promotion).map(async (x) => {
      const jobs = (await github(env, `/actions/runs/${x.id}/jobs`)).jobs;
      x.etapes = jobs.map((j) => ({ nom: j.name, etat: etatDe(j) }));
      if (x === promotion && x.etat === "échec") x.raisons = await raisons(env, jobs);
    }));
    return res;
  } catch (err) {
    if (err instanceof ErreurGitHub || err instanceof TypeError) return null;
    throw err;
  }
}

export function blocages(dev, prod, pv, runs, enAttente) { // publications.blocages : pourquoi « Mettre en production » reste éteint
  if (!dev) return ["Aucune version connue sur dev.portolea.com."];
  if (prod && dev.sha === prod.sha) return ["La production porte déjà ce que montre dev : rien à mettre en production."];
  // dev en retard sur la production (son commit y est déjà)
  if (prod && Array.isArray(enAttente) && !enAttente.length) return [`La production contient déjà la version ${dev.court} de dev : rien à mettre en production.`];
  const raisons = [];
  if (!pv) raisons.push(`La recette de la version ${dev.court} n'est pas faite (aucun procès-verbal).`);
  else if (pv.verdict !== "VERT") raisons.push(`La recette de la version ${dev.court} n'est pas verte (${pv.fichier}).`);
  for (const x of runs || []) if ((x.etat === "en cours" || x.etat === "en file") && x.cible !== "dev") raisons.push(`« ${x.nom} » est ${x.etat} : attendre sa fin.`);
  return raisons;
}

/** publications.mesurer : ce que la vue affiche. « Ce poste » devient l'admin en ligne : main sur GitHub, rien en local. */
export async function mesurer(env) {
  const shaDev = ((await github(env, "/contents/dev-commit.txt?ref=donnees", BRUT)) || "").trim();
  const [tete, dev, prod, runs, devLe, prodLe] = await Promise.all([commit(env, "main"), shaDev ? commit(env, shaDev) : null,
    commit(env, "prod"), executions(env), publieLe(env, "dev-commit.txt"), publieLe(env, "publie.txt")]);
  const noms = ((await github(env, "/contents/docs/recettes?ref=main", { absent: true })) || []).map((x) => x.name);
  const [pv, attenteDev, attenteProd] = await Promise.all([dev ? recette(env, dev.sha, noms) : null, dev ? ecart(env, dev.sha, "main") : [],
    dev && prod ? ecart(env, prod.sha, dev.sha) : []]);
  // La file de mise en production : chaque version en attente avec le verdict de sa recette (null : pas faite).
  await Promise.all(attenteProd.slice(0, 30).map(async (c) => {
    const r = c.court === dev.court ? pv : await recette(env, c.court, noms);
    c.recette = r ? r.verdict : null;
  }));
  return {
    a_jour: true, depot: DEPOT, main: tete,
    local: { commit: tete, adresse: `https://github.com/${DEPOT}/commits/main`, en_ligne: true, modifies: 0, a_pousser: 0, en_retard: 0, construit_le: null },
    dev: { commit: dev, adresse: "https://dev.portolea.com", publie_le: devLe, en_attente: attenteDev },
    prod: { commit: prod, adresse: "https://portolea.com", publie_le: prodLe, en_attente: attenteProd },
    recette: pv, executions: runs, blocages: blocages(dev, prod, pv, runs, dev && prod ? attenteProd : undefined),
  };
}

/** publications.promouvoir : le « go » du fondateur, refusé si dev a changé depuis l'affichage ou si la recette n'est pas verte. */
export async function promouvoir(env, e) {
  const m = await mesurer(env);
  if (m.blocages.length) throw erreur(m.blocages[0]);
  const sha = m.dev.commit.sha;
  if (e.sha !== sha) throw erreur("Dev a changé depuis l'affichage : rafraîchir et relire avant de mettre en production.");
  await pousserBranche(env, "promouvoir", sha, true); // une branche déjà sur ce commit ne relancerait rien
  return { ok: true, commit: sha.slice(0, 7) };
}
