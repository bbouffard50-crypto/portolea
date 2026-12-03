// Portolea — la racine portolea.com/ (D043) : un visiteur va droit à l'accueil de la langue de son navigateur (français
// par défaut) ; un robot sans langue déclarée reçoit la page x-default « choisir sa langue » (dist/index.html).
const LANGUES = ['fr', 'en', 'es', 'de', 'pl'];

export function langue(entete) {
  const voulues = String(entete || '').split(',')
    .map((m) => { const [code, q] = m.trim().split(';q='); return { lg: code.slice(0, 2).toLowerCase(), q: q ? Number(q) : 1 }; })
    .filter((v) => v.lg && v.q > 0).sort((a, b) => b.q - a.q);
  const trouvee = voulues.find((v) => LANGUES.includes(v.lg));
  return trouvee ? trouvee.lg : (voulues.length ? 'fr' : null);
}

export async function onRequestGet({ request, env }) {
  const lg = langue(request.headers.get('Accept-Language'));
  if (!lg) return env.ASSETS.fetch(request);
  const url = new URL(request.url);
  return new Response(null, { status: 302, headers: { Location: `/${lg}/${url.search}`, Vary: 'Accept-Language', 'Cache-Control': 'private, no-store' } });
}
