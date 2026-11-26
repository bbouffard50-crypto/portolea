// Nootic — alerte « quelque chose est à valider » (D042, docs/AVIS.md §6), fonction Cloudflare Pages : POST /api/moderation-alerte.
// Appelée par la base (déclencheur pg_net de db/migrations/005_alertes.sql) à chaque avis, photo, suggestion ou signalement,
// et chaque matin pour le récapitulatif. Secret partagé dans l'en-tête X-Nootic-Secret (variable ALERTE_SECRET).
// E-mail par Resend (RESEND_CLE, ALERTE_EMAIL, ALERTE_EXPEDITEUR), notification ntfy facultative (NTFY_SUJET).
// Anti-rafale : au plus un e-mail par heure (clé KV « ALERTES »), sauf signalement (DSA) et récapitulatif ; ce qui arrive
// entre-temps est compté et annoncé dans le prochain envoi. Jamais le texte de l'avis : le genre, le lieu, l'auteur.
const UNE_HEURE = 3600;
const GENRES = { avis: ['avis', 'avis'], photos: ['photo', 'photos'], suggestions: ['suggestion', 'suggestions'], signalements: ['signalement', 'signalements'] };

export function lire(corps) {
  if (!corps || typeof corps !== 'object') return null;
  if (corps.type === 'recapitulatif') {
    const n = {};
    for (const t of Object.keys(GENRES)) n[t] = Math.max(0, parseInt(corps[t], 10) || 0);
    return { genre: 'recapitulatif', n, plusAncien: typeof corps.plus_ancien === 'string' ? corps.plus_ancien.slice(0, 25) : '' };
  }
  if (corps.type !== 'INSERT' || !GENRES[corps.table] || !corps.record || typeof corps.record !== 'object') return null;
  const r = corps.record;
  return { genre: corps.table, urgent: corps.table === 'signalements', lieu: String(r.ext_key || r.objet_id || r.nom || '').slice(0, 120),
    id: String(r.id || ''), sous: String(r.genre || r.objet || r.motif || '').slice(0, 40) };
}

export function sujet(a, enAttente) {
  if (a.genre === 'recapitulatif') {
    const total = Object.values(a.n).reduce((s, x) => s + x, 0);
    return total ? `Nootic : ${total} à valider ce matin` : 'Nootic : rien à valider ce matin';
  }
  const [un] = GENRES[a.genre];
  return `Nootic : ${a.urgent ? 'signalement à traiter' : `${un} à valider`}${enAttente ? ` (+${enAttente} depuis une heure)` : ''}`;
}

export function texte(a, enAttente, admin) {
  const lignes = [];
  if (a.genre === 'recapitulatif') {
    for (const [t, [un, des]] of Object.entries(GENRES)) if (a.n[t]) lignes.push(`${a.n[t]} ${a.n[t] > 1 ? des : un}`);
    if (!lignes.length) lignes.push('Rien en attente.');
    if (a.plusAncien) lignes.push(`Le plus ancien attend depuis le ${a.plusAncien.slice(0, 10)}.`);
  } else {
    lignes.push(`${GENRES[a.genre][0]} ${a.id}${a.sous ? ` (${a.sous})` : ''}${a.lieu ? ` — ${a.lieu}` : ''}`);
    if (enAttente) lignes.push(`${enAttente} autre${enAttente > 1 ? 's' : ''} entrée${enAttente > 1 ? 's' : ''} depuis une heure.`);
  }
  lignes.push('', `À relire dans l'admin : ${admin || 'Administrer Nootic.command → À valider'}`);
  return lignes.join('\n');
}

async function envoyerEmail(env, objet, corps) {
  if (!env.RESEND_CLE || !env.ALERTE_EMAIL) return false;
  const r = await fetch('https://api.resend.com/emails', {
    method: 'POST', headers: { Authorization: `Bearer ${env.RESEND_CLE}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ from: env.ALERTE_EXPEDITEUR || 'Nootic <onboarding@resend.dev>', to: [env.ALERTE_EMAIL], subject: objet, text: corps }),
  });
  return r.ok;
}

async function notifier(env, objet, corps) {
  if (!env.NTFY_SUJET) return false;
  const r = await fetch(`https://ntfy.sh/${encodeURIComponent(env.NTFY_SUJET)}`, { method: 'POST', headers: { Title: objet }, body: corps });
  return r.ok;
}

export async function onRequestPost({ request, env }) {
  if (!env.ALERTE_SECRET || request.headers.get('X-Nootic-Secret') !== env.ALERTE_SECRET) return new Response(null, { status: 403 });
  let a = null;
  try { a = lire(await request.json()); } catch (e) { /* corps illisible */ }
  if (!a) return new Response(null, { status: 400 });
  const kv = env.ALERTES;
  let enAttente = 0;
  if (a.genre !== 'recapitulatif' && !a.urgent && kv) {
    try {
      if (await kv.get('dernier-envoi')) { // déjà prévenu il y a moins d'une heure : on compte, on n'envoie pas
        const n = (parseInt(await kv.get('en-attente'), 10) || 0) + 1;
        await kv.put('en-attente', String(n), { expirationTtl: UNE_HEURE });
        return new Response(JSON.stringify({ groupe: n }), { status: 202, headers: { 'Content-Type': 'application/json' } });
      }
      enAttente = parseInt(await kv.get('en-attente'), 10) || 0;
    } catch (e) { /* quota KV : on envoie quand même */ }
  }
  const objet = sujet(a, enAttente), corps = texte(a, enAttente, env.ALERTE_ADMIN);
  const [email, ntfy] = await Promise.all([envoyerEmail(env, objet, corps), notifier(env, objet, corps)]);
  if (a.genre !== 'recapitulatif' && !a.urgent && kv) {
    try {
      await kv.put('dernier-envoi', new Date().toISOString(), { expirationTtl: UNE_HEURE });
      await kv.delete('en-attente');
    } catch (e) { /* quota KV */ }
  }
  return new Response(JSON.stringify({ email, ntfy }), { status: email || ntfy ? 200 : 502, headers: { 'Content-Type': 'application/json' } });
}
