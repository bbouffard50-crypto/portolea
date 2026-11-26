// Portolea — Worker d'envoi des messages du formulaire de contact (D039). Une fonction Pages ne peut pas envoyer d'e-mail :
// functions/api/contact.js appelle ce Worker par la liaison de service COURRIER. Sans adresse publique (workers_dev = false).
// Envoi par Email Routing (liaison ENVOI) vers DESTINATAIRE (secret, adresse vérifiée), depuis EXPEDITEUR (sur portolea.com).
import { EmailMessage } from 'cloudflare:email';
import { composer } from './message.js';

export default {
  async fetch(request, env) {
    if (request.method !== 'POST' || !env.DESTINATAIRE || !env.EXPEDITEUR) return new Response(null, { status: 400 });
    try {
      const m = await request.json();
      await env.ENVOI.send(new EmailMessage(env.EXPEDITEUR, env.DESTINATAIRE, composer(m, env.EXPEDITEUR, env.DESTINATAIRE)));
      return new Response(null, { status: 204 });
    } catch (e) {
      console.log('envoi impossible', e.message);
      return new Response(null, { status: 502 });
    }
  },
};
