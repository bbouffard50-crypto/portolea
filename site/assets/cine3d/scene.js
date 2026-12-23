/* Portolea — cinéma 3D : la scène. Branche ciel, mer, vent et bateau dans la carte MapLibre (couches personnalisées) et leur
   donne le contexte `c` (CONTRAT.md ; choix et mesures : scene/RAPPORT.md). creer(carte, options) → null sans WebGL2 ;
   regler(etat) à chaque image ou changement (sans etat.temps : horloge réelle ; etat.taillePx : le pion ; etat.lisser === false :
   aucun lissage, l'image ne dépend que de etat ; etat.heureSuivie : l'appelant fait avancer l'heure lui-même, aucun saut n'est
   fondu), qui rend la longueur du pion (px CSS) ; soleil() ; pret() ; retirer(). Null aussi
   sans couche color-relief, si le bateau ne se crée pas ou si la création lève : la carte est alors rendue intacte, la page reste
   en 2D. */
(function () {
  'use strict';
  var RAD = Math.PI / 180, R = 6371008.8, TOUR = 2 * Math.PI * R;   // rayon de MapLibre
  var NS = 48, LARGE = '#124f8c', PALIERS = [1, 0.5, 0], T = 'EXT_disjoint_timer_query_webgl2';
  // Ciel sous la carte ; mer, ombres, brume, voile après toutes les couches drapées sur le relief (une seule pile de textures : la
  // mer lit la carte peinte pour ne rien poser sur la terre), sous les noms ; bateau au-dessus de tout.
  var PASSES = [['ciel', 'ciel'], ['mer', 'mer'], ['vent', 'ombres'], ['brume', 'brume'], ['ciel', 'voile'], ['ciel', 'lumieres'], ['bateau', 'bateau']];
  // Pendant le cinéma : routes (zigzags sur le relief) et frontières effacées par la peinture, sans transition (le relief garde en
  // texture la première image d'une transition) ; la nuit, noms clairs sur halo d'encre ; au-delà de 76°, noms de pays, d'îles et
  // de régions effacés (ils flotteraient sur l'horizon).
  var TRAITS = /^(roads_|boundaries)/, SEC = { duration: 0, delay: 0 }, NUIT = { 'text-color': '#f1e7c9', 'text-halo-color': 'rgba(13,35,49,0.6)' };
  var HAUTS = ['earth_label_islands', 'places_region', 'places_country'];
  // Brouillard du relief appliqué à la couleur seule, l'alpha de la surface gardé (RAPPORT §2).
  var FOG = 'linearToGamma(mix(surface_color_linear,', FOG2 = 'surface_color.a*linearToGamma(mix(gammaToLinear(vec4(surface_color.rgb/max(surface_color.a,1e-4),1.)),';

  function mercY(lat) { return 0.5 - Math.log(Math.tan(Math.PI / 4 + lat * RAD / 2)) / (2 * Math.PI); }
  function nombre(v, d) { return typeof v === 'number' ? v : d; }
  function cadre(b, e, trou) {   // un trou tourne dans l'autre sens
    var r = [[b[0] + e, b[1] + e], [b[0] + e, b[3] - e], [b[2] - e, b[3] - e], [b[2] - e, b[1] + e], [b[0] + e, b[1] + e]];
    return trou ? r.reverse() : r;
  }

  // o = inverse de m (4 × 4, en doubles), Gauss-Jordan sans allocation.
  var A = new Float64Array(32);
  function inverser(m, o) {
    var i, j, k, p, t;
    for (i = 0; i < 4; i++) for (j = 0; j < 4; j++) { A[i * 8 + j] = m[j * 4 + i]; A[i * 8 + 4 + j] = i === j ? 1 : 0; }
    for (k = 0; k < 4; k++) {
      p = k;
      for (i = k + 1; i < 4; i++) if (Math.abs(A[i * 8 + k]) > Math.abs(A[p * 8 + k])) p = i;
      if (p !== k) for (j = 0; j < 8; j++) { t = A[k * 8 + j]; A[k * 8 + j] = A[p * 8 + j]; A[p * 8 + j] = t; }
      t = 1 / A[k * 8 + k];
      for (j = 0; j < 8; j++) A[k * 8 + j] *= t;
      for (i = 0; i < 4; i++) if (i !== k) { t = A[i * 8 + k]; for (j = 0; j < 8; j++) A[i * 8 + j] -= t * A[k * 8 + j]; }
    }
    for (i = 0; i < 4; i++) for (j = 0; j < 4; j++) o[j * 4 + i] = A[i * 8 + 4 + j];
  }

  // À plat, MapLibre ne brouille pas le lointain : la scène le fait (sa formule, ses couleurs).
  function moduleBrume(B) {
    return { creer: function (gl) {
      var p = gl.createProgram(), vao = gl.createVertexArray(), u = {};
      [[gl.VERTEX_SHADER, `#version 300 es
uniform mat4 uInv; out vec3 vA, vB;
void main() { vec2 v = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2) * 2. - 1.;
  vec4 a = uInv * vec4(v, -1., 1.), b = uInv * vec4(v, 1., 1.); vA = a.xyz / a.w; vB = b.xyz / b.w; gl_Position = vec4(v, 0., 1.); }`],
      [gl.FRAGMENT_SHADER, `#version 300 es
precision highp float;
uniform mat4 uMvp; uniform vec4 uB; uniform vec3 uF, uH; uniform float uM; in vec3 vA, vB; out vec4 o;
void main() {
  vec3 d = vB - vA; if (d.z >= 0.) discard;
  float w = (uMvp * vec4(vA - d * (vA.z / d.z), 1.)).w, b = uB.y / (uB.y - uB.x) * (1. - uB.x / w);
  if (w > uB.y || b <= uB.z) discard;
  float a = 1. - pow(1. - pow((b - uB.z) / (1. - uB.z), 2.) * uB.w, 1.5);   // mélange sRGB ≈ linéaire de MapLibre
  o = vec4(pow(mix(uF, uH, smoothstep(0., 1., max((b - uM) / (1. - uM), 0.))), vec3(1. / 2.2)) * a, a);
}`]].forEach(function (x) {
        var s = gl.createShader(x[0]); gl.shaderSource(s, x[1]); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error('cine3d brume : ' + gl.getShaderInfoLog(s));
        gl.attachShader(p, s); gl.deleteShader(s);
      });
      gl.linkProgram(p);
      ['uInv', 'uMvp', 'uB', 'uF', 'uH', 'uM'].forEach(function (k) { u[k] = gl.getUniformLocation(p, k); });
      return {
        dessiner: function (c) {
          if (!B.actif) return;
          gl.useProgram(p); gl.bindVertexArray(vao);
          gl.disable(gl.DEPTH_TEST); gl.depthMask(false); gl.disable(gl.STENCIL_TEST); gl.disable(gl.CULL_FACE); gl.colorMask(true, true, true, true);
          gl.enable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
          gl.uniformMatrix4fv(u.uInv, false, c.mvpInverse); gl.uniformMatrix4fv(u.uMvp, false, c.mvp);
          gl.uniform4f(u.uB, c.brume[0], c.brume[1], c.brume[2], c.brume[3]);
          gl.uniform3fv(u.uF, B.f); gl.uniform3fv(u.uH, B.h); gl.uniform1f(u.uM, B.melange);
          gl.drawArrays(gl.TRIANGLES, 0, 3);
          gl.bindVertexArray(null);
        },
        liberer: function () { gl.deleteProgram(p); gl.deleteVertexArray(vao); }
      };
    } };
  }

  function creer(carte, options) {
    var gl = carte.getCanvas().getContext('webgl2');
    // Sans relief coloré, la mer 3D n'a pas de fond sur quoi se poser (voile d'eau opaque, mer laiteuse) : la 2D reste.
    if (!gl || !carte.style || !carte.getStyle().layers.some(function (l) { return l.type === 'color-relief'; })) return null;
    options = options || {};
    // options.sousLaTerre (essais) : l'ancienne mer, sous cette couche (la pile drapée coupée en deux, réserve doublée)
    var cine = window.portolea.cine3d, sous = options.sousLaTerre || 'earth', dessous = !!options.sousLaTerre, taillePx = options.taillePx || 110, qualiteFixe = options.qualite;
    var B = { actif: false, f: [1, 1, 1], h: [1, 1, 1], melange: 0.8 }, mods = { brume: moduleBrume(B) }, instances = {}, etat = null, vivante = true, pertes = 0;
    Object.keys(options.modules || {}).forEach(function (nom) { mods[nom] = options.modules[nom]; });
    var c = { passe: '', mvp: new Float32Array(16), mvpInverse: new Float32Array(16), camera: [0, 0, 0], origine: [0, 0], vitesseMonde: [0, 0],
      temps: 0, taille: [1, 1], dpr: 1, mpp: 1, echelle: 1, qualite: qualiteFixe == null ? 1 : qualiteFixe, soleil: null, vent: { dir: 90, force: 0 },
      bateau: { x: 0, y: 0, cap: 0, type: 'cata', longueur: 12.8, echelle: 1, vitesse: 0, moteur: false, auPort: false, ferlage: 0 },
      sillage: new Float32Array(NS * 3), sillageN: 0, heure: 12, brume: [1, 2, 1, 0, 0], pas: 1 / 60, derive: [0, 0], brouillard: B.f,
      merc: [0, 0, 1], lumieres: null };   // merc : Mercator du bateau et échelle ; lumieres : villes éclairées la nuit (page)
    var L = new Float64Array(16), I = new Float64Array(16), piles = 1, image = 0, retouches = {}, brumee = false, px = taillePx;
    var ox = 0, oy = 0, k = 1, lat = 0, lng0 = null, tPrec = null, vitesseSure = false, t0 = performance.now(), horloge = true, sol = [NaN, NaN, NaN];
    var tImage = 0, moy = 16, cout = 0, lent = 0, vite = 0, tMontee = -1e9, niveau = 0, voulu = 0, tVoulu = 0, tBaisse = 0, tChange = -1e9, base = 0, vaine = 0, enChaine = false;
    var pasM = 1 / 60, ferl = null, venu = false, avantBaisse = 0, saut = false, cam = [NaN, 0, 0], tDebut = performance.now();
    var mini = 0, zMini = 0, wMini = 0, tLent = 0, hCible = NaN, hDecal = 0, tDecal = -1e9, panne = false;
    var minuteur = gl.getExtension(T), requetes = [], libres = [], enVol = null, nocturne = false, incline = false, symboles = [];
    // Densité : 2 au plus avec un minuteur GPU sur un écran à souris (la qualité automatique sait descendre à 1,5 puis 1) ; 1,5 sans
    // minuteur ou sur écran tactile. Réserve du relief bornée à 32 textures sur petit écran ou écran tactile (mémoire partagée).
    var tactile = !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches), eaux = [];
    var prAvant = carte.getPixelRatio(), pr = Math.min(prAvant, options.densite || Math.min(options.dprMax || 2, minuteur && !tactile ? 2 : 1.5));   // densite : essais
    var petit = tactile || Math.min(carte.transform.width, carte.transform.height) < 700;
    var source = gl.shaderSource, sienne = Object.prototype.hasOwnProperty.call(gl, 'shaderSource');
    var st0 = carte.style.stylesheet, tr0 = st0 && Object.prototype.hasOwnProperty.call(st0, 'transition') ? st0.transition : undefined;

    function creerModules() {
      ['ciel', 'mer', 'vent', 'bateau', 'brume'].forEach(function (nom) {
        var m = mods[nom] || cine[nom];
        if (m) try { instances[nom] = m.creer(gl); } catch (e) { console.error('cine3d ' + nom + ' : ' + e.message); }
      });
      if (carte.painter && carte.painter.context) carte.painter.context.setDirty();
      return !!instances.bateau;   // sans bateau, pas de cinéma 3D (un sillage seul, sans personne)
    }
    // Le bateau en panne en cours de route : on rend la main à la page, hors du dessin.
    function enPanne() {
      if (panne) return;
      panne = true;
      setTimeout(function () { if (!vivante) return; scene.retirer(); if (options.abandon) options.abandon(); }, 0);
    }
    function pool() { var r = carte.painter && carte.painter.renderToTexture; return r && r.pool; }

    /* Si une couche coupe la pile drapée sur le relief, la réserve de textures recyclerait celles de l'autre pile et tout serait
       repeint à chaque image. Elle se règle sur piles × tuiles (64 au plus, 32 sur petit écran ; sans plancher) et garde les
       textures des deux dernières images ; au plafond, elle reprend la plus récente (la plus ancienne ferait tout repeindre). */
    function rapiecer() {
      var r = pool(), t = r && carte.painter.renderToTexture._renderableTiles;
      if (!r || typeof r._createObject !== 'function' || !r._recentlyUsed || !r._objects || !t) return;
      if (!r.cine3d) {   // le compteur d'images est porté par la réserve : il ne repart jamais de zéro (re-entrée : « Revoir »)
        var servir = r.useObject, prendre = r.getOrCreateFreeObject;
        r.cine3d = r._size; r.cine3dN = r._objects.length; r.cine3dImage = r.cine3dImage || 0;
        r.useObject = function (o) { o.cine3dImage = this.cine3dImage; return servir.call(this, o); };
        r.getOrCreateFreeObject = function () {
          var i, o, u = this._recentlyUsed;
          for (i = 0; i < u.length; i++) { o = this._objects[u[i]]; if (!o.inUse && !(o.cine3dImage >= this.cine3dImage - 1)) return o; }
          if (this._objects.length < this._size) { o = this._createObject(this._objects.length); this._objects.push(o); return o; }
          for (i = u.length - 1; i >= 0; i--) { o = this._objects[u[i]]; if (!o.inUse) return o; }
          return prendre.call(this);
        };
      }
      r.cine3dImage++;
      r._size = Math.min(petit ? 32 : 64, piles * t.length + 2);
    }

    function teinte(cle, css) {   // CSS → linéaire, quand elle change
      if (typeof css !== 'string') css = '#fff';
      if (css === B['s' + cle]) return;
      B['s' + cle] = css;
      var m = css.charAt(0) === '#' ? css.slice(1).replace(/^(.)(.)(.)$/, '$1$1$2$2$3$3').match(/../g).map(function (x) { return parseInt(x, 16); })
        : css.match(/[\d.]+/g), i;
      for (i = 0; i < 3; i++) B[cle][i] = Math.pow((m && +m[i] >= 0 ? +m[i] : 255) / 255, 2.2);
    }

    // Qualité 1 → 0,5 → 0 → densité 1,5 → 1 (paliers 0 à 4), sur le temps GPU (minuteur) ou, sinon, l'intervalle entre images,
    // après 3 s de cinéma. Sans minuteur, une baisse qui n'a rien gagné au bout d'une seconde appelle le palier suivant ; au dernier
    // palier sans gain (navigateur bridé à 30 i/s), tout est défait, et rien ne baisse plus tant que la cadence ne change pas. Remontée d'un palier par 1,2 s de calme, d'un coup au
    // palier d'avant la surcharge si le coût est tombé sous la moitié du seuil bas. Une baisse attend un mouvement franc de caméra
    // (1 s au plus) : elle passe inaperçue ; une remontée se fait tout de suite.
    function densite(n) { return n < 3 ? pr : n === 3 && pr > 1.5 ? 1.5 : 1; }
    function qualite(maintenant, d) {
      var m, haut, bas, z = carte.getZoom(), b = carte.getBearing(), p = carte.getPitch(), s = d / 1000, max = pr > 1.5 ? 4 : pr > 1 ? 3 : 2;
      var franc = saut || Math.abs(z - cam[0]) > 0.3 * s || Math.abs(((b - cam[1]) % 360 + 540) % 360 - 180) > 12 * s || Math.abs(p - cam[2]) > 8 * s;
      cam[0] = z; cam[1] = b; cam[2] = p; saut = false;
      if (minuteur) {
        while (requetes.length && gl.getQueryParameter(requetes[0], gl.QUERY_RESULT_AVAILABLE)) {
          m = requetes.shift(); libres.push(m);
          if (!gl.getParameter(minuteur.GPU_DISJOINT_EXT)) cout += (gl.getQueryParameter(m, gl.QUERY_RESULT) / 1e6 - cout) * 0.1;
        }
        m = cout; haut = 13; bas = 6;
      } else { moy += (d - moy) * 0.1; m = moy; haut = 24; bas = 18; }
      if (maintenant - tDebut < 3000) return;   // chargement des tuiles, compilation : on ne juge pas
      if (voulu !== niveau) {
        if (franc || voulu < niveau || maintenant - tVoulu > 1000) appliquer(maintenant, m);
        return;
      }
      if (tBaisse && maintenant - tBaisse > 1000) {   // la baisse a-t-elle servi ?
        tBaisse = 0;
        // La cadence ne bouge que par marches (synchronisation de l'écran) : un palier sans effet visible a pu alléger le GPU. On
        // essaie le suivant ; on ne conclut à un navigateur bridé qu'au dernier (sinon Safari et Firefox restaient surchargés).
        if (m > 0.95 * avantBaisse) {
          if (niveau < max) { voulu = niveau + 1; enChaine = true; } else { vaine = m; voulu = base; }
          appliquer(maintenant, m); return;
        }
      }
      if (vaine && Math.abs(m - vaine) > Math.max(4, 0.3 * vaine)) vaine = 0;   // la cadence a changé : on peut de nouveau baisser
      // Un palier qui rechute moins de 10 s après sa remontée est trop lourd : on ne le retente qu'après un vrai changement
      // (zoom ±1,5 — l'escale en fait 1,3 —, largeur de la vue) ou 2 min sans surcharge. Sans cela, la qualité battrait sans fin sur un GPU juste.
      if (mini && (Math.abs(z - zMini) > 1.5 || carte.transform.width !== wMini || maintenant - tLent > 120000)) mini = 0;
      if (m > haut) { lent += d; vite = 0; tLent = maintenant; } else if (m < bas) { vite += d; lent = 0; } else lent = vite = 0;
      // la mesure a eu le temps de suivre le palier précédent (0,7 s sous forte surcharge, sinon 1,5 s). Une surcharge de plus du
      // double va droit au palier 3 : la densité est le vrai levier (de la qualité 1 à 0, la scène ne gagne que 0,5 à 1 ms)
      if (lent > 1000 && niveau < max && !vaine && maintenant - tChange > (m > 1.5 * haut ? 700 : 1500)) {
        voulu = m > 2 * haut && niveau < 3 && max >= 3 ? 3 : niveau + 1; tVoulu = maintenant;
        if (maintenant - tMontee < 10000) { mini = voulu; zMini = z; wMini = carte.transform.width; }
      }
      if (vite > 1200 && niveau > mini) { voulu = m < 0.5 * bas ? Math.max(mini, Math.min(base, niveau - 1)) : niveau - 1; tVoulu = maintenant; }
    }
    function appliquer(maintenant, m) {
      var avant = densite(niveau), baisse = voulu > niveau;
      if (baisse && maintenant - tChange > 5000) base = niveau;   // le palier d'avant la surcharge
      niveau = voulu; c.qualite = PALIERS[Math.min(niveau, 2)]; lent = vite = 0; tChange = maintenant;
      tBaisse = baisse && !minuteur ? maintenant : 0;
      if (!enChaine) avantBaisse = m;   // une suite de baisses se juge sur la cadence d'avant la première
      enChaine = false;
      if (!baisse) tMontee = maintenant;
      if (densite(niveau) !== avant) setTimeout(function () { if (vivante) carte.setPixelRatio(densite(niveau)); }, 0);   // hors du dessin
    }

    function preparer(args) {
      var M = args.defaultProjectionData.mainMatrix, i, d, ciel = carte.getSky(), maintenant = performance.now();
      image++;
      rapiecer();
      if (horloge) c.temps = (maintenant - t0) / 1000;
      // mainMatrix (corrigée de l'altitude du centre sur le relief) · T(bateau) · S(mètres), en doubles.
      for (i = 0; i < 4; i++) {
        L[i] = M[i] * k; L[4 + i] = -M[4 + i] * k; L[8 + i] = M[8 + i] * k;
        L[12 + i] = M[i] * ox + M[4 + i] * oy + M[12 + i];
      }
      inverser(L, I);
      for (i = 0; i < 16; i++) { c.mvp[i] = L[i]; c.mvpInverse[i] = I[i]; }
      c.camera[0] = I[8] / I[11]; c.camera[1] = I[9] / I[11]; c.camera[2] = I[10] / I[11];
      // densité réelle (MapLibre la bride au-delà de 4 096 px) ; largeur CSS lue dans MapLibre, sans toucher au DOM
      c.taille[0] = gl.drawingBufferWidth; c.taille[1] = gl.drawingBufferHeight; c.dpr = c.taille[0] / (carte.transform.width || c.taille[0]);
      c.mpp = TOUR * Math.cos(lat * RAD) / (512 * Math.pow(2, carte.getZoom()));
      c.echelle = c.bateau.echelle = px * c.mpp / c.bateau.longueur;
      // Brouillard (RAPPORT.md §3) : b = f/(f−n)·(1 − n/w), brume = (max(b − debut, 0)/(1 − debut))² × opacite. brume[4] = 1 : la
      // passe doit s'y fondre elle-même ; 0 : pas de brouillard, ou la scène le peint par-dessus (à plat : mer et ombres).
      c.brume[0] = c.taille[1] / c.dpr / 2 / Math.tan(args.fov / 2); c.brume[1] = args.farZ;
      c.brume[2] = nombre(ciel && ciel['fog-ground-blend'], 0.5);
      d = carte.getPitch(); c.brume[3] = d < 60 ? 0 : d < 70 ? (d - 60) / 10 : 1; brumee = !!ciel;
      B.actif = !!ciel && !carte.getTerrain() && c.brume[3] > 0;
      if (ciel) teinte('f', ciel['fog-color']);   // c.brouillard : la mer ôte ce brouillard de la carte qu'elle lit
      if (B.actif) { teinte('h', ciel['horizon-color']); B.melange = nombre(ciel['horizon-fog-blend'], 0.8); }
      d = maintenant - tImage; tImage = maintenant;
      if (d > 0 && d < 250) pasM += (d / 1000 - pasM) * 0.1;
      c.pas = etat && etat.pas || pasM;
      if (qualiteFixe == null && d > 0 && d < 250) qualite(maintenant, d);
    }

    function finir() { if (enVol) { gl.endQuery(minuteur.TIME_ELAPSED_EXT); requetes.push(enVol); enVol = null; } }
    function couche(nom, passe) {
      var l = { id: 'cine3d-' + passe, type: 'custom', renderingMode: '3d', render: function (g, args) {
        var m = instances[nom], rtt;
        if (gl.isContextLost()) return;
        if (passe === 'ciel') preparer(args);
        if (m && etat) {
          c.passe = passe; c.brume[4] = brumee && !(B.actif && (passe === 'mer' || passe === 'ombres')) ? 1 : 0;
          gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, c.taille[0], c.taille[1]);
          try { m.dessiner(c); } catch (e) {   // module en panne : retiré ; le bateau en panne, la scène rend la main
            console.error('cine3d ' + nom + ' : ' + e.message); delete instances[nom]; try { m.liberer(); } catch (e2) { /* rien */ }
            if (nom === 'bateau') enPanne();
          }
        }
        if (passe === 'bateau') {
          finir();
          rtt = carte.painter && carte.painter.renderToTexture;
          piles = rtt && rtt._stacks ? Math.max(1, rtt._stacks.length) : 1;
          carte.triggerRepaint();
        }
      } };
      // Le minuteur part dès la passe hors écran (ombrage, passe opaque comprise) et s'arrête après le bateau.
      if (passe === 'ciel') l.prerender = function () {
        finir();
        if (minuteur && requetes.length < 4) { enVol = libres.pop() || gl.createQuery(); gl.beginQuery(minuteur.TIME_ELAPSED_EXT, enVol); }
      };
      return l;
    }
    // Hors des bornes du relief marin : le bleu du large, fondu sur 0,12° en bordure, plutôt que le fond pâle.
    function ajouterCouches() {
      var st = carte.getStyle(), relief = st.layers.filter(function (l) { return l.type === 'color-relief'; })[0], i, f;
      var b = relief && st.sources[relief.source] && st.sources[relief.source].bounds;
      var noms = carte.getLayersOrder().filter(function (id) { return carte.getLayer(id).type === 'symbol'; })[0];
      if (b && carte.getLayer(sous) && !carte.getSource('cine3d-large')) {
        f = [{ type: 'Feature', properties: { o: 1 }, geometry: { type: 'Polygon', coordinates: [cadre([-180, -85, 180, 85], 0), cadre(b, 0, true)] } }];
        for (i = 0; i < 8; i++) f.push({ type: 'Feature', properties: { o: 1 - (i + 0.5) / 8 }, geometry: { type: 'Polygon', coordinates: [cadre(b, i * 0.015), cadre(b, i * 0.015 + 0.015, true)] } });
        carte.addSource('cine3d-large', { type: 'geojson', data: { type: 'FeatureCollection', features: f } });
        carte.addLayer({ id: 'cine3d-large', type: 'fill', source: 'cine3d-large', paint: { 'fill-color': LARGE, 'fill-opacity': ['get', 'o'], 'fill-antialias': false } }, eaux.length ? eaux[0][0] : sous);   // sous la terre
      }
      PASSES.forEach(function (p) {
        var avant = p[1] === 'ciel' ? carte.getLayersOrder()[0] : p[1] === 'mer' && dessous ? sous : /mer|ombres|brume|voile/.test(p[1]) ? noms : undefined;
        if (p[1] === 'mer' && dessous && !carte.getLayer(sous)) return console.warn('cine3d : pas de couche ' + sous + ', la mer est omise');
        carte.addLayer(couche(p[0], p[1]), avant);
      });
    }
    // Retouche du style (v absent : rétablir), la valeur d'origine gardée pour retirer.
    function retoucher(id, prop, v) {
      var cle = id + '|' + prop, vis = prop === 'visibility';
      if (!carte.getLayer(id) || (v === undefined && !(cle in retouches))) return;
      if (!(cle in retouches)) retouches[cle] = vis ? carte.getLayoutProperty(id, prop) : carte.getPaintProperty(id, prop);
      if (v === undefined) { v = retouches[cle]; delete retouches[cle]; }
      if (vis) carte.setLayoutProperty(id, prop, v); else carte.setPaintProperty(id, prop, v);
    }
    function purger() {
      var cache = carte.painter && carte.painter.cache, cle;
      for (cle in cache) if (/^terrain\//.test(cle)) { if (cache[cle].program) gl.deleteProgram(cache[cle].program); delete cache[cle]; }
    }
    // Contexte perdu : nos couches partent avant que MapLibre ne range le style (sinon un avertissement par couche), et reviennent
    // avec les modules au rechargement du style ; à la deuxième perte, on rend la main (options.abandon).
    function avantPerte() { PASSES.forEach(function (p) { if (carte.getLayer('cine3d-' + p[1])) carte.removeLayer('cine3d-' + p[1]); }); }
    function perdu() { instances = {}; requetes = []; libres = []; enVol = null; pertes++; }
    function retrouve() {
      carte.once('style.load', function () {
        if (!vivante) return;
        if (pertes > 1 || !creerModules()) { scene.retirer(); if (options.abandon) options.abandon(); return; }
        minuteur = gl.getExtension(T); ajouterCouches();
      });
    }
    // Tout ce qui suit retouche la carte : une exception en chemin (bateau refusé, couche refusée…) défait tout, la 2D reste.
    try {
      carte.getLayersOrder().forEach(function (id, i, o) {
        var t = carte.getLayer(id).type;
        if (TRAITS.test(id) && t === 'line') { retoucher(id, 'line-opacity-transition', SEC); retoucher(id, 'line-opacity', 0); }
        // les noms de pays, en grandes capitales au premier plan, se posaient sur le bandeau (la page les montre en tampons)
        if (id === 'places_country') retoucher(id, 'visibility', 'none');
        if (t === 'symbol') symboles.push(id);
        if (t === 'fill' && /^water/.test(id) && dessous && carte.getLayer(sous)) { eaux.push([id, o[i + 1]]); retoucher(id, 'fill-opacity-transition', SEC); }
        if (t === 'fill' && /^water/.test(id) && !dessous) retoucher(id, 'fill-opacity-transition', SEC);
      });
      if (dessous) {
        // Le voile d'eau du site passe sous la mer : il rejoint la 1re pile drapée, que le brouillard du relief prend d'un bloc.
        eaux.forEach(function (e) { carte.moveLayer(e[0], sous); });
        // Le brouillard du relief ne touche plus l'alpha : la 2e pile drapée, transparente ou presque sur l'eau, n'y ajoute plus de
        // voile. Les programmes du relief sont recompilés au dessin suivant ; retirer défait tout.
        gl.shaderSource = function (s, src) { return source.call(gl, s, typeof src === 'string' ? src.replace(FOG, FOG2) : src); };
        purger();
      }
      // Transition du style à zéro pendant le cinéma : setSky et les peintures changées (ciel, parade de la mer) s'appliquent tout
      // de suite, sans figer une image intermédiaire dans les textures drapées. Clé valide du style : elle survit à une perte du
      // contexte (une clé « -transition » dans setSky, elle, empêche le style de se recharger).
      if (st0) st0.transition = SEC;
      if (pr !== prAvant) carte.setPixelRatio(pr);
      if (!creerModules()) throw new Error('pas de bateau');   // shader refusé…
      ajouterCouches();
      carte.getContainer().addEventListener('webglcontextlost', avantPerte, true);
      carte.on('webglcontextlost', perdu);
      carte.on('webglcontextrestored', retrouve);
    } catch (x) {
      console.error('cine3d : la scène renonce (' + x.message + ')');
      vivante = false; defaire();
      return null;
    }
    carte.triggerRepaint();

    // Le sillage sur quatre longueurs à l'écran au plus (le module le fond sur deux) : au-delà, il se lirait comme une route ;
    // mais 1,25 s au moins, dont le bateau tire son empannage.
    function finSillage(e, ox, oy, k, lv) {
      var n = e.sillage ? Math.min(typeof e.sillageN === 'number' ? e.sillageN : e.sillage.length, NS) : 0, s = c.sillage, i, p, x, y;   // sillageN : triplets réutilisés
      for (i = 0; i < n; i++) {
        p = e.sillage[i];
        x = s[i * 3] = ((p[0] + 180) / 360 - ox) / k; y = s[i * 3 + 1] = (oy - mercY(p[1])) / k; s[i * 3 + 2] = p[2];
        if (i > 1 && x * x + y * y > 16 * lv * lv && p[2] > 1.25) break;
      }
      c.sillageN = i;
    }
    var scene = {
      regler: function (e) {
        var b = e.bateau, t, i, n, p, s = c.sillage, X, Y, dt, a, lv, x, h, doux = e.lisser !== false;
        if (!vivante) return px;
        etat = e; horloge = e.temps == null; t = horloge ? (performance.now() - t0) / 1000 : e.temps;
        lat = b.lat; ox = (b.lng + 180) / 360; oy = mercY(b.lat); k = 1 / (TOUR * Math.cos(b.lat * RAD));
        c.merc[0] = ox; c.merc[1] = oy; c.merc[2] = k; c.lumieres = e.lumieres || null;
        // le pion : taillePx (de l'état, sinon de creer), mais 22 % du petit côté de la vue au plus, sans descendre sous 80 px
        px = Math.min(e.taillePx || taillePx * (0.73 + 0.27 * Math.min(1, Math.max(0, (carte.getZoom() - 9) / 1.2))), Math.max(80, 0.22 * Math.min(carte.transform.width, carte.transform.height)));
        lv = px * TOUR * Math.cos(b.lat * RAD) / (512 * Math.pow(2, carte.getZoom()));   // bateau à l'écran (m)
        // Monde : y = R × latitude, x en mètres à la latitude du bateau.
        if (lng0 === null) lng0 = b.lng;
        X = R * Math.cos(b.lat * RAD) * (b.lng - lng0) * RAD; Y = R * b.lat * RAD; dt = t - (tPrec === null ? t : tPrec);
        // Saut (temps, ou plus de 20 longueurs à l'écran par seconde) : la vitesse se réapprend.
        x = X - c.origine[0]; a = Y - c.origine[1];
        if (dt > 0 && dt < 0.5 && Math.sqrt(x * x + a * a) < 20 * lv * dt) {
          a = vitesseSure ? 1 - Math.exp(-dt / 0.25) : 1;
          c.vitesseMonde[0] += ((X - c.origine[0]) / dt - c.vitesseMonde[0]) * a;
          c.vitesseMonde[1] += ((Y - c.origine[1]) / dt - c.vitesseMonde[1]) * a;
          vitesseSure = true;
        } else if (dt !== 0) { vitesseSure = false; saut = true; }
        c.origine[0] = X; c.origine[1] = Y; tPrec = t;
        // L'heure : un saut (escale suivante, autre jour) se fond en 2,5 s par le plus court chemin ; l'avance continue passe telle quelle.
        h = e.heure;
        if (doux && !e.heureSuivie && hCible === hCible && dt > 0 && dt < 0.5 && Math.abs(((h - hCible) % 24 + 36) % 24 - 12) > 0.25) {
          hDecal = ((c.heure - h) % 24 + 36) % 24 - 12; tDecal = t;
        }
        hCible = h;
        if (!doux) tDecal = -1e9;
        x = t - tDecal; h += x < 2.5 ? hDecal * (1 - x * x / 6.25 * (3 - 2 * x / 2.5)) : 0;
        c.temps = t; c.heure = h = (h % 24 + 24) % 24;
        c.bateau.cap = b.cap; c.bateau.type = b.type || 'cata'; c.bateau.longueur = b.longueur || 12.8; c.bateau.vitesse = b.vitesse || 0;
        c.bateau.moteur = !!b.moteur; c.bateau.auPort = !!b.auPort;
        if (e.vent && (!venu || !doux || !(dt > 0 && dt < 0.5))) { c.vent.dir = e.vent.dir; c.vent.force = e.vent.force; venu = true; }
        else if (e.vent) {   // vent lissé (8 s) : à un changement d'étape, motifs du vent et de la mer tournent sans sauter
          a = 1 - Math.exp(-dt / 8);
          c.vent.dir = (c.vent.dir + ((e.vent.dir - c.vent.dir) % 360 + 540) % 360 * a - 180 * a + 360) % 360; c.vent.force += (e.vent.force - c.vent.force) * a;
        }
        // dérive : la route du bateau portée sous le vent (filets et nuages avancent avec le décor, vent.js)
        if (dt > 0 && dt < 0.5) { x = c.vitesseMonde[0]; a = c.vitesseMonde[1]; a = Math.sqrt(x * x + a * a) * dt; c.derive[0] -= Math.sin(c.vent.dir * RAD) * a; c.derive[1] -= Math.cos(c.vent.dir * RAD) * a; }
        // voiles ferlées en 3 s au moteur ou au port, sauf si l'appelant donne etat.bateau.ferlage
        x = b.moteur || b.auPort ? 1 : 0;
        ferl = typeof b.ferlage === 'number' ? b.ferlage : ferl === null || !doux || !(dt > 0 && dt < 0.5) ? x : ferl + Math.max(-dt / 3, Math.min(dt / 3, x - ferl));
        c.bateau.ferlage = ferl;
        // la lumière, à la minute près
        if (cine.lumiere && !(Math.abs(h - sol[0]) < 1 / 60 && e.jour === sol[1] && Math.abs(b.lat - sol[2]) < 0.1)) {
          sol[0] = h; sol[1] = e.jour; sol[2] = b.lat; c.soleil = cine.lumiere(h, b.lat, e.jour);
        }
        if (!carte.style || !carte.style._loaded) { finSillage(e, ox, oy, k, lv); return px; }   // style en rechargement (perte du contexte)
        // noms clairs la nuit, noms d'îles effacés en forte inclinaison (avec hystérésis : pas de va-et-vient)
        x = !!c.soleil && c.soleil.nuit > (nocturne ? 0.1 : 0.2);   // dès le coucher : au crépuscule, les noms sombres viraient au rose
        if (x !== nocturne) { nocturne = x; symboles.forEach(function (id) { var q; for (q in NUIT) retoucher(id, q, x ? NUIT[q] : undefined); }); }
        x = carte.getPitch() > (incline ? 74 : 76);
        if (x !== incline) { incline = x; HAUTS.forEach(function (id) { retoucher(id, 'text-opacity', x ? 0 : undefined); }); }
        finSillage(e, ox, oy, k, lv);
        return px;   // la longueur du pion à cette image (px CSS) : la page y règle l'étiquette d'arrivée et les repères
      },
      soleil: function () { return c.soleil; },
      // Vrai quand le style est en place (faux pendant son rechargement après une perte du contexte) : setSky n'est permis qu'alors.
      // isStyleLoaded() ne convient pas : il reste faux tant que des tuiles chargent.
      pret: function () { return vivante && !!carte.style && !!carte.style._loaded; },
      // Pendant une perte du contexte, la carte n'a plus de style : on défait au retour du sien (il garde nos retouches).
      retirer: function () { if (vivante) { vivante = false; if (carte.style) defaire(); else carte.once('style.load', defaire); } }
    };
    // Rend la carte telle qu'avant creer (aussi après un échec à mi-chemin de creer).
    function defaire() {
      var r = pool(), sec = [], j, o;
      PASSES.concat([[0, 'large']]).forEach(function (p) { if (carte.getLayer('cine3d-' + p[1])) carte.removeLayer('cine3d-' + p[1]); });
      if (carte.getSource('cine3d-large')) carte.removeSource('cine3d-large');
      Object.keys(retouches).forEach(function (cle) { cle = cle.split('|'); if (/-transition$/.test(cle[1])) sec.push(cle); else retoucher(cle[0], cle[1]); });
      Object.keys(instances).forEach(function (nom) { try { instances[nom].liberer(); } catch (e) { /* contexte perdu */ } });
      instances = {};
      finir();
      requetes.concat(libres).forEach(function (q) { gl.deleteQuery(q); });
      requetes = []; libres = [];
      if (gl.shaderSource !== source) { if (sienne) gl.shaderSource = source; else delete gl.shaderSource; purger(); }
      carte.getContainer().removeEventListener('webglcontextlost', avantPerte, true);
      carte.off('webglcontextlost', perdu); carte.off('webglcontextrestored', retrouve);
      eaux.reverse().forEach(function (e) { if (carte.getLayer(e[0])) carte.moveLayer(e[0], e[1]); });
      // La réserve rendue : les textures créées pour la scène (8 Mio chacune) sont détruites, les tuiles du relief oublient les leurs.
      if (r && r.cine3d) {
        j = Math.min(r.cine3d, r.cine3dN);
        if (r._objects.length > j) {
          for (o = r._objects.length - 1; o >= j; o--) { r._objects[o].texture.destroy(); r._objects[o].fbo.destroy(); }
          r._objects.length = j; r._recentlyUsed = r._recentlyUsed.filter(function (id) { return id < j; });
          if (carte.terrain && carte.terrain.tileManager && carte.terrain.tileManager.freeRtt) carte.terrain.tileManager.freeRtt();
        }
        r._objects.forEach(function (x) { delete x.cine3dImage; });
        r._size = r.cine3d; delete r.useObject; delete r.getOrCreateFreeObject; delete r.cine3d; delete r.cine3dN;
      }
      o = carte.style && carte.style.stylesheet;
      if (o) { if (tr0 === undefined) delete o.transition; else o.transition = tr0; }
      if (carte.getPixelRatio() !== prAvant) carte.setPixelRatio(prAvant === window.devicePixelRatio ? null : prAvant);
      // les routes reviennent sans transition, dans une image dessinée tout de suite ; puis leurs transitions d'origine
      if (sec.length) carte.redraw();
      sec.forEach(function (cle) { retoucher(cle[0], cle[1]); });
      carte.triggerRepaint();
    }
    return scene;
  }

  window.portolea = window.portolea || {};
  window.portolea.cine3d = window.portolea.cine3d || {};
  window.portolea.cine3d.scene = { creer: creer };
})();
