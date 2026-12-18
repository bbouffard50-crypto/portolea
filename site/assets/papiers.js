/* Portolea — « Bateau et équipage » (D099) : papiers du bateau et de l'équipage gardés dans ce navigateur seulement
   (localStorage, jamais envoyés), lecture de la bande MRZ des passeports, fichier d'équipage pour SailClear (.xlsx écrit
   ici, sans bibliothèque), liste d'équipage imprimable, copie de sauvegarde en JSON. */
(function () {
  'use strict';
  // Textes dans la langue de la page (noyau site.js) ; sous Node (tests), repli identité.
  var T = (typeof window !== 'undefined' && window.portolea && window.portolea.T) || function (s) { return s; };

  var CLE = 'portolea.papiers';
  // ISO 3166 alpha-3 (bande MRZ) → alpha-2 (noms des pays par le navigateur). « D » : Allemagne sur ses passeports.
  var A3 = ('AFGAF ALBAL DZADZ ANDAD AGOAO ATGAG ARGAR ARMAM AUSAU AUTAT AZEAZ BHSBS BHRBH BGDBD BRBBB BLRBY BELBE BLZBZ BENBJ BTNBT ' +
    'BOLBO BIHBA BWABW BRABR BRNBN BGRBG BFABF BDIBI CPVCV KHMKH CMRCM CANCA CAFCF TCDTD CHLCL CHNCN COLCO COMKM COGCG CODCD CRICR ' +
    'CIVCI HRVHR CUBCU CYPCY CZECZ DNKDK DJIDJ DMADM DOMDO ECUEC EGYEG SLVSV GNQGQ ERIER ESTEE SWZSZ ETHET FJIFJ FINFI FRAFR GABGA ' +
    'GMBGM GEOGE DEUDE GHAGH GRCGR GRDGD GTMGT GINGN GNBGW GUYGY HTIHT HNDHN HUNHU ISLIS INDIN IDNID IRNIR IRQIQ IRLIE ISRIL ITAIT ' +
    'JAMJM JPNJP JORJO KAZKZ KENKE KIRKI PRKKP KORKR KWTKW KGZKG LAOLA LVALV LBNLB LSOLS LBRLR LBYLY LIELI LTULT LUXLU MDGMG MWIMW ' +
    'MYSMY MDVMV MLIML MLTMT MHLMH MRTMR MUSMU MEXMX FSMFM MDAMD MCOMC MNGMN MNEME MARMA MOZMZ MMRMM NAMNA NRUNR NPLNP NLDNL NZLNZ ' +
    'NICNI NERNE NGANG MKDMK NORNO OMNOM PAKPK PLWPW PSEPS PANPA PNGPG PRYPY PERPE PHLPH POLPL PRTPT QATQA ROURO RUSRU RWARW KNAKN ' +
    'LCALC VCTVC WSMWS SMRSM STPST SAUSA SENSN SRBRS SYCSC SLESL SGPSG SVKSK SVNSI SLBSB SOMSO ZAFZA SSDSS ESPES LKALK SDNSD SURSR ' +
    'SWESE CHECH SYRSY TWNTW TJKTJ TZATZ THATH TLSTL TGOTG TONTO TTOTT TUNTN TURTR TKMTM TUVTV UGAUG UKRUA AREAE GBRGB USAUS URYUY ' +
    'UZBUZ VUTVU VATVA VENVE VNMVN YEMYE ZMBZM ZWEZW ABWAW AIAAI BMUBM VGBVG CYMKY CUWCW SXMSX MSRMS TCATC PRIPR VIRVI GLPGP MTQMQ ' +
    'GUFGF REURE MYTYT SPMPM BLMBL MAFMF NCLNC PYFPF WLFWF BESBQ HKGHK MACMO GIBGI GRLGL FROFO JEYJE GGYGG IMNIM RKSXK GBDGB GBNGB ' +
    'GBOGB GBSGB D<<DE').split(' ');
  var VERS2 = {};
  A3.forEach(function (x) { VERS2[x.slice(0, 3)] = x.slice(3); });
  var CODES = Object.keys(VERS2).map(function (k) { return VERS2[k]; }).filter(function (v, i, t) { return t.indexOf(v) === i; });

  /* ---- bande MRZ (passeport TD3 : 2 × 44 ; carte d'identité TD1 : 3 × 30) ---- */
  function controle(s) {
    var poids = [7, 3, 1], somme = 0;
    for (var i = 0; i < s.length; i++) {
      var c = s.charAt(i), v = c === '<' ? 0 : /[0-9]/.test(c) ? +c : c.charCodeAt(0) - 55;
      somme += v * poids[i % 3];
    }
    return String(somme % 10);
  }
  function dateMrz(aammjj, naissance) {
    if (!/^\d{6}$/.test(aammjj)) return '';
    var a = +aammjj.slice(0, 2), siecle = naissance ? (a > new Date().getFullYear() % 100 ? 1900 : 2000) : 2000;
    return (siecle + a) + '-' + aammjj.slice(2, 4) + '-' + aammjj.slice(4, 6);
  }
  function pays(a3) { return VERS2[a3] || ''; }
  function noms(zone) {
    var p = zone.split('<<'), nom = p[0].replace(/</g, ' ').trim(), prenoms = (p.slice(1).join(' ') || '').replace(/</g, ' ').trim().split(/\s+/);
    return { nom: nom, prenom: prenoms[0] || '', autres_prenoms: prenoms.slice(1).join(' ') };
  }
  // Lettres que la lecture d'une photo confond avec des chiffres, corrigées là où la bande n'admet que des chiffres.
  var CHIFFRES = { O: '0', Q: '0', D: '0', U: '0', I: '1', L: '1', Z: '2', S: '5', G: '6', T: '7', B: '8' };
  function chiffres(s) { return s.replace(/[A-Z]/g, function (c) { return CHIFFRES[c] || c; }); }
  function lireMrz(texte) {
    var lignes = String(texte || '').toUpperCase().replace(/[ \t]/g, '').replace(/«/g, '<<').split(/\r?\n/).filter(Boolean);
    var l1, l2, numero, cn, nat, ddn, cddn, sexe, exp, cexp, emetteur, ident, doc;
    if (lignes.length >= 2 && lignes[lignes.length - 2].length === 44 && lignes[lignes.length - 1].length === 44) {
      l1 = lignes[lignes.length - 2]; l2 = lignes[lignes.length - 1];
      doc = l1.charAt(0) === 'P' ? 'passeport' : 'identite'; emetteur = l1.slice(2, 5); ident = noms(l1.slice(5));
      numero = l2.slice(0, 9); cn = chiffres(l2.charAt(9)); nat = l2.slice(10, 13); ddn = chiffres(l2.slice(13, 19)); cddn = chiffres(l2.charAt(19));
      sexe = l2.charAt(20); exp = chiffres(l2.slice(21, 27)); cexp = chiffres(l2.charAt(27));
    } else if (lignes.length >= 3 && lignes.slice(-3).every(function (l) { return l.length === 30; })) {
      var t = lignes.slice(-3);
      doc = 'identite'; emetteur = t[0].slice(2, 5); numero = t[0].slice(5, 14); cn = chiffres(t[0].charAt(14));
      ddn = chiffres(t[1].slice(0, 6)); cddn = chiffres(t[1].charAt(6)); sexe = t[1].charAt(7); exp = chiffres(t[1].slice(8, 14)); cexp = chiffres(t[1].charAt(14));
      nat = t[1].slice(15, 18); ident = noms(t[2]);
    } else {
      return { erreur: T('Lignes illisibles : il faut les deux lignes de 44 caractères du passeport (ou les trois de 30 d’une carte d’identité).') };
    }
    var doutes = [];
    if (controle(numero) !== cn) doutes.push(T('numéro'));
    if (controle(ddn) !== cddn) doutes.push(T('date de naissance'));
    if (controle(exp) !== cexp) doutes.push(T('date d’expiration'));
    if (!pays(emetteur)) doutes.push(T('pays de délivrance'));  // sans clé de contrôle : un code inconnu trahit une lettre mal lue
    if (!pays(nat)) doutes.push(T('nationalité'));
    return {
      personne: { document: doc, numero: numero.replace(/</g, ''), pays_emission: pays(emetteur), nationalite: pays(nat),
        naissance: dateMrz(ddn, true), expiration: dateMrz(exp, false), sexe: sexe === 'F' ? 'F' : sexe === 'M' ? 'M' : 'X',
        nom: ident.nom, prenom: ident.prenom, autres_prenoms: ident.autres_prenoms },
      doutes: doutes
    };
  }

  /* ---- texte lu sur une photo ---- */
  function extraireMrz(texte) {
    // Les lignes de la bande : longues, pleines de « < » ; un « < » est souvent lu K, C ou E au milieu des autres.
    var lignes = String(texte || '').toUpperCase().split(/\r?\n/).map(function (l) {
      l = l.replace(/[\s«»]/g, function (c) { return c === '«' || c === '»' ? '<<' : ''; });
      for (var i = 0; i < 2; i++) l = l.replace(/<[KCE]</g, '<<<').replace(/<[KCE]$/, '<<');
      return l.replace(/[^A-Z0-9<]/g, '');
    });
    function mesure(l, n) { return l.length > n ? l.slice(0, n) : l + new Array(n - l.length + 1).join('<'); }
    for (var i = 0; i + 1 < lignes.length; i++) {
      var a = lignes[i], b = lignes[i + 1];
      var k = a.search(/[PIAC][A-Z<][A-Z<]{3}/); if (k > 0 && k <= 3) a = a.slice(k);  // bruit avant le début de la bande
      // Ligne des noms trop longue d'un caractère : un « < » lu « <X » ou « <K » devant un prénom.
      if (a.length === 45) a = a.replace(/(?<!<)<[XKC](?=[A-Z])/, '<');
      // La ligne des noms perd souvent ses « < » de fin : courte, elle est complétée ; la seconde garde sa longueur.
      if (a.length >= 20 && a.length <= 50 && b.length >= 38 && b.length <= 50 && /^[PIAC]/.test(a) && a.indexOf('<<') > 0)
        return mesure(a, 44) + '\n' + mesure(b, 44);
    }
    for (var j = 0; j + 2 < lignes.length; j++) {
      var t = lignes.slice(j, j + 3);
      if (t.every(function (l) { return l.length >= 26 && l.length <= 34; }) && /^[IAC]/.test(t[0]))
        return t.map(function (l) { return mesure(l, 30); }).join('\n');
    }
    return '';
  }
  // Papiers du bateau : pas de modèle commun ; on reconnaît les étiquettes usuelles (français, anglais) et la forme des valeurs.
  var ETIQUETTES = [
    ['nom', /nom du (navire|bateau)|name of (the )?(ship|vessel)|vessel'?s? name|ship'?s name|boat name/i, /^[A-Z0-9][\w' .&-]{1,39}$/i],
    ['immatriculation', /n[°o.]* ?d.?immatriculation|immatriculation|registration (n[°o.]*|number)|official (n[°o.]*|number)|registry (n[°o.]*|number)/i, /^[A-Z0-9][A-Z0-9 \/.-]{2,24}$/i],
    ['port_attache', /port d.?attache|port d.?immatriculation|port of registry|home ?port/i, /^[A-Z][\w' .-]{1,39}$/i],
    ['hin', /\b(hin|cin|win)\b|(num[eé]ro|n[°o.]*) ?de coque|hull (id|identification)/i, /^[A-Z]{2}-?[A-Z0-9]{3}[A-Z0-9]{5}[A-L]\d{3}$/],
    ['mmsi', /\bmmsi\b/i, /^\d{9}$/],
    ['indicatif', /indicatif( radio)?|call ?sign/i, /^[A-Z0-9]{3,8}$/],
    ['longueur', /longueur|length|\bl\.?o\.?a\b|\blht\b|l\.h\.t/i, 'nombre'],
    ['largeur', /largeur|\bbeam\b|breadth/i, 'nombre'],
    ['tirant', /tirant d.?eau|draught|\bdraft\b/i, 'nombre'],
    ['jauge', /jauge|gross tonnage|\btonnage\b|\bgt\b|\bums\b|\btjb\b/i, 'nombre'],
    ['annee', /ann[eé]e|\byear\b|\bbuilt\b|construction/i, /^(19|20)\d\d$/],
    ['proprietaire', /propri[eé]taire|\bowner\b/i, /^[A-Z][\w' .&,-]{2,79}$/i]
  ];
  function valeur(brut, regle) {
    var v = brut.replace(/^[\s:;.=–—-]+/, '').trim();
    if (regle === 'nombre') {
      var m = v.match(/(\d+(?:[.,]\d+)?)\s*(m\b|ft|feet|pieds|')?/i);
      if (!m) return '';
      var n = parseFloat(m[1].replace(',', '.'));
      if (m[2] && /ft|feet|pieds|'/i.test(m[2])) n = Math.round(n * 0.3048 * 100) / 100;
      return String(n);
    }
    if (regle.source.indexOf('(19|20)') >= 0) { var a = v.match(/\b(19|20)\d\d\b/); return a ? a[0] : ''; }
    if (regle.source.indexOf('\\d{9}') >= 0) { var d = v.replace(/\s/g, '').match(/\d{9}/); return d ? d[0] : ''; }
    v = v.split(/\s{3,}|\t/)[0].trim();
    return regle.test(v) ? v : '';
  }
  function extraireBateau(texte) {
    var lignes = String(texte || '').split(/\r?\n/).map(function (l) { return l.trim(); }).filter(Boolean), o = {};
    lignes.forEach(function (l, i) {
      ETIQUETTES.forEach(function (e) {
        if (o[e[0]]) return;
        var m = l.match(e[1]);
        if (!m) return;
        var v = valeur(l.slice(m.index + m[0].length), e[2]) || (lignes[i + 1] ? valeur(lignes[i + 1], e[2]) : '');
        if (v) o[e[0]] = v;
      });
    });
    if (!o.hin) {  // le numéro de coque a une forme assez sûre pour être cherché sans étiquette
      var h = String(texte || '').toUpperCase().match(/\b[A-Z]{2}-?[A-Z0-9]{3}[A-Z0-9]{5}[A-L]\d{3}\b/);
      if (h) o.hin = h[0];
    }
    return o;
  }

  /* ---- fichier .xlsx (zip sans compression) ---- */
  var TABLE_CRC = (function () {
    var t = [];
    for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; }
    return t;
  })();
  function crc32(octets) {
    var c = 0xFFFFFFFF;
    for (var i = 0; i < octets.length; i++) c = TABLE_CRC[(c ^ octets[i]) & 0xFF] ^ (c >>> 8);
    return (c ^ 0xFFFFFFFF) >>> 0;
  }
  function utf8(s) {
    if (typeof TextEncoder !== 'undefined') return new TextEncoder().encode(s);
    return new Uint8Array(Buffer.from(s, 'utf8'));
  }
  function zip(fichiers) {  // [[nom, texte]] → Uint8Array
    var morceaux = [], central = [], decalage = 0;
    function mot(v) { return [v & 0xFF, (v >>> 8) & 0xFF]; }
    function long(v) { return [v & 0xFF, (v >>> 8) & 0xFF, (v >>> 16) & 0xFF, (v >>> 24) & 0xFF]; }
    fichiers.forEach(function (f) {
      var nom = utf8(f[0]), donnees = utf8(f[1]), crc = crc32(donnees), taille = donnees.length;
      var commun = [].concat(mot(20), mot(0x0800), mot(0), mot(0), mot(0x21), long(crc), long(taille), long(taille), mot(nom.length), mot(0));
      var entete = [].concat(long(0x04034b50), commun);
      morceaux.push(new Uint8Array(entete), nom, donnees);
      central.push(new Uint8Array([].concat(long(0x02014b50), mot(20), commun, mot(0), mot(0), mot(0), long(0), long(decalage))), nom);
      decalage += entete.length + nom.length + taille;
    });
    var tailleCentral = central.reduce(function (s, m) { return s + m.length; }, 0);
    var fin = new Uint8Array([].concat(long(0x06054b50), mot(0), mot(0), mot(fichiers.length), mot(fichiers.length), long(tailleCentral), long(decalage), mot(0)));
    var tout = morceaux.concat(central, [fin]), sortie = new Uint8Array(tout.reduce(function (s, m) { return s + m.length; }, 0)), p = 0;
    tout.forEach(function (m) { sortie.set(m, p); p += m.length; });
    return sortie;
  }
  function xml(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function colonne(i) { var s = ''; i++; while (i > 0) { var r = (i - 1) % 26; s = String.fromCharCode(65 + r) + s; i = Math.floor((i - 1) / 26); } return s; }
  function xlsx(feuille, lignes) {
    var M = 'http://schemas.openxmlformats.org/', R = M + 'officeDocument/2006/relationships';
    var donnees = lignes.map(function (l, r) {
      return '<row r="' + (r + 1) + '">' + l.map(function (v, c) {
        return '<c r="' + colonne(c) + (r + 1) + '" t="inlineStr"><is><t xml:space="preserve">' + xml(v) + '</t></is></c>';
      }).join('') + '</row>';
    }).join('');
    var tete = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>';
    return zip([
      ['[Content_Types].xml', tete + '<Types xmlns="' + M + 'package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
        '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>' +
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>'],
      ['_rels/.rels', tete + '<Relationships xmlns="' + M + 'package/2006/relationships"><Relationship Id="rId1" Type="' + R + '/officeDocument" Target="xl/workbook.xml"/></Relationships>'],
      ['xl/workbook.xml', tete + '<workbook xmlns="' + M + 'spreadsheetml/2006/main" xmlns:r="' + R + '"><sheets><sheet name="' + xml(feuille) + '" sheetId="1" r:id="rId1"/></sheets></workbook>'],
      ['xl/_rels/workbook.xml.rels', tete + '<Relationships xmlns="' + M + 'package/2006/relationships"><Relationship Id="rId1" Type="' + R + '/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'],
      ['xl/worksheets/sheet1.xml', tete + '<worksheet xmlns="' + M + 'spreadsheetml/2006/main"><sheetData>' + donnees + '</sheetData></worksheet>']
    ]);
  }

  /* ---- SailClear : modèle « Individuals » de son import Excel ---- */
  var ENTETES = ['FIRST NAME', 'LAST NAME', 'GENDER', 'NATIONALITY', 'DATE OF BIRTH', 'BIRTH COUNTRY', 'DOCUMENT TYPE', 'DOCUMENT ID',
    'COUNTRY OF ISSUE', 'DATE OF ISSUE', 'DOCUMENT EXPIRY DATE', 'RANK', 'MARITAL STATUS'];
  var RANGS = { capitaine: 'Master', equipier: 'Crew', passager: 'Passenger' };
  var ETATS = { celibataire: 'Single', marie: 'Married', divorce: 'Divorced', veuf: 'Widowed' };
  function nomAnglais(code) {
    if (!code) return '';
    try { return new Intl.DisplayNames(['en'], { type: 'region' }).of(code); } catch (e) { return code; }
  }
  function lignesSailClear(equipage) {
    return [ENTETES].concat(equipage.map(function (p) {
      return [[p.prenom, p.autres_prenoms].filter(Boolean).join(' '), p.nom, p.sexe === 'F' ? 'Female' : p.sexe === 'M' ? 'Male' : 'Other',
        nomAnglais(p.nationalite), p.naissance || '', nomAnglais(p.pays_naissance), p.document === 'identite' ? 'National ID Card' : 'Passport',
        p.numero || '', nomAnglais(p.pays_emission), p.emission || '', p.expiration || '', RANGS[p.role] || 'Crew', ETATS[p.etat_civil] || ''];
    }));
  }

  /* ---- rangement local ---- */
  function lire() {
    try { var d = JSON.parse(localStorage.getItem(CLE)); if (d && typeof d === 'object') return { bateau: d.bateau || {}, equipage: d.equipage || [] }; } catch (e) { /* vide */ }
    return { bateau: {}, equipage: [] };
  }
  function ecrire(d) { localStorage.setItem(CLE, JSON.stringify(d)); }
  function bientotExpire(p, jour) {  // la plupart des pays veulent six mois de validité restante
    if (!p.expiration) return false;
    var limite = new Date(jour || Date.now()); limite.setMonth(limite.getMonth() + 6);
    return new Date(p.expiration) < limite;
  }

  var P = { extraireMrz: extraireMrz, extraireBateau: extraireBateau, lireMrz: lireMrz, controle: controle, xlsx: xlsx, zip: zip, crc32: crc32, lignesSailClear: lignesSailClear, bientotExpire: bientotExpire, VERS2: VERS2 };
  if (typeof module !== 'undefined' && module.exports) { module.exports = P; return; }

  /* ---- page ---- */
  var racine = document.querySelector('[data-panneau="papiers"]');
  if (!racine) return;
  var LANGUE = document.documentElement.lang || 'fr';
  var dire = (window.portolea && window.portolea.dire) || function (t) { window.alert(t); };
  var formBateau = racine.querySelector('[data-papiers-bateau]'), formPersonne = racine.querySelector('[data-papiers-personne]');
  var liste = racine.querySelector('[data-equipage]'), vide = racine.querySelector('[data-equipage-vide]');
  var retourMrz = racine.querySelector('.k-mrz-retour'), enCours = -1;

  var affichage = (function () { try { return new Intl.DisplayNames([LANGUE], { type: 'region' }); } catch (e) { return null; } })();
  function nomPays(c) { return c ? (affichage ? affichage.of(c) : c) : ''; }
  var tries = CODES.slice().sort(function (a, b) { return nomPays(a).localeCompare(nomPays(b), LANGUE); });
  racine.querySelectorAll('select[data-pays]').forEach(function (s) {
    tries.forEach(function (c) { var o = document.createElement('option'); o.value = c; o.textContent = nomPays(c); s.appendChild(o); });
  });

  function remplir(form, valeurs) {
    Array.prototype.forEach.call(form.elements, function (el) { if (el.name) el.value = valeurs[el.name] == null ? '' : valeurs[el.name]; });
  }
  function relever(form) {
    var o = {};
    Array.prototype.forEach.call(form.elements, function (el) { if (el.name && el.value.trim()) o[el.name] = el.value.trim(); });
    return o;
  }
  var esc = window.portolea.esc;
  var ROLES = { capitaine: T('Capitaine'), equipier: T('Équipier'), passager: T('Passager') };

  function afficher() {
    var d = lire();
    remplir(formBateau, d.bateau);
    liste.innerHTML = d.equipage.map(function (p, i) {
      var alerte = bientotExpire(p) ? ' <span class="n-badge n-badge--attention">' + T('Pièce valable moins de 6 mois') + '</span>' : '';
      return '<li class="k-personne"><div><strong>' + esc([p.prenom, p.nom].filter(Boolean).join(' ') || T('Sans nom')) + '</strong> · ' +
        esc(ROLES[p.role] || T('Équipier')) + (p.nationalite ? ' · ' + esc(nomPays(p.nationalite)) : '') + alerte + '</div>' +
        '<div class="k-actions"><button class="n-btn n-btn--discret" type="button" data-modifier="' + i + '">' + T('Modifier') + '</button>' +
        '<button class="n-btn n-btn--discret" type="button" data-retirer="' + i + '">' + T('Retirer') + '</button></div></li>';
    }).join('');
    vide.hidden = d.equipage.length > 0;
  }
  function ouvrirPersonne(i) {
    var d = lire();
    enCours = i;
    formPersonne.reset();
    remplir(formPersonne, i >= 0 ? d.equipage[i] : { role: d.equipage.length ? 'equipier' : 'capitaine', document: 'passeport' });
    racine.querySelector('[data-titre-personne]').textContent = i >= 0 ? T('Modifier une personne') : T('Ajouter une personne');
    retourMrz.hidden = true; racine.querySelector('[data-retour-passeport]').hidden = true;
    formPersonne.hidden = false;
    formPersonne.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  formBateau.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var d = lire(); d.bateau = relever(formBateau); ecrire(d);
    dire(T('Bateau enregistré sur cet appareil.'));
  });
  racine.querySelector('[data-ajouter-personne]').addEventListener('click', function () { ouvrirPersonne(-1); });
  racine.querySelector('[data-annuler-personne]').addEventListener('click', function () { formPersonne.hidden = true; });
  liste.addEventListener('click', function (ev) {
    var b = ev.target.closest('button');
    if (!b) return;
    if (b.hasAttribute('data-modifier')) ouvrirPersonne(+b.getAttribute('data-modifier'));
    if (b.hasAttribute('data-retirer') && window.confirm(T('Retirer cette personne de cet appareil ?'))) {
      var d = lire(); d.equipage.splice(+b.getAttribute('data-retirer'), 1); ecrire(d); afficher();
    }
  });
  racine.querySelector('[data-lire-mrz]').addEventListener('click', function () {
    var r = lireMrz(formPersonne.querySelector('.k-mrz').value);
    retourMrz.hidden = false;
    retourMrz.className = 'n-alerte k-mrz-retour ' + (r.erreur || r.doutes.length ? 'n-alerte--attention' : 'n-alerte--succes');
    if (r.erreur) { retourMrz.textContent = r.erreur; return; }
    var garde = relever(formPersonne);
    remplir(formPersonne, Object.assign(garde, r.personne));
    retourMrz.textContent = r.doutes.length ? T('Lu, mais à vérifier : {doutes} (un caractère a sans doute été mal lu).', { doutes: r.doutes.join(', ') })
      : T('Passeport lu. Vérifiez les champs, puis enregistrez.');
  });
  formPersonne.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var p = relever(formPersonne), d = lire();
    if (!p.nom && !p.prenom) { dire(T('Il faut au moins un nom.')); return; }
    if (enCours >= 0) d.equipage[enCours] = p; else d.equipage.push(p);
    ecrire(d); formPersonne.hidden = true; afficher();
    dire(T('Enregistré sur cet appareil.'));
  });

  /* ---- lecture des photos, sur l'appareil (Tesseract.js, chargé au premier usage) ---- */
  var LECTEUR = '/assets/vendor/tesseract', lecteur = null;
  function ocr(etat) {
    if (!lecteur) {
      etat(T('Préparation du lecteur (la première fois : environ 8 Mo à télécharger)…'));
      lecteur = new Promise(function (ok, ko) {
        var s = document.createElement('script'); s.src = LECTEUR + '/tesseract.min.js'; s.onload = ok; s.onerror = ko; document.head.appendChild(s);
      }).then(function () {
        return window.Tesseract.createWorker('eng', 1, { workerPath: LECTEUR + '/worker.min.js', corePath: LECTEUR, langPath: LECTEUR, gzip: false, workerBlobURL: false });
      });
      lecteur.catch(function () { lecteur = null; });
    }
    return lecteur;
  }
  function bitmapDe(fichier) {  // redressée selon l'EXIF ; repli par <img> pour les formats que seul l'affichage sait ouvrir (HEIC sur Safari)
    return createImageBitmap(fichier, { imageOrientation: 'from-image' }).catch(function () {
      return new Promise(function (ok, ko) {
        var url = URL.createObjectURL(fichier), img = new Image();
        img.onload = function () { URL.revokeObjectURL(url); ok(createImageBitmap(img)); };
        img.onerror = function () { URL.revokeObjectURL(url); ko(new Error('format')); };
        img.src = url;
      });
    });
  }
  function seuiller(ctx, l, h) {  // noir et blanc au seuil d'Otsu : la bande se détache du fond guilloché
    var d = ctx.getImageData(0, 0, l, h), px = d.data, histo = new Array(256).fill(0), n = l * h, i;
    for (i = 0; i < px.length; i += 4) histo[(px[i] * 0.299 + px[i + 1] * 0.587 + px[i + 2] * 0.114) | 0]++;
    var somme = 0, sb = 0, wb = 0, max = 0, seuil = 128;
    for (i = 0; i < 256; i++) somme += i * histo[i];
    for (i = 0; i < 256; i++) {
      wb += histo[i]; if (!wb) continue;
      var wf = n - wb; if (!wf) break;
      sb += i * histo[i];
      var mb = sb / wb, mf = (somme - sb) / wf, v = wb * wf * (mb - mf) * (mb - mf);
      if (v > max) { max = v; seuil = i; }
    }
    for (i = 0; i < px.length; i += 4) { var g = (px[i] * 0.299 + px[i + 1] * 0.587 + px[i + 2] * 0.114) > seuil ? 255 : 0; px[i] = px[i + 1] = px[i + 2] = g; }
    ctx.putImageData(d, 0, 0);
  }
  function inclinaison(bmp, rot) {  // degrés à corriger : l'angle où les bords des lettres s'alignent le mieux en lignes
    var e = 700 / Math.max(bmp.width, bmp.height), l = Math.round(bmp.width * e), h = Math.round(bmp.height * e);
    var c = document.createElement('canvas'); c.width = l; c.height = h;
    var ctx = c.getContext('2d'); ctx.drawImage(bmp, 0, 0, l, h);
    var px = ctx.getImageData(0, 0, l, h).data, pts = [], x, y;
    for (y = 1; y < h - 1; y++) for (x = 1; x < l - 1; x++) {
      var i = (y * l + x) * 4, d = Math.abs(px[i] - px[i + 4]) + Math.abs(px[i + 1] - px[i + 5]);
      if (d > 70) pts.push(x - l / 2, y - h / 2);
    }
    if (pts.length < 200) return 0;
    var meilleur = 0, max = -1;
    for (var a = -12; a <= 12; a += 0.5) {
      var r = (a + rot) * Math.PI / 180, cs = Math.cos(r), sn = Math.sin(r), bacs = new Float64Array(2 * (l + h)), n = 0;
      for (var k = 0; k < pts.length; k += 2) { var yy = Math.round(pts[k] * sn + pts[k + 1] * cs) + l + h; bacs[yy]++; }
      var s = 0, s2 = 0;
      for (n = 0; n < bacs.length; n++) { s += bacs[n]; s2 += bacs[n] * bacs[n]; }
      var v = s2 - s * s / bacs.length;
      if (v > max) { max = v; meilleur = a; }
    }
    return meilleur;
  }
  function vue(bmp, o) {  // o : rot (0, 90, 180, 270), incl (degrés en plus), bas (part gardée en bas, 0 = tout), seuil
    var tourne = o.rot === 90 || o.rot === 270, W = tourne ? bmp.height : bmp.width, H = tourne ? bmp.width : bmp.height;
    var y0 = o.bas ? Math.round(H * (1 - o.bas)) : 0, hz = H - y0, e = Math.min(3, (o.bas ? 2400 / W : 2400 / Math.max(W, H)));
    var c = document.createElement('canvas'), l = Math.round(W * e), h = Math.round(hz * e);
    c.width = l; c.height = h;
    var ctx = c.getContext('2d');
    ctx.filter = 'grayscale(1) contrast(1.4)';
    ctx.scale(e, e); ctx.translate(0, -y0);
    ctx.translate(W / 2, H / 2); ctx.rotate((o.rot + (o.incl || 0)) * Math.PI / 180); ctx.drawImage(bmp, -bmp.width / 2, -bmp.height / 2);
    if (o.seuil) { ctx.setTransform(1, 0, 0, 1, 0, 0); seuiller(ctx, l, h); }
    return c;
  }
  function imageDe(fichier, basSeulement) { return bitmapDe(fichier).then(function (b) { return vue(b, { rot: 0, bas: basSeulement ? 0.45 : 0 }); }); }
  function illisible(f) {
    return /hei[cf]/i.test(f.type + ' ' + f.name) ? T('Photo au format HEIC (iPhone) : ce navigateur ne sait pas l’ouvrir. Faites la photo depuis le téléphone, ou enregistrez-la en JPEG.')
      : T('Cette image ne s’ouvre pas sur cet appareil. Essayez une photo JPEG ou PNG.');
  }
  function retour(el, texte, genre) { el.hidden = false; el.className = 'n-alerte k-photo-retour' + (genre ? ' n-alerte--' + genre : ''); el.textContent = texte; }
  function choisiPhoto(input, lire) {
    input.addEventListener('change', function () {
      var f = input.files[0]; input.value = '';
      if (!f) return;
      if (!/^image\//.test(f.type)) { lire(null, T('Choisissez une photo ou une image (JPEG, PNG). Les PDF ne sont pas encore lus.')); return; }
      lire(f);
    });
  }
  var retourPasseport = racine.querySelector('[data-retour-passeport]');
  // Bande MRZ d'une photo, lue ici : {meilleur: {mrz, lu} ou null, textes}. Aussi pour la bourse aux équipiers (D120 lot 3).
  function lirePhotoMrz(f, dit) {
    var meilleur = null, textes = [], bmp = null, pentes = {};
    // Du plus probable au moins probable ; on s'arrête dès que les trois clés de contrôle tombent juste.
    var ESSAIS = [{ rot: 0, bas: 0.4, seuil: true }, { rot: 0, bas: 0.4 }, { rot: 0, bas: 0, seuil: true }, { rot: 0, bas: 0, psm: '11' },
      { rot: 270, bas: 0.4, seuil: true }, { rot: 90, bas: 0.4, seuil: true }, { rot: 180, bas: 0.4, seuil: true }];
    return bitmapDe(f).catch(function () { throw new Error('format'); }).then(function (b) { bmp = b; return ocr(dit); }).then(function (w) {
      return ESSAIS.reduce(function (suite, o, n) {
        return suite.then(function (fini) {
          if (fini) return true;
          dit(T('Lecture de la photo… (essai {n} sur {total})', { n: n + 1, total: ESSAIS.length }));
          if (!(o.rot in pentes)) pentes[o.rot] = inclinaison(bmp, o.rot);
          var vu = vue(bmp, Object.assign({ incl: pentes[o.rot] }, o));
          return w.setParameters({ tessedit_char_whitelist: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<', tessedit_pageseg_mode: o.psm || '6' })
            .then(function () { return w.recognize(vu); }).then(function (r) {
              textes.push(r.data.text);
              var mrz = extraireMrz(r.data.text), lu = mrz && lireMrz(mrz);
              if (lu && !lu.erreur && (!meilleur || lu.doutes.length < meilleur.lu.doutes.length)) meilleur = { mrz: mrz, lu: lu };
              return !!(meilleur && !meilleur.lu.doutes.length);
            });
        });
      }, Promise.resolve(false));
    }).then(function () { return { meilleur: meilleur, textes: textes }; });
  }
  choisiPhoto(racine.querySelector('[data-photo-passeport]'), function (f, erreur) {
    var dit = function (x, g) { retour(retourPasseport, x, g); };
    if (!f) { dit(erreur, 'attention'); return; }
    lirePhotoMrz(f, dit).then(function (r) {
      var meilleur = r.meilleur, textes = r.textes;
      var detail = racine.querySelector('[data-texte-lu-passeport]');
      detail.hidden = !textes.join('').trim(); detail.querySelector('pre').textContent = textes.map(function (x, n) { return T('— essai {n} —', { n: n + 1 }) + '\n' + x.trim(); }).join('\n\n');
      if (!meilleur) { dit(T('Bande du passeport introuvable sur la photo. Reprenez-la à plat, sans reflet, les deux lignes du bas bien nettes, ou saisissez à la main.'), 'attention'); return; }
      formPersonne.querySelector('.k-mrz').value = meilleur.mrz;
      remplir(formPersonne, Object.assign(relever(formPersonne), meilleur.lu.personne));
      if (meilleur.lu.doutes.length) dit(T('Lu, mais à vérifier : {doutes}. Corrigez le champ, ou les deux lignes ci-dessous puis « Lire ».', { doutes: meilleur.lu.doutes.join(', ') }), 'attention');
      else dit(T('Passeport lu. Vérifiez les champs, puis enregistrez.'), 'succes');
    }).catch(function (x) { dit(x && x.message === 'format' ? illisible(f) : T('La lecture n’a pas pu se faire sur cet appareil. Saisissez à la main.'), 'danger'); });
  });
  var retourBateau = racine.querySelector('[data-retour-bateau]'), texteLu = racine.querySelector('[data-texte-lu-bateau]');
  var NOMS_CHAMPS = { nom: T('nom'), immatriculation: T('immatriculation'), port_attache: T('port d’attache'), hin: T('numéro de coque'), mmsi: 'MMSI',
    indicatif: T('indicatif'), longueur: T('longueur'), largeur: T('largeur'), tirant: T('tirant d’eau'), jauge: T('jauge'), annee: T('année'), proprietaire: T('propriétaire') };
  // Tout le texte d'une photo (acte de francisation, diplôme), lu ici.
  function lirePhotoTexte(f, dit) {
    return ocr(dit).then(function (w) {
      dit(T('Lecture de la photo…'));
      return w.setParameters({ tessedit_char_whitelist: '', tessedit_pageseg_mode: '3' })
        .then(function () { return imageDe(f, false); }).then(function (c) { return w.recognize(c); });
    }).then(function (r) { return r.data.text; });
  }
  window.portolea.lecture = { mrz: lirePhotoMrz, texte: lirePhotoTexte, illisible: illisible };
  choisiPhoto(racine.querySelector('[data-photo-bateau]'), function (f, erreur) {
    var dit = function (x, g) { retour(retourBateau, x, g); };
    if (!f) { dit(erreur, 'attention'); return; }
    ocr(dit).then(function (w) {
      dit(T('Lecture de la photo…'));
      return w.setParameters({ tessedit_char_whitelist: '', tessedit_pageseg_mode: '3' })
        .then(function () { return imageDe(f, false); }).then(function (c) { return w.recognize(c); });
    }).then(function (r) {
      var trouve = extraireBateau(r.data.text), cles = Object.keys(trouve);
      texteLu.hidden = !r.data.text.trim(); texteLu.querySelector('pre').textContent = r.data.text;
      cles.forEach(function (k) { if (formBateau.elements[k]) formBateau.elements[k].value = trouve[k]; });
      if (cles.length) dit(T('Rempli : {champs}. Vérifiez, complétez, puis enregistrez.', { champs: cles.map(function (k) { return NOMS_CHAMPS[k]; }).join(', ') }), 'succes');
      else dit(T('Aucun champ reconnu. Le texte lu est ci-dessous, pour le recopier ; ou reprenez la photo bien à plat.'), 'attention');
    }).catch(function () {
      bitmapDe(f).then(function () { dit(T('La lecture n’a pas pu se faire sur cet appareil. Saisissez à la main.'), 'danger'); }, function () { dit(illisible(f), 'danger'); });
    });
  });

  function telecharger(nom, contenu, type) {
    var url = URL.createObjectURL(new Blob([contenu], { type: type })), a = document.createElement('a');
    a.href = url; a.download = nom; document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }
  function nomFichier(d, base) { return base + (d.bateau.nom ? '-' + d.bateau.nom.replace(/[^\w-]+/g, '-') : '') + '.'; }

  racine.querySelector('[data-sailclear]').addEventListener('click', function () {
    var d = lire();
    if (!d.equipage.length) { dire(T('Ajoutez d’abord l’équipage.')); return; }
    telecharger(nomFichier(d, 'Individuals') + 'xlsx', xlsx('Individuals', lignesSailClear(d.equipage)),
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
  });

  racine.querySelector('[data-imprimer-liste]').addEventListener('click', function () {
    var d = lire(), b = d.bateau;
    if (!d.equipage.length) { dire(T('Ajoutez d’abord l’équipage.')); return; }
    var ordre = d.equipage.slice().sort(function (x, y) { return (x.role === 'capitaine' ? 0 : 1) - (y.role === 'capitaine' ? 0 : 1); });
    var bateau = [[T('Vessel / Bateau'), b.nom], [T('Flag / Pavillon'), nomAnglais(b.pavillon)], [T('Registration / Immatriculation'), b.immatriculation],
      [T('Home port / Port d’attache'), b.port_attache], ['Type', b.type], [T('LOA / Longueur (m)'), b.longueur], [T('Gross tonnage / Jauge'), b.jauge],
      ['MMSI', b.mmsi], [T('Call sign / Indicatif'), b.indicatif], [T('Owner / Propriétaire'), b.proprietaire]]
      .filter(function (x) { return x[1]; }).map(function (x) { return '<tr><th>' + esc(x[0]) + '</th><td>' + esc(x[1]) + '</td></tr>'; }).join('');
    var lignes = ordre.map(function (p, i) {
      return '<tr><td>' + (i + 1) + '</td><td>' + esc(p.nom || '') + '</td><td>' + esc([p.prenom, p.autres_prenoms].filter(Boolean).join(' ')) + '</td><td>' +
        esc(RANGS[p.role] || 'Crew') + '</td><td>' + esc(nomAnglais(p.nationalite)) + '</td><td>' + esc(p.naissance || '') + '</td><td>' +
        esc(nomAnglais(p.pays_naissance)) + '</td><td>' + esc(p.numero || '') + '</td><td>' + esc(p.expiration || '') + '</td></tr>';
    }).join('');
    var page = '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Crew list</title><style>' +
      'body{font:12px/1.4 system-ui,sans-serif;margin:24px;color:#000}h1{font-size:20px;margin:0 0 12px}table{border-collapse:collapse;width:100%;margin:0 0 16px}' +
      'th,td{border:1px solid #444;padding:4px 6px;text-align:left;vertical-align:top}.b th{width:34%;background:#eee}thead th{background:#eee}' +
      '.s{display:flex;gap:48px;margin-top:32px}.s div{flex:1;border-top:1px solid #000;padding-top:4px}@media print{body{margin:0}}</style></head><body>' +
      '<h1>' + T('Crew list / Liste d’équipage') + '</h1><table class="b">' + bateau + '</table>' +
      '<table><thead><tr><th>#</th><th>' + T('Surname / Nom') + '</th><th>' + T('Given names / Prénoms') + '</th><th>Rank</th><th>Nationality</th><th>Date of birth</th>' +
      '<th>Place of birth</th><th>Passport No.</th><th>Expiry</th></tr></thead><tbody>' + lignes + '</tbody></table>' +
      '<p>' + T('Total persons on board / Personnes à bord : {n}', { n: ordre.length }) + '</p>' +
      '<div class="s"><div>Date, port</div><div>' + T('Master’s signature / Signature du capitaine') + '</div></div></body></html>';
    var f = window.open('', '_blank');
    if (!f) { dire(T('Autorisez l’ouverture d’une fenêtre pour imprimer la liste.')); return; }
    f.document.write(page); f.document.close(); f.focus(); setTimeout(function () { f.print(); }, 300);
  });

  racine.querySelector('[data-copie-enregistrer]').addEventListener('click', function () {
    var d = lire();
    telecharger(nomFichier(d, 'portolea-papiers') + 'json', JSON.stringify({ portolea: 'papiers', version: 1, bateau: d.bateau, equipage: d.equipage }, null, 1), 'application/json');
  });
  racine.querySelector('[data-copie-ouvrir]').addEventListener('change', function (ev) {
    var f = ev.target.files[0];
    if (!f) return;
    f.text().then(function (t) {
      var d = JSON.parse(t);
      if (d.portolea !== 'papiers' || !Array.isArray(d.equipage)) throw new Error('format');
      if (!window.confirm(T('Remplacer les papiers de cet appareil par ceux de la copie ?'))) return;
      ecrire({ bateau: d.bateau || {}, equipage: d.equipage }); afficher(); dire(T('Copie ouverte.'));
    }).catch(function () { dire(T('Ce fichier n’est pas une copie de papiers Portolea.')); });
    ev.target.value = '';
  });
  racine.querySelector('[data-papiers-effacer]').addEventListener('click', function () {
    if (!window.confirm(T('Effacer de cet appareil le bateau et tout l’équipage ? Gardez une copie si vous en aurez encore besoin.'))) return;
    localStorage.removeItem(CLE); formBateau.reset(); formPersonne.hidden = true; afficher(); dire(T('Papiers effacés de cet appareil.'));
  });

  afficher();
})();
