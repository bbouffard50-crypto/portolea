// Portolea — contrôles de la sentinelle (MEP étape 7), sans dépendance à Cloudflare : testés par node --test.

// [nom, chemin, réponses attendues, en-têtes, méthode, corps]
export const CONTROLES = [
  ['Accueil', '/fr/', [200]],
  ['Fiche Tyrrel Bay', '/fr/grenade/carriacou/tyrrel-bay/', [200]],
  ['Tuile de carte', '/assets/carte/carriacou.pmtiles', [206], { Range: 'bytes=0-15' }],
  ['Fonction /api', '/api/recherche-vide', [204], { 'Content-Type': 'application/json' }, 'POST', '{"q":""}'],
];
// Santé de l'authentification Supabase (connexion des membres), hors du site : adresse complète (audit D100).
// La clé anon (publique) est exigée par /auth/v1/health (401 sans elle).
export const CONTROLES_AILLEURS = [['Authentification Supabase', (env) => env.SUPABASE_URL.replace(/\/$/, '') + '/auth/v1/health', [200],
  (env) => ({ apikey: env.SUPABASE_CLE || '' })]];
export const METEO_MAX_H = 18;  // au-delà, la fiche signale déjà une prévision ancienne : le workflow météo a calé

export async function verifier(env, f) {
  const base = env.SITE.replace(/\/$/, '');
  const acces = env.CF_ACCESS_CLIENT_ID
    ? { 'CF-Access-Client-Id': env.CF_ACCESS_CLIENT_ID, 'CF-Access-Client-Secret': env.CF_ACCESS_CLIENT_SECRET } : {};  // dev, avant le lancement
  const echecs = [];
  for (const [nom, chemin, attendus, entetes, methode, corps] of CONTROLES) {
    try {
      const r = await f(base + chemin, { method: methode || 'GET', headers: { ...acces, ...(entetes || {}) }, body: corps, redirect: 'manual' });
      if (!attendus.includes(r.status)) echecs.push(`${nom} : réponse ${r.status}`);
    } catch (e) {
      echecs.push(`${nom} : ${e.message}`);
    }
  }
  for (const [nom, adresse, attendus, entetes] of env.SUPABASE_URL ? CONTROLES_AILLEURS : []) {
    try {
      const r = await f(adresse(env), { redirect: 'manual', headers: entetes ? entetes(env) : {} });
      if (!attendus.includes(r.status)) echecs.push(`${nom} : réponse ${r.status}`);
    } catch (e) {
      echecs.push(`${nom} : ${e.message}`);
    }
  }
  try {
    const d = await (await f(env.METEO.replace(/\/$/, '') + '/grenade/carriacou/tyrrel-bay.json')).json();
    const age = (Date.now() - Date.parse(d.produite)) / 3600e3;
    if (!(age <= METEO_MAX_H)) echecs.push(`Météo vieille de ${Math.round(age)} h`);
  } catch (e) {
    echecs.push(`Météo : ${e.message}`);
  }
  return echecs;
}

// Alerte au 2e échec de suite (un raté isolé du réseau ne réveille personne), puis un seul message de rétablissement.
export function decider(avant, echecs, maintenant) {
  if (echecs.length) {
    const etat = { echecs: avant.echecs + 1, alerte: avant.alerte, depuis: avant.depuis || maintenant };
    if (etat.echecs >= 2 && !avant.alerte) {
      return { etat: { ...etat, alerte: true }, message: { titre: 'Portolea : problème détecté', texte: echecs.join('\n') } };
    }
    return { etat, message: null };
  }
  if (avant.alerte) {
    return { etat: { echecs: 0, alerte: false }, message: { titre: 'Portolea : rétabli', texte: `Tous les contrôles repassent (incident depuis ${avant.depuis}).` } };
  }
  return { etat: { echecs: 0, alerte: false }, message: null };
}

export function courriel(de, a, titre, texte, id, date) {
  const b64 = (s) => btoa(String.fromCharCode(...new TextEncoder().encode(s)));
  return [`From: Portolea <${de}>`, `To: <${a}>`, `Subject: =?UTF-8?B?${b64(titre)}?=`, `Message-ID: <${id}@portolea.com>`,
    `Date: ${date}`, 'MIME-Version: 1.0', 'Content-Type: text/plain; charset=utf-8', 'Content-Transfer-Encoding: base64', '',
    b64(texte)].join('\r\n');
}
