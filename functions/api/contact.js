// Portolea — formulaire de contact (D039), fonction Cloudflare Pages : POST /api/contact (formulaire HTML, sans JavaScript).
// Garde le message un an dans l'espace Workers KV « CONTACTS » lié au projet Pages (docs/DEPLOIEMENT.md), sans adresse IP
// ni cookie. Répond par une redirection vers /fr/contact/#envoye ou #erreur, que la feuille de styles affiche (:target).
// Anti-robots (audit D100) : champ piège, anti-doublon, et Cloudflare Turnstile (jeton cf-turnstile-response vérifié auprès de
// siteverify avec la variable TURNSTILE_SECRET du projet Pages ; sans elle, 503 explicite plutôt qu'un formulaire sans garde).
const SUJETS = new Set(['question', 'fiche', 'partenariat', 'presse', 'autre']);
const UN_AN = 365 * 24 * 3600;

export function lire(champs) {
  if (champs.get('site')) return null; // champ piège, invisible pour un humain
  const texte = (nom, max) => String(champs.get(nom) || '').trim().slice(0, max);
  const m = { nom: texte('nom', 80), email: texte('email', 120), sujet: texte('sujet', 20), message: texte('message', 4000) };
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(m.email) || m.message.length < 10) return null;
  if (!SUJETS.has(m.sujet)) m.sujet = 'autre';
  return m;
}

export async function turnstile(jeton, secret, f = fetch) {
  if (!jeton) return false;
  const r = await f('https://challenges.cloudflare.com/turnstile/v0/siteverify', { method: 'POST',
    headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ secret, response: jeton }) }).catch(() => null);
  const d = r && r.ok ? await r.json().catch(() => null) : null;
  return !!(d && d.success);
}

export async function onRequestPost({ request, env }) {
  const retour = (ancre) => Response.redirect(new URL(`/fr/contact/#${ancre}`, request.url).toString(), 303);
  if (!env.TURNSTILE_SECRET) return new Response('Formulaire indisponible : vérification anti-robots non configurée (TURNSTILE_SECRET).', { status: 503 });
  let m = null, champs = null;
  try { champs = await request.formData(); m = lire(champs); } catch (e) { /* corps illisible */ }
  if (!m) return retour('erreur');
  if (!(await turnstile(champs.get('cf-turnstile-response'), env.TURNSTILE_SECRET))) return retour('erreur');
  // Même message renvoyé dans les 10 minutes (double clic, retour arrière) : déjà parti, on ne le renvoie pas.
  const empreinte = [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`${m.email}\n${m.message}`)))]
    .slice(0, 12).map((o) => o.toString(16).padStart(2, '0')).join('');
  if (env.CONTACTS) {
    try {
      if (await env.CONTACTS.get(`doublon:${empreinte}`)) return retour('envoye');
      await env.CONTACTS.put(`doublon:${empreinte}`, '1', { expirationTtl: 600 });
    } catch (e) { /* quota atteint : on envoie quand même */ }
  }
  const date = new Date().toISOString();
  let garde = false, envoye = false;
  if (env.CONTACTS) {
    try { // offre gratuite : 1 000 écritures par jour, partagées avec RECHERCHES
      await env.CONTACTS.put(`${date}:${crypto.randomUUID().slice(0, 8)}`, JSON.stringify({ ...m, date }),
        { expirationTtl: UN_AN, metadata: { sujet: m.sujet, email: m.email } });
      garde = true;
    } catch (e) { /* quota atteint : l'e-mail suffit */ }
  }
  if (env.COURRIER) { // Worker workers/courrier : e-mail au fondateur, réponse directe au visiteur
    try {
      const r = await env.COURRIER.fetch('https://courrier/', { method: 'POST', body: JSON.stringify({ ...m, date }) });
      envoye = r.ok;
    } catch (e) { /* Worker injoignable : la copie KV suffit */ }
  }
  return retour(garde || envoye ? 'envoye' : 'erreur');
}
