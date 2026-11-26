// Portolea — e-mail d'un message du formulaire de contact (D039), au format MIME brut qu'attend EmailMessage.
// Fonctions pures, testées par Node (message.test.mjs). Réponse directe au visiteur : Reply-To = son adresse.
const SUJETS = { question: 'Question', fiche: 'Corriger ou ajouter un lieu', partenariat: 'Publicité ou partenariat', presse: 'Presse', autre: 'Autre' };

const uneLigne = (s) => String(s || '').replace(/[\r\n]+/g, ' ').trim(); // pas d'en-tête injecté
const base64 = (s) => btoa(String.fromCharCode(...new TextEncoder().encode(s)));
const encode = (s) => (/^[\x20-\x7e]*$/.test(s) ? s : `=?UTF-8?B?${base64(s)}?=`); // RFC 2047

export function objet(m) {
  return `Contact Portolea : ${SUJETS[m.sujet] || SUJETS.autre} — ${uneLigne(m.nom) || uneLigne(m.email)}`;
}

export function corps(m) {
  return [`De : ${uneLigne(m.nom) || '(sans nom)'} <${uneLigne(m.email)}>`, `Sujet : ${SUJETS[m.sujet] || SUJETS.autre}`,
    `Reçu le : ${m.date || ''}`, '', String(m.message || ''), '', '— Répondre à cet e-mail écrit directement au visiteur.'].join('\n');
}

export function composer(m, de, a, id = crypto.randomUUID()) {
  const domaine = de.split('@')[1];
  const texte = base64(corps(m)).replace(/.{76}/g, '$&\r\n');
  return [`From: ${encode('Portolea')} <${de}>`, `To: <${a}>`, `Reply-To: ${encode(uneLigne(m.nom) || uneLigne(m.email))} <${uneLigne(m.email)}>`,
    `Subject: ${encode(objet(m))}`, `Date: ${new Date().toUTCString()}`, `Message-ID: <${id}@${domaine}>`, 'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=utf-8', 'Content-Transfer-Encoding: base64', '', texte].join('\r\n');
}
