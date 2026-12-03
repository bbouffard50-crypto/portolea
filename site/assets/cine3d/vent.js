/* Cinéma 3D — le vent : ombres de nuages (passe « ombres »), qui dérivent sous le vent. Sans mémoire : l'image ne dépend que de c.
   Motifs ancrés au monde, maille doublée par paliers (taille constante à l'écran). Plus de filets d'air (retouche 3, jury) : pris
   pour des rayures de pellicule ; la houle orientée et les moutons disent le vent. */
(function () {
  'use strict';
  var RAD = Math.PI / 180, ZERO = [0, 0];
  // ombres : voile, période (px), vie (s), couverture, vie à pleine forme, secteur (°), entraînement
  var OMBRE = 0.12, PERIODE = 950, VIE = 22, COUV = 0.25, E0 = 0.75, SECTEUR = 30, KN = 1.5;

  var VS_PLEIN = `
uniform mat4 uInv; out vec4 vA, vB;
void main() {
 vec2 p = vec2((gl_VertexID << 1) & 2,gl_VertexID & 2)*2.-1.;
 vA = uInv*vec4(p,-1.,1.); vB = uInv*vec4(p,1.,1.); gl_Position = vec4(p,0.,1.);
}`;
  // par couche : uM monde → texture, uO décalages (fin, grossier), uS seuil ; uP palier, portée, 1 / distance
  var FS_OMBRES = `
in vec4 vA, vB; out vec4 o;
uniform sampler2D uT; uniform vec4 uM[4], uO[4], uC; uniform vec3 uP; uniform vec2 uS[4];
float couche(vec2 w,float d,float f,int i) {
 float s = uS[i].x, n = d*length(uM[i].xy)*256., h = -9., m = log2(n)+f;
 if (s > .99) return 1.;
 vec2 q = mat2(uM[i])*w;
 if (uP.x < .98) h = textureLod(uT,q+uO[i].xy,m).r-.8*uP.x*uP.x;
 if (uP.x > .02) h = max(h,textureLod(uT,q*.5+uO[i].zw,m-1.).r-.8*(1.-uP.x)*(1.-uP.x));
 n = .06+.12*n*exp2(f);   // pénombre (un sixième du nuage), plus large au loin
 return 1.-smoothstep(s-n,s+n,h)*mix(.7,1.,smoothstep(s,s+.35,h))*uS[i].y;
}
void main() {
 vec3 a = vA.xyz/vA.w, d = vB.xyz/vB.w-a;
 float s = a.z/max(-d.z,1e-5*length(d)), r = length(d)*s*uP.z;
 vec2 w = a.xy+d.xy*s;
 float e = max(length(dFdx(w)),length(dFdy(w))), f = 1.2*smoothstep(1.1,2.6,r);
 if (d.z >= 0. || r > uP.y) discard;
 float k = (1.-couche(w,e,f,0)*couche(w,e,f,1)*couche(w,e,f,2)*couche(w,e,f,3))*(1.-smoothstep(1.15,uP.y,r));
 if (k < .004) discard;
 o = vec4(1.-uC.rgb*k,1.);   // multiplicatif : la mer garde sa teinte
}`;

  function lisse(a, b, x) { var t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); }
  function tirage(n) {
    n = Math.imul(n ^ (n >>> 15), 0x2c1b3c6d); n = Math.imul(n ^ (n >>> 12), 0x297a2d39);
    return ((n ^ (n >>> 15)) >>> 0) / 4294967296;
  }

  // Des rues de cumulus dans l'axe (3, 1) du tore (81 texels entre deux rues), bordées et trouées par un bruit fractal : contour
  // irrégulier, sans lobes ronds. part[v] : part des texels ≥ v / 255.
  function tissuNuages(part) {
    var N = 256, P = N / Math.sqrt(10), A = new Float32Array(N * N), o = new Uint8Array(N * N), n = 7, i, j, k, d, r;
    function alea() { return tirage(n++); }
    function bruit(p0, p1) {   // bruit de valeur périodique, mailles de p0 à p1 texels, poids 0,6 par octave ; ≈ 0 à 1
      var g = new Float32Array(N * N), p, w, t, x, y, u, v, a, b, m, q;
      for (p = p0, w = 1, t = 0; p >= p1; p /= 2, t += w, w *= 0.6) {
        m = N / p; q = new Float32Array(m * m);
        for (k = 0; k < m * m; k++) q[k] = alea();
        for (y = 0; y < N; y++) for (x = 0; x < N; x++) {
          u = x / p; v = y / p; a = Math.floor(u); b = Math.floor(v); u -= a; v -= b; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v);
          g[y * N + x] += w * ((q[b % m * m + a % m] * (1 - u) + q[b % m * m + (a + 1) % m] * u) * (1 - v)
            + (q[(b + 1) % m * m + a % m] * (1 - u) + q[(b + 1) % m * m + (a + 1) % m] * u) * v);
        }
      }
      for (k = 0; k < N * N; k++) g[k] /= t;
      return g;
    }
    var f = bruit(64, 8), ondule = bruit(64, 16);
    for (j = 0; j < N; j++) for (i = 0; i < N; i++) {
      k = j * N + i; d = -0.3162 * i + 0.9487 * j + 56 * (ondule[k] - 0.5);   // travers de la rue, ondulé
      d -= P * Math.floor(d / P) + P / 2;
      A[k] = Math.exp(-d * d / 360) * Math.max(0, 2.4 * f[k] - 0.85);
    }
    for (k = 0, r = 0; k < N * N; k++) r = Math.max(r, A[k]);
    for (k = 0; k < N * N; k++) { d = o[k] = Math.round(A[k] / r * 255); part[d] += 1 / (N * N); }
    for (i = 254; i >= 0; i--) part[i] += part[i + 1];
    return o;
  }

  function creer(gl) {
    function programme(vs, fs, noms) {
      var p = gl.createProgram(), u = { p: p };
      [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].forEach(function (x) {
        var s = gl.createShader(x[0]);
        gl.shaderSource(s, '#version 300 es\nprecision highp float; precision highp int;\n' + x[1]); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error('vent : ' + gl.getShaderInfoLog(s));
        gl.attachShader(p, s); gl.deleteShader(s);
      });
      gl.linkProgram(p);
      noms.split(' ').forEach(function (k) { u[k] = gl.getUniformLocation(p, k); });
      return u;
    }
    var po = programme(VS_PLEIN, FS_OMBRES, 'uInv uT uM uO uS uP uC');
    var vao = gl.createVertexArray(), tex = gl.createTexture(), avant = gl.getParameter(gl.TEXTURE_BINDING_2D), part = new Float32Array(257);
    // dépaquetage neutre le temps du chargement
    var pk = [gl.UNPACK_FLIP_Y_WEBGL, gl.UNPACK_ROW_LENGTH, gl.UNPACK_SKIP_ROWS, gl.UNPACK_SKIP_PIXELS];
    var vu = pk.map(function (x, i) { var v = gl.getParameter(x); gl.pixelStorei(x, 0); return v; }), pub = gl.getParameter(gl.PIXEL_UNPACK_BUFFER_BINDING);
    gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER, null); gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, 256, 256, 0, gl.RED, gl.UNSIGNED_BYTE, tissuNuages(part));
    gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.bindTexture(gl.TEXTURE_2D, avant); gl.bindBuffer(gl.PIXEL_UNPACK_BUFFER, pub);
    pk.forEach(function (x, i) { gl.pixelStorei(x, vu[i]); });

    var mats = new Float32Array(16), decal = new Float32Array(16), seuils = new Float32Array(8);
    var S = new Float64Array(2);   // profondeur du sol au centre de l'écran, distance de l'œil (tableau : aucune allocation par image)

    function viser(c) {
      var m = c.mvpInverse, aw = m[15] - m[11], bw = m[15] + m[11], az = (m[14] - m[10]) / aw, bz = (m[14] + m[10]) / bw, s, x, y;
      if (!(az > bz && az > 0)) return false;
      s = az / (az - bz);
      x = (m[12] - m[8]) / aw; x += ((m[12] + m[8]) / bw - x) * s;
      y = (m[13] - m[9]) / aw; y += ((m[13] + m[9]) / bw - y) * s;
      S[0] = c.mvp[3] * x + c.mvp[7] * y + c.mvp[15];
      x -= c.camera[0]; y -= c.camera[1]; S[1] = Math.sqrt(x * x + y * y + c.camera[2] * c.camera[2]);
      return S[0] > 0;
    }
    function seuil(C) {   // couverture proportionnelle à la vie
      for (var v = 1; v < 255 && part[v] > C; v++);
      return (v - (C - part[v]) / Math.max(part[v - 1] - part[v], 1e-6)) / 255;
    }

    function ombres(c) {
      var s = c.soleil, v = c.vent, q = Math.min(1, Math.max(0, c.qualite)), jour = lisse(1, 14, s.elevation) * (1 - s.nuit), D = c.derive || ZERO;
      var lg = Math.log2(PERIODE * Math.pow(c.mpp, 0.8) * 2.3), palier = Math.floor(lg), base = Math.pow(2, palier);
      var gx = -Math.sin(v.dir * RAD), gy = -Math.cos(v.dir * RAD), vit = 22 + 1.6 * Math.min(v.force, 35), i, l, id, e, ph, cyc, g, co, si, per, d, X, Y;
      // rues dans le vent : orientations fixes de 30 en 30°, en fondu
      var an = (Math.atan2(gy, gx) / RAD + 180) % 180 / SECTEUR, k0 = Math.floor(an), b = 0.45 - 0.1 * q, wf = lisse(b, 1 - b, an - k0);
      if (jour < 0.02) return;
      X = c.origine[0] - KN * D[0]; Y = c.origine[1] - KN * D[1];
      for (i = 0; i < 4; i++) {   // 0, 1 : orientation paire, 2, 3 : impaire ; vies opposées, mêmes rues
        id = (k0 + ((k0 + (i >> 1)) & 1)) % 6;
        ph = c.temps / VIE + (i & 1) / 2 + (i >> 1) / 4; cyc = Math.floor(ph); ph -= cyc;
        e = Math.sin(Math.PI * ph); e *= e * (id === k0 ? 1 - wf : wf);
        // sous E0, il garde sa forme et pâlit
        seuils[2 * i] = e < 0.01 ? 2 : seuil(Math.max(e, E0) * COUV); seuils[2 * i + 1] = Math.min(1, e / E0);
        g = cyc * 7919 + id * 131 + (i & 1) * 37;
        per = base * (0.85 + 0.35 * tirage(id));
        d = id * SECTEUR * RAD; e = Math.cos(d) * gx + Math.sin(d) * gy; d -= 0.32175;   // la rue (3, 1) de la texture dans l'axe
        co = Math.cos(d) / per; si = Math.sin(d) / per;
        mats[4 * i] = mats[4 * i + 3] = co; mats[4 * i + 1] = -si; mats[4 * i + 2] = si;
        // glisse sous le vent le long de sa rue ; à chaque génération, un autre tronçon
        d = (e > 0 ? -vit : vit) / PERIODE * VIE * (ph - 0.5);
        for (l = 1; l < 3; l++) {
          e = d + 3.162 * tirage(g + palier + l);
          decal[4 * i + 2 * l - 2] = ((co * X + si * Y) / l + 0.9487 * e) % 1;
          decal[4 * i + 2 * l - 1] = ((co * Y - si * X) / l + 0.3162 * e) % 1;
        }
      }
      gl.useProgram(po.p);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.uniform1i(po.uT, 0);
      gl.uniformMatrix4fv(po.uInv, false, c.mvpInverse);
      gl.uniform4fv(po.uM, mats); gl.uniform4fv(po.uO, decal); gl.uniform2fv(po.uS, seuils);
      gl.uniform3f(po.uP, lisse(b - 0.05, 1.05 - b, lg - palier), 2 + 0.6 * lisse(0, 0.3, q), 1 / S[1]);
      // ombre neutre, multiplicative, 12 % au plus : elle baisse la lumière sans bleuir, pour ne pas imiter une fosse sur une carte
      // où la couleur dit la profondeur ; cumulus plus petits, à bord plus net, en rues dans le vent, qui passent aussi sur la terre
      g = OMBRE * jour;
      gl.uniform4f(po.uC, g, 0.96 * g, 0.9 * g, g); gl.blendFunc(gl.ZERO, gl.SRC_COLOR);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.bindTexture(gl.TEXTURE_2D, null);
    }

    return {
      dessiner: function (c) {
        if (c.passe !== 'ombres' || !viser(c)) return;
        gl.disable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE); gl.disable(gl.STENCIL_TEST); gl.disable(gl.SCISSOR_TEST);
        gl.enable(gl.BLEND); gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.colorMask(true, true, true, true);
        gl.bindVertexArray(vao);
        ombres(c);
        gl.bindVertexArray(null); gl.bindBuffer(gl.ARRAY_BUFFER, null); gl.activeTexture(gl.TEXTURE0);
      },
      liberer: function () { gl.deleteProgram(po.p); gl.deleteVertexArray(vao); gl.deleteTexture(tex); }
    };
  }

  window.portolea = window.portolea || {};
  window.portolea.cine3d = window.portolea.cine3d || {};
  window.portolea.cine3d.vent = { creer: creer };
})();
