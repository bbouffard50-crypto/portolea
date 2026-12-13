// Portolea — compte des recherches sans résultat (D035), fonction Cloudflare Pages : POST /api/recherche-vide {q, l}.
// Ne garde que le texte cherché, normalisé, et un compteur par langue : ni adresse IP, ni cookie, ni identifiant.
// Espace Workers KV « RECHERCHES » lié au projet Pages (docs/DEPLOIEMENT.md) ; sans lui, la requête est ignorée.
const LANGUES = new Set(['fr', 'en', 'es', 'it', 'de', 'nl']);

export function nettoyer(texte) {
  return String(texte || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
    .replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 60);
}

export async function onRequestPost({ request, env }) {
  const rien = new Response(null, { status: 204 });
  if (!env.RECHERCHES) return rien;
  let corps;
  try { corps = await request.json(); } catch (e) { return new Response(null, { status: 400 }); }
  const q = nettoyer(corps.q);
  if (q.length < 3) return rien;
  const cle = `${LANGUES.has(corps.l) ? corps.l : 'fr'}:${q}`;
  try { // offre gratuite : 1 000 écritures par jour ; au-delà, la recherche n'est pas comptée
    const n = parseInt(await env.RECHERCHES.get(cle), 10) || 0;
    await env.RECHERCHES.put(cle, String(n + 1), { metadata: { n: n + 1, vu: new Date().toISOString().slice(0, 10) },
      expirationTtl: 365 * 24 * 3600 });  // registre RGPD (#2) : un an, puis la clé disparaît d'elle-même
  } catch (e) { /* quota atteint */ }
  return rien;
}
