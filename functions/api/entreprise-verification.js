// Portolea — vérification de l'e-mail professionnel d'une entreprise (D048, docs/COMPTE-ENTREPRISE.md), fonction Cloudflare Pages :
// POST /api/entreprise-verification {email}, avec le jeton de session du membre (Authorization: Bearer …).
// Contrôle le jeton auprès de Supabase, fait enregistrer le haché d'un code par la base (demander_code, 006 : rôle, domaine,
// débit), puis envoie le code par Resend. Variables du projet Cloudflare, jamais dans le dépôt : SUPABASE_URL, SUPABASE_SERVICE,
// RESEND_CLE, VERIFICATION_EXPEDITEUR ; SUPABASE_CLE (clé anon) sert à vérifier la session du membre, la clé service seulement
// à la RPC (audit D100 ; sans SUPABASE_CLE, repli sur la clé service). Sans elles : 503 « envoi non configuré » (l'admin valide alors à la main, valider_marque).
const reponse = (statut, corps) => new Response(JSON.stringify(corps), { status: statut, headers: { 'Content-Type': 'application/json' } });

function entetesService(env) {
  const h = { apikey: env.SUPABASE_SERVICE, 'Content-Type': 'application/json' };
  if (env.SUPABASE_SERVICE.startsWith('eyJ')) h.Authorization = `Bearer ${env.SUPABASE_SERVICE}`;  // ancienne clé service_role (JWT)
  return h;
}

export function message(code) {
  return {
    subject: `Portolea : votre code de vérification ${code}`,
    text: `Bonjour,\n\nVotre code de vérification Portolea est : ${code}\n\nSaisissez-le dans « Mon entreprise » de votre espace membre. `
      + 'Il est valable 15 minutes. Si vous n’avez rien demandé, ignorez ce message : sans ce code, rien ne change.\n\n'
      + `Your Portolea verification code is ${code} (valid for 15 minutes).\n\n— Portolea`,
  };
}

export async function onRequestPost({ request, env }) {
  const url = (env.SUPABASE_URL || '').replace(/\/$/, '');
  if (!url || !env.SUPABASE_SERVICE || !env.RESEND_CLE) {
    return reponse(503, { erreur: 'envoi_non_configure', message: 'Envoi non configuré : l’équipe Portolea peut valider votre entreprise à la main, écrivez-nous depuis la page Contact.' });
  }
  const jeton = (request.headers.get('Authorization') || '').replace(/^Bearer /, '');
  let email = '';
  try { email = String((await request.json()).email || '').trim().slice(0, 120); } catch (e) { /* corps illisible */ }
  if (!jeton || !email) return reponse(400, { message: 'Adresse e-mail manquante.' });

  const u = await fetch(`${url}/auth/v1/user`, { headers: { apikey: env.SUPABASE_CLE || env.SUPABASE_SERVICE, Authorization: `Bearer ${jeton}` } });
  if (!u.ok) return reponse(401, { message: 'Session expirée : reconnectez-vous.' });
  const membre = await u.json();

  const r = await fetch(`${url}/rest/v1/rpc/demander_code`, { method: 'POST', headers: entetesService(env),
    body: JSON.stringify({ p_membre: membre.id, p_email: email }) });
  const code = await r.json().catch(() => null);
  if (!r.ok) return reponse(400, { message: (code && code.message) || 'Demande refusée.' });  // message de la base : rôle, domaine, débit

  const envoi = await fetch('https://api.resend.com/emails', {
    method: 'POST', headers: { Authorization: `Bearer ${env.RESEND_CLE}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ from: env.VERIFICATION_EXPEDITEUR || 'Portolea <onboarding@resend.dev>', to: [email.toLowerCase()], ...message(code) }),
  });
  if (!envoi.ok) return reponse(502, { message: 'L’e-mail n’a pas pu partir. Réessayez dans quelques minutes.' });
  return reponse(200, { ok: true });
}
