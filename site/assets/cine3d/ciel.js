/* Cinéma 3D, le ciel : lumiere(), passes 'ciel' et 'voile' (CONTRAT.md, RAPPORT.md). */
(function () {
  'use strict';
  var RAD = Math.PI / 180;
  function lisse(a, b, x) { var t = (x - a) / (b - a); t = t < 0 ? 0 : t > 1 ? 1 : t; return t * t * (3 - 2 * t); }

  // Ambiances selon la hauteur du soleil (degrés).
  var CLES = [-15, -6.5, -0.5, 6, 16, 30];
  var AMBIANTE = [0.21, 0.245, 0.32, 0.35, 0.38, 0.47, 0.6, 0.5, 0.52, 0.6, 0.57, 0.56, 0.58, 0.6, 0.65, 0.56, 0.63, 0.72];
  var ZENITH = [0.02, 0.045, 0.13, 0.07, 0.12, 0.32, 0.2, 0.32, 0.6, 0.22, 0.42, 0.74, 0.2, 0.47, 0.84, 0.19, 0.5, 0.87];
  var HORIZON = [0.08, 0.13, 0.23, 0.56, 0.3, 0.31, 0.98, 0.58, 0.3, 0.98, 0.78, 0.48, 0.93, 0.9, 0.8, 0.84, 0.93, 0.98];
  var LUEUR = [0, 0, 0, 0.74, 0.22, 0.05, 1, 0.32, 0.04, 0.62, 0.28, 0.08, 0.3, 0.24, 0.14, 0.1, 0.1, 0.09];
  // Voile : carte × gain + leve ; soleil levé, vert ≥ bleu (sinon les blancs virent au magenta).
  var GAIN = [0.29, 0.33, 0.44, 0.565, 0.515, 0.565, 0.97, 0.89, 0.84, 1, 0.95, 0.9, 1, 0.98, 0.96, 1, 1, 1];
  var LEVE = [0.022, 0.03, 0.045, 0.042, 0.026, 0.034, 0.05, 0.012, 0.003, 0.04, 0.028, 0, 0.006, 0.003, 0, 0, 0, 0];
  function aube(t, v) { t = t.slice(); for (var i = 0; i < 12; i++) t[3 + i] = v[i]; return t; }
  var HORIZON_AUBE = aube(HORIZON, [0.36, 0.4, 0.64, 0.84, 0.7, 0.78, 0.88, 0.84, 0.86, 0.86, 0.92, 0.95]);
  var LUEUR_AUBE = aube(LUEUR, [0.55, 0.22, 0.2, 0.95, 0.4, 0.24, 0.6, 0.5, 0.36, 0.28, 0.26, 0.2]);
  var GAIN_AUBE = aube(GAIN, [0.5, 0.53, 0.66, 0.92, 0.88, 0.9, 0.97, 0.95, 0.97, 1, 0.99, 0.99]);
  var LEVE_AUBE = aube(LEVE, [0.03, 0.04, 0.055, 0.04, 0.022, 0.012, 0.012, 0.008, 0.008, 0.004, 0.003, 0.003]);
  var EXTINCTION = [0.014, 0.045, 0.105], LUNE = [0.28, 0.36, 0.56], ENTRE_DEUX = [0.32, 0.34, 0.45], HAUTE = [0, 0, 1], LOIN = [0, 0, 0];

  var S = { dir: [0, 0, 1], couleur: [1, 1, 1], ambiante: [0, 0, 0], nuit: 0, elevation: 0, azimut: 0,
    ciel: { zenith: [0, 0, 0], horizon: [0, 0, 0] }, brume: [0, 0, 0], carte: {}, carteCle: 0, vrai: [0, 0, 1], lune: [0, 0, 1],
    lueur: [0, 0, 0], disque: [1, 1, 1], nuage: [1, 1, 1], gain: [1, 1, 1], leve: [0, 0, 0], loin: [0, 0, 0],
    vigne: 0, etoiles: 0, contre: 0, halo: 1, crep: 0 };
  var cle = 0, frac = 0, matin = 0, vus = [-1, -1], CSS = ['', ''];

  function ton(soir, aube, sortie) {
    var a = cle * 3, j, u, v;
    for (j = 0; j < 3; j++) {
      u = soir[a + j] + (soir[a + 3 + j] - soir[a + j]) * frac;
      if (aube) { v = aube[a + j] + (aube[a + 3 + j] - aube[a + j]) * frac; u += (v - u) * matin; }
      sortie[j] = u;
    }
  }
  function vers(o, az, el) { az *= RAD; el *= RAD; o[0] = Math.sin(az) * Math.cos(el); o[1] = Math.cos(az) * Math.cos(el); o[2] = Math.sin(el); }
  function cran(x) { return x < 0 ? 0 : x > 1 ? 255 : Math.round(x * 85) * 3; }
  function css(k, c) {
    var n = cran(c[0]) << 16 | cran(c[1]) << 8 | cran(c[2]);
    if (n === vus[k]) return 0;
    vus[k] = n; CSS[k] = 'rgb(' + (n >> 16) + ',' + (n >> 8 & 255) + ',' + (n & 255) + ')';
    return 1;
  }

  function lumiere(heure, latitude, jour) {
    var h = ((heure % 24) + 24) % 24, phi = (latitude == null ? 14 : latitude) * RAD;
    var dec = -23.44 * RAD * Math.cos(2 * Math.PI * ((jour == null ? 40 : jour) + 10) / 365), H = (h - 12) * 15 * RAD;
    var x = -Math.cos(dec) * Math.sin(H), y = Math.cos(phi) * Math.sin(dec) - Math.sin(phi) * Math.cos(dec) * Math.cos(H);
    var z = Math.sin(phi) * Math.sin(dec) + Math.cos(phi) * Math.cos(dec) * Math.cos(H), e = Math.asin(z) / RAD, r = Math.sqrt(x * x + y * y) || 1e-9;
    var i, k, m, o, w, t, u;
    S.vrai[0] = x; S.vrai[1] = y; S.vrai[2] = z;
    S.elevation = e; S.azimut = (Math.atan2(x, y) / RAD + 360) % 360;
    S.nuit = lisse(1, -12, e); S.etoiles = lisse(-4, -15, e); S.halo = lisse(-8, 3, e); S.crep = lisse(0, -10, e) * (1 - lisse(-10, -20, e));
    S.contre = lisse(-12, -2, e) * (1 - lisse(-2, 9, e)); S.vigne = 0.07 + 0.15 * S.nuit;
    matin = 0.5 - 0.5 * Math.sin(H);

    for (cle = 0; cle < CLES.length - 2 && e > CLES[cle + 1]; cle++) { /* la clé sous le soleil */ }
    frac = lisse(CLES[cle], CLES[cle + 1], e);
    ton(AMBIANTE, null, S.ambiante); ton(ZENITH, null, S.ciel.zenith); ton(HORIZON, HORIZON_AUBE, S.ciel.horizon);
    ton(LUEUR, LUEUR_AUBE, S.lueur); ton(GAIN, GAIN_AUBE, S.gain); ton(LEVE, LEVE_AUBE, S.leve);

    // Teinte par la masse d'air ; l'entre-deux puis la lune relaient le soleil sans creux.
    t = 0.5 * (e + Math.sqrt(e * e + 4));
    m = 1 / (Math.sin(t * RAD) + 0.15 * Math.pow(t + 3.885, -1.253));
    w = lisse(-5, 4, e) / Math.pow(Math.exp(-EXTINCTION[0] * m), 0.55);
    k = lisse(-7, -16, e); u = lisse(1, -4, e) * (1 - lisse(-8, -15, e));
    for (i = 0; i < 3; i++) {
      t = Math.exp(-EXTINCTION[i] * m);
      S.disque[i] = t / Math.exp(-EXTINCTION[0] * m);
      S.couleur[i] = t * w + ENTRE_DEUX[i] * u + LUNE[i] * k;
      S.brume[i] = S.ciel.horizon[i] * 0.94 + S.ciel.zenith[i] * 0.06;
      S.nuage[i] = S.ambiante[i] * 0.85 + S.couleur[i] * 0.7 + S.lueur[i] * 0.4;
    }
    // Nuages : vers le blanc sans changer de teinte (écrêter par canal tournait au jaune citron).
    t = Math.max(S.nuage[0], S.nuage[1], S.nuage[2], 1);
    for (i = 0; i < 3; i++) S.nuage[i] = (1 - (1 - S.nuage[i] / t) / t) * (1 - 0.6 * S.nuit);

    // Lumière : le soleil, jamais sous 4°, puis la lune « haute » ; la lune vue reste basse.
    t = (4 + 0.5 * (e - 4 + Math.sqrt((e - 4) * (e - 4) + 36))) * RAD;
    o = S.dir; o[0] = x / r * Math.cos(t); o[1] = y / r * Math.cos(t); o[2] = Math.sin(t);
    vers(S.lune, 180 - 70 * Math.sin(H), 4.5 + Math.cos(h * 15 * RAD));
    vers(m = HAUTE, 180 - 40 * Math.sin(H), 48 + 16 * Math.cos(h * 15 * RAD));
    k = lisse(-1.5, -17.5, e);
    if (k > 0) {
      w = Math.acos(Math.max(-1, Math.min(1, o[0] * m[0] + o[1] * m[1] + o[2] * m[2])));
      t = w > 1e-4 ? Math.sin((1 - k) * w) / Math.sin(w) : 1 - k; u = w > 1e-4 ? Math.sin(k * w) / Math.sin(w) : k;
      for (i = 0; i < 3; i++) o[i] = o[i] * t + m[i] * u;
    }

    // Brouillard de MapLibre : voilé, il rend la brume (l'horizon), jamais plus sombre que le ciel ; plus de zénith à l'heure
    // dorée (il faisait une bande gris-brun entre la mer et le ciel).
    k = 0;
    for (i = 0; i < 3; i++) { S.loin[i] = (S.brume[i] + (S.ciel.zenith[i] - S.brume[i]) * k - S.leve[i]) / S.gain[i]; LOIN[i] = (S.ciel.horizon[i] + S.ciel.zenith[i]) / 2; }
    // Objet neuf à chaque changement : MapLibre garde celui qu'il reçoit.
    // au soir et au matin, le brouillard commence plus loin : il ne voile plus la mer d'un beige
    k = Math.round((0.4 + 0.25 * lisse(22, 5, e) * (1 - S.nuit)) * 20) / 20;
    if (css(1, S.loin) + css(0, LOIN) || k !== S.carte['fog-ground-blend']) { S.carteCle++; S.carte = { 'sky-color': CSS[0], 'horizon-color': CSS[1], 'fog-color': CSS[1], 'fog-ground-blend': k }; }
    return S;
  }

  var VS = `#version 300 es
uniform mat4 uInv;uniform vec2 uY;out vec4 vA,vB;out vec2 vE;
void main(){
vE=vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.;vE.y=mix(uY.x,uY.y,vE.y*.5+.5);
vA=uInv*vec4(vE,-1.,1.);vB=uInv*vec4(vE,1.,1.);
gl_Position=vec4(vE,1.,1.);
}`;
  var FS = `#version 300 es
precision highp float;
in vec4 vA,vB;in vec2 vE;out vec4 o;
uniform int uPasse;uniform float uQ,uTemps,uDpr,uVigne,nuit,etoiles,contre,halo,crep;
uniform vec2 uAz,uDerive;uniform vec3 vrai,lune,zenith,horizon,brume,lueur,disque,nuage,gain;
uniform mat3 uRep;uniform sampler2D uBruit;
vec3 ecran(vec3 a,vec3 b){return a+b*(1.-a);}
vec3 eclat(vec3 d){
float r=length(d-vrai),l=length(d-lune);
return halo*(disque*disque*(.16*exp(-r*30.)+.1*exp(-r*7.))+(disque+1.)*.12*exp(-max(r-.016,0.)*70.))+vec3(.5,.62,.9)*nuit*(.28*exp(-l*30.)+.09*exp(-l*6.));
}
vec3 bas(float s4,vec3 d){return ecran(brume,lueur*s4)+eclat(d);}
void main(){
vec3 dw=normalize(vB.xyz*vA.w-vA.xyz*vB.w)*sign(vA.w*vB.w),d=uRep*dw;
float h=d.z,vg=1.-uVigne*smoothstep(.3,1.9,dot(vE,vE));
float grain=(fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))-.5)/255.;
if(uPasse==1){
if(h>=0.)discard;
o=vec4(gain*vg+grain,1.);
return;
}
float s=.5+.5*dot(d.xy/max(length(d.xy),1e-5),uAz),s4=s*s;s4*=s4;
if(uPasse==2){
float b=min(1.,exp(h*30./(1.+.8*s4*lueur.r)));
if(h>2.*fwidth(h)||b<.004)discard;
o=vec4((bas(s4,d)+grain)*vg*b,b);
return;
}
vec3 ds=d-vrai;
float r=length(ds),rs=length(vec3(ds.xy,ds.z*(1.35-.35*smoothstep(0.,.035,vrai.z))));
float w=fwidth(rs),pix=length(fwidth(dw))*78.*min(uDpr,2.);
if(h<0.)discard;
float e=exp(-h*30.);
vec3 c=mix(mix(zenith,horizon,exp(-h*5.)),brume,e);
c=ecran(c,lueur*s4*exp(-h*mix(6.,22.,nuit)));
c=ecran(c,vec3(.78,.46,.56)*contre*(1.-s)*(1.-s)*h*16.*exp(1.-h*16.));

// Cirrus : un masque lent les coupe et les fait onduler.
vec2 q=dw.xy/(dw.z+.1)*vec2(.016,.08)+uDerive;
float g=texture(uBruit,q*vec2(2.,.5)+.61).r;
q.y+=(g-.5)*.12;
float n=texture(uBruit,q).r*.6+.2;
if(uQ>=.5)n+=texture(uBruit,q*vec2(3.,4.)+.37).r*.4-.2;
float nu=smoothstep(.47,.73,n)*smoothstep(.38,.6,g)*smoothstep(0.,.07,h+(n-.5)*.06)*.9;

if(etoiles>.01&&uQ>0.){
vec3 p=dw*130.,f=fract(p)-.5,k=fract(floor(p)*vec3(.1031,.1030,.0973));
k+=dot(k,k.yxz+33.33);k=fract((k.xxy+k.yxx)*k.zyx);
float et=smoothstep(pix*1.7,pix*.3,length(f-(k-.5)*.4))*step(.55,k.z)*(.15+1.4*k.y*k.y*k.y*k.y);
et*=.82+.18*sin(uTemps*floor(70.+160.*k.z)*.01+k.x*40.);
c+=mix(vec3(.75,.85,1.),vec3(1.,.92,.8),k.x)*et*etoiles*smoothstep(0.,.12,h)*(1.-nu);
}

c=mix(c+eclat(d),bas(s4,d),e*e);
// Nuages éclairés devant le soleil ; au crépuscule, du ton du ciel.
vec3 cn=mix(nuage*(1.-.18*smoothstep(.6,.95,n)),c*(.9+.16*s)+vec3(.78,.46,.56)*s4*.12,crep);
c=mix(c,ecran(cn,disque*halo*(.35*exp(-r*5.)+.45*exp(-r*16.))),nu);
// Soleil : cœur blanc, bord teinté, aplati au ras de l'eau, plus clair que son ciel.
vec3 sol=mix(mix(vec3(1.,.97,.9),disque,.55-.55*smoothstep(0.,.05,vrai.z)),disque,rs*rs*1760.);
sol=max(sol,min(c*1.08+.1*disque,1.));
c=mix(c,sol,(1.-smoothstep(.016-w,.016+w,rs))*smoothstep(0.,.009,h)*(1.-.35*nu));
r=length(d-lune);
vec3 lu=vec3(.95,.96,.93),t=normalize(vec3(-lune.y,lune.x,0.));
if(uQ>0.)lu*=.8+.2*texture(uBruit,vec2(dot(d-lune,t),dot(d-lune,cross(lune,t)))*6.+.5).r;
c=mix(c,lu,(1.-smoothstep(.018-w,.018+w,r))*nuit*smoothstep(0.,.009,h)*(1.-.5*nu));
o=vec4((c+grain)*vg,1.);
}`;
  var V3 = ['vrai', 'lune', 'brume', 'lueur', 'disque', 'nuage', 'gain'], V1 = ['nuit', 'etoiles', 'contre', 'halo', 'crep'];

  // Lumières à terre la nuit (lot 3) : un point lumineux par port ou village d'escale (la page les donne en Mercator), plus le
  // reflet du feu de mouillage sous le bateau. Additif, après le voile, sous le bateau ; testé contre la profondeur du relief.
  var VL = `#version 300 es
in vec4 aL; // mode 0 : x, y Mercator, poids, graine ; mode 1 : x, y en clip, taille px, alpha
uniform mat4 uMvp;uniform vec3 uMerc;uniform vec2 uViseur;uniform float uTemps,uMode,uNuit,uDpr;
out float vI;out vec3 vTon;
void main(){
if(uMode>.5){
gl_Position=vec4(aL.xy,0.,1.);gl_PointSize=aL.z;
vI=aL.w*uNuit*(.55+.45*sin(uTemps*5.3+float(gl_VertexID)*1.7));vTon=vec3(1.,.93,.78);
return;
}
vec3 w=vec3((aL.x-uMerc.x)/uMerc.z,(uMerc.y-aL.y)/uMerc.z,40.);
vec4 p=uMvp*vec4(w,1.),q=uMvp*vec4(w.x,w.y,w.z+60.,1.);
gl_Position=p;
if(p.w<=0.){gl_PointSize=0.;vI=0.;vTon=vec3(0.);return;}
vec2 e=(q.xy/q.w-p.xy/p.w)*uViseur*.5;
gl_PointSize=clamp(length(e)*(1.2+2.6*aL.z),2.4*uDpr,40.*uDpr);
vI=aL.z*uNuit*(.82+.22*sin(uTemps*(1.5+3.*fract(aL.w*.61))+aL.w*37.));
vTon=mix(vec3(1.,.74,.4),vec3(1.,.94,.78),fract(aL.w*7.3));
}`;
  var FL = `#version 300 es
precision mediump float;
in float vI;in vec3 vTon;out vec4 o;
void main(){
vec2 q=gl_PointCoord*2.-1.;float r2=dot(q,q);
if(r2>1.||vI<=0.)discard;
float a=1.7*exp(-r2*6.5)+.3*exp(-r2*2.);
o=vec4(vTon*a*vI,0.);
}`;

  function creer(gl) {
    function nuanceur(type, source) {
      var s = gl.createShader(type);
      gl.shaderSource(s, source); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error('ciel : ' + gl.getShaderInfoLog(s));
      gl.attachShader(prog, s); gl.deleteShader(s);
    }
    var prog = gl.createProgram(), vao = gl.createVertexArray(), bruit = gl.createTexture(), u = {}, K = [0, 0, 0];
    var F = [0, 0, -1], D = [0, 0, 0], N = [0, 0, 1], REP = new Float32Array(9), i, k;
    nuanceur(gl.VERTEX_SHADER, VS); nuanceur(gl.FRAGMENT_SHADER, FS); gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) console.error('ciel : ' + gl.getProgramInfoLog(prog));
    for (i = gl.getProgramParameter(prog, gl.ACTIVE_UNIFORMS); i--;) { k = gl.getActiveUniform(prog, i).name; u[k] = gl.getUniformLocation(prog, k); }
    // Programme des lumières : points additifs, tampon des villes (rechargé quand la page en donne un autre) + reflet du feu.
    var progL = gl.createProgram(), vaoL = gl.createVertexArray(), tamponL = gl.createBuffer(), uL = {}, sourceL = null, nL = 0;
    var feu = new Float32Array(14 * 4), tamponFeu = gl.createBuffer(), vaoFeu = gl.createVertexArray();
    (function () {
      var n = function (type, source) {
        var sh = gl.createShader(type);
        gl.shaderSource(sh, source); gl.compileShader(sh);
        if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) console.error('lumieres : ' + gl.getShaderInfoLog(sh));
        gl.attachShader(progL, sh); gl.deleteShader(sh);
      };
      n(gl.VERTEX_SHADER, VL); n(gl.FRAGMENT_SHADER, FL); gl.linkProgram(progL);
      if (!gl.getProgramParameter(progL, gl.LINK_STATUS)) console.error('lumieres : ' + gl.getProgramInfoLog(progL));
      for (var j = gl.getProgramParameter(progL, gl.ACTIVE_UNIFORMS); j--;) { var m = gl.getActiveUniform(progL, j).name; uL[m] = gl.getUniformLocation(progL, m); }
      [[vaoL, tamponL], [vaoFeu, tamponFeu]].forEach(function (x) {
        gl.bindVertexArray(x[0]); gl.bindBuffer(gl.ARRAY_BUFFER, x[1]);
        gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 16, 0);
      });
      gl.bindVertexArray(null); gl.bindBuffer(gl.ARRAY_BUFFER, null);
    })();

    // Bruit de valeur périodique, graine fixe.
    var pix = new Uint8Array(65536), graine = 20261127, hasard = new Float32Array(5376), px, py;
    for (i = 0; i < hasard.length; i++) { graine = (graine * 1664525 + 1013904223) >>> 0; hasard[i] = graine / 4294967296; }
    function valeur(x, y, n, base) {
      var xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi, x1 = (xi + 1) % n, y1 = (yi + 1) % n;
      fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
      var a = hasard[base + yi * n + xi], b = hasard[base + yi * n + x1], c = hasard[base + y1 * n + xi], d = hasard[base + y1 * n + x1];
      return a + (b - a) * fx + (c - a + (a - b - c + d) * fx) * fy;
    }
    for (py = 0; py < 256; py++) for (px = 0; px < 256; px++) {
      pix[py * 256 + px] = 255 * (0.57 * valeur(px / 16, py / 16, 16, 0) + 0.29 * valeur(px / 8, py / 8, 32, 256) + 0.14 * valeur(px / 4, py / 4, 64, 1280));
    }
    // Liaisons et dépaquetage trouvés : neutralisés, puis rendus.
    var P = [gl.UNPACK_FLIP_Y_WEBGL, gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, gl.UNPACK_ALIGNMENT, gl.UNPACK_ROW_LENGTH, gl.UNPACK_SKIP_ROWS, gl.UNPACK_SKIP_PIXELS];
    var avant = [gl.getParameter(gl.TEXTURE_BINDING_2D), gl.getParameter(gl.PIXEL_UNPACK_BUFFER_BINDING)];
    gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER, null);
    for (i = 0; i < 6; i++) { avant.push(gl.getParameter(P[i])); gl.pixelStorei(P[i], i === 2 ? 1 : 0); }
    gl.bindTexture(gl.TEXTURE_2D, bruit);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 256, 256, 0, gl.RED, gl.UNSIGNED_BYTE, pix);
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.bindTexture(gl.TEXTURE_2D, avant[0]); gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER, avant[1]);
    for (i = 0; i < 6; i++) gl.pixelStorei(P[i], avant[i + 2]);

    function rayon(m, x, y, o) {
      var aw = m[3] * x + m[7] * y - m[11] + m[15], bw = aw + 2 * m[11], i, l = 0;
      for (i = 0; i < 3; i++) { o[i] = (m[i] * x + m[4 + i] * y + m[8 + i] + m[12 + i]) / bw - (m[i] * x + m[4 + i] * y - m[8 + i] + m[12 + i]) / aw; l += o[i] * o[i]; }
      l = Math.sqrt(l) || 1; o[0] /= l; o[1] /= l; o[2] /= l;
    }
    function hauteur(m, x, y) { rayon(m, x, y, D); return D[0] * N[0] + D[1] * N[1] + D[2] * N[2]; }
    // MapLibre coupe la carte sous l'horizon vrai (sa fonction ge) : le repère du ciel penche d'autant.
    function repere(m) {
      rayon(m, 0, 0, F);
      var a = Math.max(5 * RAD, Math.min(Math.PI / 2, -Math.asin(F[2]))), l = Math.sqrt(F[0] * F[0] + F[1] * F[1]);
      var b = a - Math.atan(Math.min(0.85 * Math.tan(a), Math.tan(a - 0.75 * RAD))), s = Math.sin(b), c = Math.cos(b);
      var x = l > 1e-6 ? F[0] / l : 0, y = l > 1e-6 ? F[1] / l : 1;
      N[0] = s * x; N[1] = s * y; N[2] = c;
      REP[0] = c + (1 - c) * y * y; REP[1] = REP[3] = -(1 - c) * x * y; REP[2] = s * x;
      REP[4] = c + (1 - c) * x * x; REP[5] = s * y; REP[6] = -s * x; REP[7] = -s * y; REP[8] = c;
    }
    // y de découpe où la hauteur vaut h0 sur la colonne x ; ±1,1 hors écran.
    function ligne(m, x, h0) {
      var a = -1, b = 1, i;
      for (i = 0; i < 20; i++) if (hauteur(m, x, (a + b) / 2) < h0) a = (a + b) / 2; else b = (a + b) / 2;
      return a < -0.99999 ? -1.1 : b > 0.99999 ? 1.1 : (a + b) / 2;
    }
    function passe(n, a, b) { gl.uniform1i(u.uPasse, n); gl.uniform2f(u.uY, Math.max(a, -1), Math.min(b, 1)); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); }

    return {
      dessiner: function (c) {
        var ciel = c.passe === 'ciel', s = c.soleil.loin ? c.soleil : lumiere(c.heure), m = c.mvpInverse, d, x, y, i;
        if (c.passe === 'lumieres') {
          var L = c.lumieres, b = c.bateau, nu = s.nuit, pxB, p0, w0, dy, a;
          if (nu < 0.04 || !c.merc) return;
          gl.useProgram(progL);
          gl.enable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE);
          gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.depthMask(false);
          gl.uniformMatrix4fv(uL.uMvp, false, c.mvp); gl.uniform3fv(uL.uMerc, c.merc);
          gl.uniform2f(uL.uViseur, c.taille[0], c.taille[1]);
          gl.uniform1f(uL.uTemps, c.temps % 628.3185307179586); gl.uniform1f(uL.uDpr, c.dpr || 1);
          if (L && L.length) {
            if (sourceL !== L) {
              sourceL = L; nL = L.length / 4;
              gl.bindBuffer(gl.ARRAY_BUFFER, tamponL); gl.bufferData(gl.ARRAY_BUFFER, L, gl.STATIC_DRAW); gl.bindBuffer(gl.ARRAY_BUFFER, null);
            }
            gl.uniform1f(uL.uMode, 0); gl.uniform1f(uL.uNuit, nu);
            gl.bindVertexArray(vaoL); gl.drawArrays(gl.POINTS, 0, nL);
          }
          // Reflet du feu de mouillage : une traînée de points qui tremblent sous le bateau, vers le bas de l'écran.
          if (b.auPort && nu > 0.05) {
            pxB = b.longueur * b.echelle / c.mpp * (c.dpr || 1);   // le bateau à l'écran, en px réels
            w0 = c.mvp[15]; x = c.mvp[12]; y = c.mvp[13];          // (0, 0, 0) : la flottaison du bateau
            if (w0 > 0) {
              p0 = y / w0; dy = pxB * 1.25 / 14 * 2 / c.taille[1];
              for (i = 0; i < 14; i++) {
                a = 1 - i / 14;
                feu[i * 4] = x / w0; feu[i * 4 + 1] = p0 - 0.35 * pxB * 2 / c.taille[1] - dy * i;
                feu[i * 4 + 2] = Math.max(1.6, (3.2 - 1.8 * i / 14) * (c.dpr || 1) * pxB / 92);
                feu[i * 4 + 3] = 0.5 * a * a * Math.min(1, (nu - 0.05) * 4);
              }
              gl.bindBuffer(gl.ARRAY_BUFFER, tamponFeu); gl.bufferData(gl.ARRAY_BUFFER, feu, gl.DYNAMIC_DRAW); gl.bindBuffer(gl.ARRAY_BUFFER, null);
              gl.uniform1f(uL.uMode, 1); gl.uniform1f(uL.uNuit, nu);
              gl.bindVertexArray(vaoFeu); gl.disable(gl.DEPTH_TEST); gl.drawArrays(gl.POINTS, 0, 14);
            }
          }
          gl.bindVertexArray(null);
          gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
          return;
        }
        if (!ciel && c.passe !== 'voile') return;
        repere(m);
        var yh = ligne(m, 0, 0), dy = 6 / c.taille[1];
        if (ciel ? yh - dy >= 1 : yh + dy <= -1) return;
        // Écart du voile à 1 : nul en plein jour (passe sautée, vignettage éteint sans saut).
        for (i = 0, x = 0; i < 3; i++) { K[i] = s.leve[i] / s.gain[i]; x = Math.max(x, Math.abs(s.gain[i] - 1), s.leve[i]); }
        gl.useProgram(prog); gl.bindVertexArray(vao);
        gl.disable(gl.CULL_FACE); gl.disable(gl.STENCIL_TEST); gl.disable(gl.SCISSOR_TEST); gl.depthMask(false); gl.blendEquation(gl.FUNC_ADD);
        gl.uniformMatrix4fv(u.uInv, false, m); gl.uniformMatrix3fv(u.uRep, false, REP);
        gl.uniform1f(u.uQ, c.qualite); gl.uniform1f(u.uTemps, c.temps % 628.3185307179586); gl.uniform1f(u.uDpr, c.dpr || 1);
        gl.uniform1f(u.uVigne, s.vigne * lisse(0.004, 0.05, x)); d = s.azimut * RAD; gl.uniform2f(u.uAz, Math.sin(d), Math.cos(d));
        for (i = 0; i < 7; i++) gl.uniform3fv(u[V3[i]], s[V3[i]]);
        for (i = 0; i < 5; i++) gl.uniform1f(u[V1[i]], s[V1[i]]);
        gl.uniform3fv(u.zenith, s.ciel.zenith); gl.uniform3fv(u.horizon, s.ciel.horizon);
        if (ciel) {
          gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); gl.disable(gl.BLEND);
          // Nuages ancrés au monde ; dérive fixe de l'alizé (suivre c.vent ferait sauter le ciel).
          d = c.temps * 0.02;
          x = ((c.origine[0] + c.camera[0]) / 250000 + 0.985 * d) * 0.016;
          y = ((c.origine[1] + c.camera[1]) / 250000 + 0.174 * d) * 0.08;
          gl.uniform2f(u.uDerive, x - Math.floor(x), y - 2 * Math.floor(y / 2));
          gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, bruit); gl.uniform1i(u.uBruit, 0);
          passe(0, yh - dy, 1);
          gl.bindTexture(gl.TEXTURE_2D, null);
        } else {
          gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND);
          if (x > 0.004) {
            gl.blendColor(K[0], K[1], K[2], 0);
            gl.blendFuncSeparate(gl.CONSTANT_COLOR, gl.SRC_COLOR, gl.ZERO, gl.ONE);
            passe(1, -1, yh + dy);
            gl.blendColor(0, 0, 0, 0);
          }
          gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
          y = ligne(m, 1, -0.185 * (1 + 0.8 * s.lueur[0]));   // bas de la brume, au bord de l'écran
          if (y - dy < 1) passe(2, y - dy, yh + dy);
        }
        gl.bindVertexArray(null); gl.bindBuffer(gl.ARRAY_BUFFER, null); gl.activeTexture(gl.TEXTURE0);
        gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      },
      liberer: function () {
        gl.deleteProgram(prog); gl.deleteVertexArray(vao); gl.deleteTexture(bruit);
        gl.deleteProgram(progL); gl.deleteVertexArray(vaoL); gl.deleteVertexArray(vaoFeu); gl.deleteBuffer(tamponL); gl.deleteBuffer(tamponFeu);
      }
    };
  }

  window.portolea = window.portolea || {};
  window.portolea.cine3d = window.portolea.cine3d || {};
  window.portolea.cine3d.lumiere = lumiere;
  window.portolea.cine3d.ciel = { creer: creer };
})();
