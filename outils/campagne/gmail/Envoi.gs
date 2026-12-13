/* Envoi automatique de la campagne Portolea depuis le Gmail du fondateur (docs/CAMPAGNE-LANCEMENT.md §12).
   PLAN (Plan.gs) sort de « python3 outils/campagne/sequences.py --gmail data/campagne/lot-1.csv ».
   installer() pose un déclencheur : envoyer() passe toutes les 15 minutes et envoie au plus un message, à son heure,
   jamais avec plus de 12 h de retard. Une relance part dans le fil du premier message, sauf si le contact a écrit
   depuis (une réponse automatique ne compte pas). L'état de chaque message reste dans les propriétés du script. */
var DE = 'Benoit Bouffard <benoit@portolea.com>';
var RETARD_MAX = 12 * 3600 * 1000;
var PUBLICS = /^(gmail|googlemail|hotmail|outlook|live|yahoo|icloud|orange|wanadoo|free|sfr|laposte)\./i;
var AUTOMATIQUE = /out of office|automatic reply|auto.?reply|réponse automatique|absen/i;

function installer() {
  arreter();
  ScriptApp.newTrigger('envoyer').timeBased().everyMinutes(15).create();
}

function arreter() {
  ScriptApp.getProjectTriggers().forEach(function (t) { ScriptApp.deleteTrigger(t); });
}

function bilan() {
  console.log(JSON.stringify(PropertiesService.getScriptProperties().getProperties(), null, 1));
}

/* Vue « Campagnes » de l'admin (admin/campagnes.py) : le plan sans le corps des messages, l'état de chaque message et, pour
   chaque contact déjà écrit, s'il a répondu. Application web (exécuter en tant que moi, accès : tout le monde), refusée sans
   la clé des propriétés du script (CLE_ADMIN). */
function doGet(e) {
  var etat = PropertiesService.getScriptProperties(), cle = etat.getProperty('CLE_ADMIN');
  if (!cle || !e || !e.parameter || e.parameter.cle !== cle) return json({ erreur: 'clé refusée' });
  var repondu = {};
  var messages = PLAN.map(function (m) {
    var r = JSON.parse(etat.getProperty(m.id) || '{}');
    if (m.rang === 1 && r.statut === 'envoyé') repondu[m.a] = aEcrit(m.a, r.le);
    return { id: m.id, fil: m.fil, rang: m.rang, quand: m.quand, a: m.a, org: m.org, objet: m.objet,
      statut: r.statut || null, le: r.le || null };
  });
  messages.forEach(function (m) { m.repondu = !!repondu[m.a]; });
  return json({ maintenant: Date.now(), actif: ScriptApp.getProjectTriggers().length > 0, messages: messages });
}

function json(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function envoyer() {
  var verrou = LockService.getScriptLock();
  if (!verrou.tryLock(0)) return;
  try {
    var etat = PropertiesService.getScriptProperties(), maintenant = Date.now();
    for (var i = 0; i < PLAN.length; i++) {
      var m = PLAN[i];
      if (etat.getProperty(m.id) || Date.parse(m.quand) > maintenant) continue;
      var r = traiter(m, etat, maintenant);
      etat.setProperty(m.id, JSON.stringify(r));
      console.log(m.id + ' · ' + m.org + ' · ' + r.statut);
      if (r.statut === 'envoyé') return;
    }
  } finally {
    verrou.releaseLock();
  }
}

function traiter(m, etat, maintenant) {
  if (maintenant - Date.parse(m.quand) > RETARD_MAX) return { statut: 'manqué' };
  var premier = null;
  if (m.rang > 1) {
    premier = JSON.parse(etat.getProperty(m.fil) || '{}');
    if (premier.statut !== 'envoyé') return { statut: 'premier message non envoyé' };
    if (aEcrit(m.a, premier.le)) return { statut: 'arrêté : le contact a écrit' };
  }
  var corps = { raw: mime(m, premier) };
  if (premier) corps.threadId = premier.fil;
  var envoi = Gmail.Users.Messages.send(corps, 'me');
  return { statut: 'envoyé', le: maintenant, fil: envoi.threadId, mid: entetes(envoi.id, ['Message-ID'])['message-id'] };
}

function entetes(id, noms) {
  var h = {};
  Gmail.Users.Messages.get('me', id, { format: 'metadata', metadataHeaders: noms }).payload.headers
    .forEach(function (e) { h[e.name.toLowerCase()] = e.value; });
  return h;
}

function aEcrit(adresse, depuis) {
  var domaine = adresse.split('@')[1];
  var q = 'from:' + (PUBLICS.test(domaine) ? adresse : domaine) + ' after:' + Math.floor(depuis / 1000);
  var trouves = Gmail.Users.Messages.list('me', { q: q, maxResults: 10, includeSpamTrash: true }).messages || [];
  return trouves.some(function (t) {
    var h = entetes(t.id, ['Subject', 'Auto-Submitted', 'X-Autoreply']);
    var auto = (h['auto-submitted'] || 'no') !== 'no' || h['x-autoreply'] || AUTOMATIQUE.test(h.subject || '');
    return !auto;
  });
}

function mime(m, premier) {
  var b = 'portolea-' + m.id.replace(/\W/g, '-');
  var l = ['From: ' + DE, 'To: ' + m.a, 'Subject: ' + entete(m.objet), 'MIME-Version: 1.0'];
  if (premier && premier.mid) l.push('In-Reply-To: ' + premier.mid, 'References: ' + premier.mid);
  l.push('Content-Type: multipart/alternative; boundary="' + b + '"', '',
    '--' + b, 'Content-Type: text/plain; charset=UTF-8', 'Content-Transfer-Encoding: base64', '', base64(m.texte),
    '--' + b, 'Content-Type: text/html; charset=UTF-8', 'Content-Transfer-Encoding: base64', '', base64(m.html),
    '--' + b + '--', '');
  return Utilities.base64EncodeWebSafe(l.join('\r\n'));
}

function base64(t) {
  return Utilities.base64Encode(t, Utilities.Charset.UTF_8).replace(/.{76}/g, '$&\r\n');
}

function entete(t) {
  return /^[\x20-\x7e]*$/.test(t) ? t : '=?UTF-8?B?' + Utilities.base64Encode(t, Utilities.Charset.UTF_8) + '?=';
}
