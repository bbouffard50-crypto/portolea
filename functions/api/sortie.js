// Portolea — mises en relation (D119), fonction Cloudflare Pages : POST /api/sortie {t, u, l}, envoyé par site.js au clic
// sur « Remplir » (clearance) ou « Réserver une place ». Un compteur par jour, démarche, domaine visé et fiche (adresse française sans /fr/,
// car 47 fiches finissent par « /mouillage/ ») :
// ni adresse IP, ni cookie, ni identifiant. Compte tous les visiteurs, qu'ils aient accepté Google Analytics ou non.
// Espace Workers KV « SORTIES » lié au projet Pages en production seulement, et à l'admin en ligne (docs/DEPLOIEMENT.md) ; sans lui, rien n'est compté.
// Lecture : vue « Clics » de l'admin en ligne (admin/cloudflare/sorties.js) ou python3 etl/sorties_rapport.py.
const TYPES = new Set(['clearance', 'reservation']);

export function cle(corps, maintenant = new Date()) {
  if (!corps || !TYPES.has(corps.t) || !/^[a-z0-9-]+(\/[a-z0-9-]+){0,5}$/.test(corps.l || '') || corps.l.length > 200) return null;
  let u;
  try { u = new URL(corps.u); } catch (e) { return null; }
  if (!/^https?:$/.test(u.protocol)) return null;
  return `${maintenant.toISOString().slice(0, 10)}|${corps.t}|${u.hostname.replace(/^www\./, '')}|${corps.l}`;
}

export async function onRequestPost({ request, env }) {
  const rien = new Response(null, { status: 204 });
  if (!env.SORTIES) return rien;
  if (request.headers.get('Origin') !== new URL(request.url).origin) return rien;  // seulement les clics faits sur le site
  let corps;
  try { corps = await request.json(); } catch (e) { return new Response(null, { status: 400 }); }
  const k = cle(corps);
  if (!k) return new Response(null, { status: 400 });
  try { // offre gratuite : 1 000 écritures par jour (partagées avec les recherches vides) ; au-delà, le clic n'est pas compté
    const n = parseInt(await env.SORTIES.get(k), 10) || 0;
    await env.SORTIES.put(k, String(n + 1), { metadata: { n: n + 1 } });
  } catch (e) { /* quota atteint */ }
  return rien;
}
