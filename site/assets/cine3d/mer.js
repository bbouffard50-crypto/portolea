/* Portolea — cinéma 3D : la mer (passe 'mer'), après les couches drapées : elle lit la carte déjà peinte (recopie réduite) et ne
   pose rien sur la terre, moins de détail sur les hauts-fonds. Trois trains de houle orientés par le vent, risées, moutons et
   reflet au pixel CSS dans un tampon, recopié en dégradé ; le sillage, un ruban à pleine définition. Motifs tenus au monde. */
(function () {
  'use strict';
  var RAD = Math.PI / 180, N = 256, NV = 96, PTS = 50, RO = 1.93, PENTE = 0.65 / Math.log2(1.93), SMAX = 4.5, COL = [-9, -0.45, 0, 0.45, 9];
  var LUNE = [0.55, 0.65, 0.9], ARGENT = [0.8, 0.88, 1], ECUME = [0.95, 0.975, 1], ECUME_NUIT = [0.78, 0.9, 1], OMBRE = [0.02, 0.17, 0.3], NUIT = [0.32, 0.4, 0.62];
  // trains de houle : longueur d'onde (m), écart au vent (°), crêtes par seconde, pente
  var TRAINS = [[2800, 0, 0.12, 0.55], [3600, 17, 0.1, 0.4], [2300, -24, 0.14, 0.3]];
  var U4 = ['uHoule', 'uRisee', 'uMouton', 'uReflet', 'uDivers', 'uTaille', 'uBat'], ZERO3 = [0, 0, 0];

  var COMMUN = `#version 300 es
precision highp float;
uniform vec4 uB,uB2;
uniform vec3 uCam,uCiel,uEcu,uOmb,uBr;
uniform vec2 uEcr;
uniform sampler2D uFd;
out vec4 o;
uvec2 hache(uvec2 v){v=v*1664525u+1013904223u;v.x+=v.y*1664525u;v.y+=v.x*1664525u;v^=v>>16u;v.x+=v.y*1664525u;v.y+=v.x*1664525u;return v^v>>16u;}
float oct(uint h,int k){return float(h>>uint(8*k)&255u)/255.;}
// part visible : ma brume au loin, le brouillard de MapLibre (relief), le rayon rasant
float brouil(vec2 w){return max(uB.y*(1.-uB.z/(dot(uB2.xy,w)+uB2.z))-uB.w,0.)/(1.-uB.w);}
float clair(vec2 w){
 vec3 d=vec3(w,0.)-uCam;float l=length(d),b=brouil(w);
 return min(1.,exp(.25-l*uB.x))*max(1.-2.5*b*b*uB2.w,0.)*smoothstep(.02,.1,-d.z/l);
}
// la carte déjà peinte sous ce pixel (recopiée à 1 px CSS), brouillard de MapLibre ôté : x mer (0 sur la terre), y haut-fond (turquoise)
vec2 fond(vec2 w){
 vec3 m=texture(uFd,gl_FragCoord.xy*uEcr).rgb;float b=brouil(w),a=min(b*b*uB2.w,.85);
 m=sqrt(max((m*m-a*uBr)/(1.-a),0.));
 return vec2(smoothstep(.02,.1,m.b-m.r),smoothstep(.55,.8,dot(m,vec3(.25,.6,.15))));
}
`;

  var FS = COMMUN + `in vec4 vA,vB;
// uHoule : x+y·log2(empreinte) = rang d'octave, z clapot, w relief ; uRisee : x, y poids des deux octaves, z force, w calme ;
// uMouton : x densité, y temps, z, w poids des deux grilles ; uReflet : x variance des pentes, y gain, z blanchiment, w éclats ;
// uDivers : xy pas du monde par image (m), z ombre de fond, w qualité 0-2 ; uTaille : x moutons, y densité, z houle, w nuit ;
// uBat : xy bateau, z 1 / longueur à l'écran, w 1 / distance de l'œil au bateau ; uHor : reflet chaud de l'horizon (heure dorée)
uniform vec4 uO[10],uTr[3],uHoule,uRisee,uMouton,uReflet,uDivers,uTaille,uBat;
uniform vec3 uSol,uEcl,uHor;
uniform sampler2D uT;
vec2 g=vec2(0.);float h=0.;
vec2 rep(int i,vec2 w){vec4 q=uO[i];return vec2(dot(q.xy,w),q.y*w.x-q.x*w.y)+q.zw;}
// une octave étirée d'un facteur entier a (houle 2,1 : crêtes longues ; clapot 2,3 : étalé) ; ce qui stroboscoperait s'efface
void onde(int i,vec2 w,vec2 a,float s,float p,vec2 d){
 vec4 q=uO[i],t=texture(uT,(rep(i,w)+d)*a)*2.-1.;vec2 u=normalize(q.xy);
 s*=1.-p*smoothstep(.35,.55,length(uDivers.xy)*52.*length(q.xy));
 g+=s*(t.x*u+t.y*a.y/a.x*vec2(u.y,-u.x));h+=s*t.z;
}
// Moutons, un par cellule et par vie, nés sur une crête : un trait blanc le long de la crête, un halo laiteux, puis l'écume
// laissée en amont, en dentelle (l'alpha seul, jamais le contour) ; une quinzaine de pixels au plus.
float mouton(int i,vec2 w,float fp,float r,float d){
 vec4 q=uO[i];vec2 c=rep(i,w)*36.,ci=floor(c),e;
 uvec2 id=uvec2(mod(ci,36.)),h=hache(id+7u);
 float x=uMouton.y/(2.5+2.*oct(h.x,0))+oct(h.x,1),n=floor(x),t=x-n,a=fp*36.*length(q.xy),s;
 h=hache(id+uvec2(uint(n)*7919u,h.y));
 if(oct(h.x,0)>uMouton.x*(.6+r)*d)return 0.;
 e=.3+.4*vec2(oct(h.x,1),oct(h.x,2));
 if(textureLod(uT,(ci+e)/36.*vec2(2,1),1.).b<.6)return 0.;
 s=min((.4+.6*oct(h.y,0))*uTaille.x,28.*a);
 // une virgule le long de la crête (en travers du vent), la pointe ramenée au vent ; puis l'écume laissée en amont, en dentelle
 // étirée comme elle ; fondu au bord de la cellule : jamais de coupe nette
 float an=a/s,wx=max(.05,1.2*an),L=.05+.3*t,u,dl=smoothstep(-.35,.25,textureLod(uT,c*vec2(2,1),clamp(log2(a*512.),0.,8.)).a-.5);
 vec2 b=smoothstep(0.,.15,c-ci)*smoothstep(1.,.85,c-ci);
 x=(oct(h.y,1)-.5)*.3;e=mat2(cos(x),sin(x),-sin(x),cos(x))*(c-ci-e)/s;e.y/=.8+.5*oct(h.y,2);
 e.x+=(.25+1.1*step(0.,e.y))*e.y*e.y;u=(e.x+.5*L)/(.5*L+.03);
 x=max(exp(-pow(e.x/wx,2.)-pow(e.y/(.42-.2*step(0.,e.y)),2.))*.05/wx*smoothstep(0.,.08,t)*(1.-smoothstep(.3,.55,t)),
  .45*dl*exp(-u*u-pow(e.y/(.36-.1*t),2.))*smoothstep(.1,.3,t)*(1.-smoothstep(.5,.95,t)));
 return x*b.x*b.y*(1.-smoothstep(.07,.14,an))*(1.-.7*smoothstep(.15,.5,length(uDivers.xy)*36.*length(q.xy)/s));
}
// Éclats, un par cellule et par vie (0,3 à 0,6 s), plus probables au cœur du reflet ; un peu étirés par le défilement (longueur
// variée), éteints au-delà d'un quart d'onde par image ; fondus au bord de la cellule.
float eclat(int i,vec2 w,float p,float fp){
 vec4 q=uO[i];vec2 c=rep(i,w)*64.,ci=floor(c),e,f;
 uvec2 id=uvec2(mod(ci,64.)),h=hache(id+3u);
 float x=uMouton.y/(.3+.3*oct(h.x,0))+oct(h.x,1),n=floor(x),t=x-n,z=1./(64.*length(q.xy)*fp*uTaille.y),l;
 h=hache(id+uvec2(uint(n)*7919u,h.y));
 e=c-ci;f=smoothstep(0.,.15,e)*smoothstep(1.,.85,e);
 p=smoothstep(oct(h.x,0),oct(h.x,0)+.3,p)*(1.-smoothstep(.1,.25,36.*length(q.xy)*length(uDivers.xy)))*f.x*f.y;
 if(p<=0.)return 0.;
 e-=.25+.5*vec2(oct(h.x,1),oct(h.x,2));f=vec2(dot(q.xy,uDivers.xy),q.y*uDivers.x-q.x*uDivers.y)*32.*(.3+.7*oct(h.y,2));
 l=dot(f,f);if(l>1e-8)e-=f*clamp(dot(e,f)/l,-.5,.5);
 x=length(e)*z/(.7+.9*oct(h.y,1));
 return p*pow(sin(3.1416*t),2.)*(exp(-x*x*1.4)+.25*exp(-x))*(.5+.8*oct(h.y,0))*smoothstep(2.5,5.,z)/(1.+.5*sqrt(l)*z);
}
void main(){
 vec3 p=vA.xyz/vA.w,d=vB.xyz/vB.w-p;
 vec2 w=p.xy-d.xy*(p.z/d.z),W,fx=vec2(length(dFdx(w)),length(dFdy(w)));
 float fp=max(fx.x,fx.y),cl=clair(w);
 o=vec4(0.);
 if(d.z>=0.||cl<.004)return;
 vec2 fd=fond(w);
 if(fd.x<.004)return;
 vec3 V=normalize(uCam-vec3(w,0.));
 // le détail se tient autour du bateau : au-delà de deux longueurs, et dans le lointain, la mer redevient la carte ; sur les
 // hauts-fonds, il tombe au tiers
 float det=(.1+.9*(1.-smoothstep(1.,2.4,length(w-uBat.xy)*uBat.z))*(1.-smoothstep(1.4,2.8,length(vec3(w,0.)-uCam)*uBat.w)))*(1.-.7*fd.y);
 // vue verticale : houle plus longue, moins de relief ni d'ombrage de biais (sinon, du métal martelé)
 float vt=smoothstep(.8,.97,V.z),l=clamp(uHoule.x+uHoule.y*log2(fp)+.3*vt,2.,6.99),f=fract(l),r=0.,
  n8=texture(uT,rep(8,w)*vec2(1,2)).a,n9=texture(uT,rep(9,w)*vec2(1,2)).a;
 int k=int(l),Q=int(uDivers.w);
 W=vec2(cos(f*1.5708),sin(f*1.5708));W*=W;W/=length(W);
 // crêtes déformées par un bruit large : plus de rangées régulières (velours côtelé)
 vec2 dw=vec2(n8-.5,n9-.5)*.15;
 onde(k,w,vec2(3,1),.4*W.x*uTaille.z*det,.6,dw);onde(k+1,w,vec2(3,1),.4*W.y*uTaille.z*det,.6,dw);
 // trois trains de houle orientés par le vent (crêtes en travers), d'un tiers à la moitié du pion ; la texture n'est plus qu'un
 // bruit fin dessous
 for(int i=0;i<3;i++){vec4 q=uTr[i];float a=dot(q.xy,w)+q.z;g+=q.w*det*normalize(q.xy)*cos(a);h+=.5*q.w*det*sin(a);}
 float hh=h,x=uHoule.z*(1.-.5*vt)*det*det;
 // clapot ondulé par la houle (pas de quadrillage) ; risées étirées dans le lit du vent
 if(Q>0){
  vec2 dh=vec2(h,g.x)*.012;onde(k-2,w,vec2(2,3),W.x*x,1.,dh);onde(k-1,w,vec2(2,3),W.y*x,1.,dh);
  r=smoothstep(.56,.72,.5+uRisee.x*(n8-.5)+uRisee.y*(n9-.5));
 }
 float rs=r*uRisee.z*(1.-.7*vt),c;
 g*=uHoule.w*(1.-.6*rs)*(1.-.4*vt);
 // versant vu de face et creux vers le bleu du large ; versant fuyant, versant à l'astre et crête vers le ciel (crêtes à demi)
 c=(dot(g,V.xy)*.7-dot(g,uSol.xy)*.6)*(1.-.7*vt)+uHoule.w*(1.-.6*rs)*(smoothstep(0.,.9,hh)-.25)*.15*det;
 // reflet : pentes gaussiennes (Cox et Munk), compressé (pas d'aplat blanc) ; éclats au cœur du chemin, taillés d'après
 // l'empreinte moyenne (au ras de l'eau, des tirets couchés plutôt que rien)
 vec3 H=normalize(uSol+V);vec2 e=H.xy/H.z+g;
 float pg=exp(-dot(e,e)/uReflet.x),ref=pg*(.12+.88*pow(1.-dot(H,V),5.))*uReflet.y*(1.-.8*rs),sc=0.,m=0.,
  vis=smoothstep(.5,.9,cl)*(1.-.7*fd.y),pe=pg*pg*exp(-3.*dot(H.xy,H.xy)/H.z/H.z/uReflet.x)*uReflet.w*(1.-.9*rs)*(1.-.6*vt)*vis;
 ref=uTaille.w*(1.-exp(-1.1*ref/uTaille.w));
 if(Q>0){
  x=sqrt(fx.x*fx.y);if(pe>.01)sc=Q>1?eclat(2,w,pe*uMouton.z,x)+eclat(3,w,pe*uMouton.w,x):eclat(uMouton.z>uMouton.w?2:3,w,pe,x);
  if(uMouton.x>0.)m=.7*(.3+.7*det)*min(Q>1?mouton(3,w,fp,r,uMouton.z)+mouton(4,w,fp,r,uMouton.w):mouton(uMouton.z>uMouton.w?3:4,w,fp,r,1.),1.)*vis;
 }
 float a=(clamp(-c,0.,.3)+.27*rs+uDivers.z)*cl*cl;
 o=(vec4(uCiel*(max(c,0.)+.12*r*uRisee.w)*cl+mix(uEcl,uEcu,uReflet.z)*ref*sqrt(cl)+uEcl*sc*vis*uTaille.w+uOmb*a
  +uHor*pow(1.-max(V.z,0.),3.)*cl*(.3+1.7*pow(max(-dot(V.xy,uSol.xy)/max(length(V.xy)*length(uSol.xy),1e-4),0.),3.)),a)*(1.-m)+vec4(uEcu,1.)*m)*fd.x;
}`;

  var VS = `#version 300 es
uniform mat4 uInv;out vec4 vA,vB;
void main(){vec2 v=vec2((gl_VertexID<<1)&2,gl_VertexID&2)*2.-1.;vA=uInv*vec4(v,-1.,1.);vB=uInv*vec4(v,1.,1.);gl_Position=vec4(v,0.,1.);}`;
  // recopie du tampon (prémultiplié, bilinéaire)
  var VS_C = `#version 300 es
out vec2 u;void main(){u=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(u*2.-1.,0.,1.);}`;
  var FS_C = `#version 300 es
precision mediump float;uniform sampler2D uS;in vec2 u;out vec4 o;void main(){o=texture(uS,u);}`;

  // texture sans couture : pentes (R, V) et hauteur (B) de 48 ondes de houle ; en A, un bruit doux
  var FS_T = `#version 300 es
precision highp float;
uniform vec4 uW[${NV}];uniform vec3 uN;out vec4 o;
void main(){
 ivec2 p=ivec2(gl_FragCoord.xy);vec4 s=vec4(0.),w;float a;
 for(int i=0;i<${NV};i++){
  w=uW[i];a=float((int(w.x)*p.x+int(w.y)*p.y+int(w.w))&255)*.0245437;
  if(i<${NV / 2})s.xyz+=w.z*vec3(-sin(a)*w.xy,cos(a));else s.w+=w.z*cos(a);
 }
 o=clamp(.5+s*uN.xxyz,0.,1.);
}`;

  var VS_S = `#version 300 es
layout(location=0) in vec2 aP;layout(location=1) in vec4 aS;
uniform mat4 uMvp;out vec4 v;out vec2 vW;
void main(){v=aS;vW=aP;gl_Position=uMvp*vec4(aP,0.,1.);}`;

  // Le sillage, en longueurs de bateau L. v : s depuis l'étrave, travers signé, âge (s), part de la demi-largeur.
  // uF : x coques (±L), y demi-largeur d'une coque, z force, w moteur (0 voile, 1 moteur) ; uG : x, y stries (phase, pas par
  // seconde), z alpha. Deux bras fins en V (19,5°) depuis les étraves, prolongés de crêtes de Kelvin ; au centre, une écume étroite,
  // striée dans l'axe, tenue à l'eau (instant de passage) : elle glisse vers l'arrière.
  var FS_S = COMMUN + `in vec4 v;in vec2 vW;
uniform vec4 uF,uG;
// bruit de valeur, grille hachée de période 256 : aucune répétition le long du sillage
float vb(vec2 p){
 vec2 i=floor(p),f=p-i;uvec2 h=uvec2(ivec2(i)&255),u=uvec2(1,0),m=uvec2(255);f*=f*(3.-2.*f);
 return mix(mix(oct(hache(h).x,0),oct(hache((h+u)&m).x,0),f.x),mix(oct(hache((h+u.yx)&m).x,0),oct(hache((h+1u)&m).x,0),f.x),f.y);
}
void main(){
 float s=v.x,a=abs(v.y),aa=fwidth(v.y),Lf=mix(2.2,4.6,uF.w),hc=uF.x*(1.-smoothstep(1.2,3.,s)),
  wT=uF.y*(1.+(.3+.3*uF.w)*sqrt(max(s-.95,0.)))+.85*(uF.x-hc),A=uF.x+uF.y+.354*s,wa=max(.013+.008*s,1.1*aa),dA=(a-A)/wa;
 if(abs(a-hc)>wT+2.*aa+.02&&abs(dA)>4.&&s>.6)discard;   // ni écume ni V : rien à calculer ni à écrire
 // écume : profil doux en travers, stries douces étirées dans l'axe (instant de passage × travers, rien sous 2 px), qui
 // s'émiettent avec l'âge ; franche au tableau arrière, à moitié pour un voilier (éteinte en 1,2 longueur), pleine pour le moteur ;
 // moustache de part et d'autre de l'étrave
 vec2 p=vec2(uG.x-v.z*uG.y,v.y*16.);
 float n=.65*vb(p)+.35*vb(p*vec2(2.,1.9)+vec2(37,11)),fin=(1.-smoothstep(.55*Lf,Lf,s))*(1.-smoothstep(9.,18.,v.z)),
  pr=(1.-smoothstep(.45,1.,(abs(a-hc)-aa)/wT))*smoothstep(.9,1.05,s)*fin,
  th=mix(.38,.62,smoothstep(1.2,Lf,s))-.12*uF.w,mm=max(smoothstep(th-.15,th+.15,n),1.-smoothstep(1.,mix(1.25,1.7,uF.w),s)),
  cv=pr*(.25+.75*mm)*(1.-.35*smoothstep(1.2,Lf,s))*mix(.5,1.,uF.w),
  dM=(abs(a-uF.x)-.6*uF.y-.5*s)/max(.025+.04*s,aa),mo=exp(-dM*dM-s/.3)*smoothstep(0.,.04,s),
 // bras du V : deux lignes fines et claires, droites, symétriques, dès l'étrave, effacées avec la distance et l'âge ; un creux
 // sombre au dehors
  bv=exp(-dA*dA)*exp(-.9*s)*smoothstep(0.,.12,s)*(1.-smoothstep(5.,12.,v.z)),
  ec=max(max(cv,.75*bv),.8*smoothstep(.15,.45,mo-.7*(1.-n))*(.55+.45*n))*uG.z,
  tr=exp(-(dA-1.6)*(dA-1.6))*exp(-.9*s)*smoothstep(0.,.3,s)*.2*(1.-ec),
  lait=exp(-pow((a-hc)/(wT*1.4+.03),2.))*smoothstep(.95,1.3,s)*fin;
 o=vec4(uCiel*lait*.12*(1.-ec)+uOmb*tr+uEcu*ec*mix(vec3(.62,.88,.94),vec3(1),max(mm,bv)),tr+ec)*uF.z*(1.-smoothstep(.8,1.,abs(v.w)))*clair(vW)*fond(vW).x;
}`;

  function programme(gl, vs, fs, noms) {
    var p = gl.createProgram(), u = { p: p };
    [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].forEach(function (x) {
      var s = gl.createShader(x[0]); gl.shaderSource(s, x[1]); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error('mer : ' + gl.getShaderInfoLog(s));
      gl.attachShader(p, s); gl.deleteShader(s);
    });
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) console.error('mer : ' + gl.getProgramInfoLog(p));
    noms.split(' ').forEach(function (k) { u[k] = gl.getUniformLocation(p, k); });
    return u;
  }
  function f32(n) { return new Float32Array(n); }
  function lisse(a, b, x) { var t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); }
  // la teinte d'une couleur (composante max à 1), rapprochée de l'argent
  function teinte(a, o, p) { var m = Math.max(a[0], a[1], a[2], 1e-3), i; for (i = 0; i < 3; i++) o[i] = a[i] / m + (ARGENT[i] - a[i] / m) * p; }

  function creer(gl) {
    var com = 'uB uB2 uCam uCiel uEcu uOmb uBr uEcr uFd ', pret = false, lw = 0, lh = 0, fond = null, fbF = gl.createFramebuffer();
    var mer = programme(gl, VS, FS, com + 'uT uO uTr uInv uSol uEcl uHor ' + U4.join(' ')), sil = programme(gl, VS_S, FS_S, com + 'uMvp uF uG');
    var gen = programme(gl, VS, FS_T, 'uW uN'), cop = programme(gl, VS_C, FS_C, '');
    var tex = gl.createTexture(), bas = null, fb = gl.createFramebuffer(), vao = gl.createVertexArray(), vaoS = gl.createVertexArray();
    var buf = gl.createBuffer(), ibuf = gl.createBuffer(), O = f32(40), TR = f32(12), F = f32(4), G = f32(4), B = f32(4), B2 = f32(4);
    var houle = f32(4), risee = f32(4), mouton = f32(4), reflet = f32(4), divers = f32(4), taille = f32(4), bat = f32(4), V4 = [houle, risee, mouton, reflet, divers, taille, bat];
    var CIEL = f32(3), ECL = f32(3), ECU = f32(3), OMB = f32(3), HOR = f32(3), T = [0, 0, 0], S = f32(PTS * 30), XY = f32(PTS * 3), SA = f32(PTS), DL = f32(PTS);
    var ix = new Uint16Array(PTS * 24), WV = f32(NV * 4), NRM = f32(3), sd = [0, 0, 0], vus = {}, g = 20261127, i, j, k, e, a, x, y;
    function alea() { g = (Math.imul(g, 1664525) + 1013904223) >>> 0; return g / 4294967296; }

    // houle : |k| 11 à 26 par tuile, écart type 11° (des trains orientés), hauteur en k^-1,5 ; bruit : |k| 1,5 à 30, en 1/k, étiré selon u
    for (i = 0; i < NV;) {
      j = i < NV / 2;
      if (j) { e = 11 * Math.pow(2.4, alea()); a = (alea() + alea() + alea() - 1.5) * 0.4; } else { e = 1.5 * Math.pow(20, alea()); a = alea() * 2 * Math.PI; }
      x = Math.round(e * Math.cos(a) * (j ? 1 : 0.5)); y = Math.round(e * Math.sin(a)); k = x + ',' + y + j;
      if ((j && x < 1) || (!x && !y) || vus[k]) continue;
      vus[k] = 1; a = Math.pow(x * x + y * y, j ? -0.75 : -0.5);
      WV.set([x, y, a, 65536 + Math.floor(alea() * 256)], i * 4);
      if (j) { sd[0] += a * a * (x * x + y * y) / 4; sd[1] += a * a / 2; } else sd[2] += a * a / 2;
      i++;
    }
    for (i = 0; i < 3; i++) NRM[i] = 0.5 / ((i ? 2.6 : 3) * Math.sqrt(sd[i]));

    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, tex); gl.texStorage2D(gl.TEXTURE_2D, 9, gl.RGBA8, N, N);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.bindTexture(gl.TEXTURE_2D, null);
    // ruban : 5 colonnes par point (bords, ±0,45 L, axe), pour que l'axe et les coques suivent la route sans se tordre
    for (i = 0, k = 0; i < PTS - 1; i++) for (j = 0; j < 4; j++, k += 6) { a = i * 5 + j; ix.set([a, a + 1, a + 5, a + 1, a + 6, a + 5], k); }
    gl.bindVertexArray(vaoS); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, S.byteLength, gl.DYNAMIC_DRAW);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibuf); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, ix, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 24, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 24, 8);
    gl.bindVertexArray(null); gl.bindBuffer(gl.ARRAY_BUFFER, null);

    function cible(t) { gl.framebufferTexture2D(gl.DRAW_FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0); }
    // hors de dessiner : une fermeture dans dessiner y ferait allouer chaque nombre écrit, à chaque image
    function tampon(w, h) {
      var t = gl.createTexture(), i;
      gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, w, h);
      for (i = 0; i < 3; i++) gl.texParameteri(gl.TEXTURE_2D, [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T][i], i ? gl.CLAMP_TO_EDGE : gl.LINEAR);
      return t;
    }
    // repère i : cap a, période p (m), pas (périodes/s) ; le décalage est réduit ici, en doubles
    function repere(i, a, p, pas, t, X, Y) {
      var x = Math.sin(a) / p, y = Math.cos(a) / p, u = x * X + y * Y - pas * t, v = y * X - x * Y;
      O[i * 4] = x; O[i * 4 + 1] = y; O[i * 4 + 2] = u - Math.floor(u); O[i * 4 + 3] = v - Math.floor(v);
    }
    function relais(W, z) { var x = Math.cos((z - Math.floor(z)) * Math.PI / 2), y; x *= x; y = Math.sqrt(x * x + (1 - x) * (1 - x)); W[0] = x / y; W[1] = (1 - x) / y; }

    // ruban de l'étrave à la trace, prolongé tout droit si elle est courte, lissé ; large comme le V, moins que le virage
    function ruban(c, L, bw) {
      var b = c.bateau, n = Math.min(c.sillageN | 0, PTS - 2), z = c.sillage, m, i, j, k, l, x, y, d, tx = Math.sin(b.cap * RAD), ty = Math.cos(b.cap * RAD);
      if (!n) return 0;
      XY[0] = b.x + tx * L * 0.5; XY[1] = b.y + ty * L * 0.5; XY[2] = SA[0] = 0;
      for (m = 1; m <= n && SA[m - 1] < SMAX; m++) {
        j = m * 3; XY[j] = z[j - 3]; XY[j + 1] = z[j - 2]; XY[j + 2] = z[j - 1];
        x = XY[j] - XY[j - 3]; y = XY[j + 1] - XY[j - 2]; SA[m] = SA[m - 1] + Math.sqrt(x * x + y * y) / L;
      }
      if (SA[m - 1] < SMAX) {
        j = m * 3; i = j - 3; x = XY[i] - XY[i - 3]; y = XY[i + 1] - XY[i - 2]; l = Math.sqrt(x * x + y * y);
        if (l < 1e-6 * L) { x = -tx; y = -ty; l = 1; }
        d = (SMAX - SA[m - 1]) * L; XY[j] = XY[i] + x / l * d; XY[j + 1] = XY[i + 1] + y / l * d;
        x = c.vitesseMonde[0]; y = c.vitesseMonde[1]; XY[j + 2] = XY[i + 2] + d / Math.max(Math.sqrt(x * x + y * y), 1e-3); SA[m++] = SMAX;
      }
      // deux passes 1-2-1 : pas de coude là où les traînées se rejoignent
      for (k = 0; k < 2; k++) for (i = 1, x = XY[0], y = XY[1]; i < m - 1; i++) {
        j = i * 3; l = XY[j]; d = XY[j + 1]; XY[j] = (x + 2 * l + XY[j + 3]) / 4; XY[j + 1] = (y + 2 * d + XY[j + 4]) / 4; x = l; y = d;
      }
      for (i = 0; i < m; i++) {
        j = i * 3; DL[i] = Math.min(bw + 0.3 + 0.454 * SA[i], 2);
        if (i && i < m - 1) {   // sinus de l'angle du virage, puis rayon
          l = (SA[i] - SA[i - 1]) * L; y = (SA[i + 1] - SA[i]) * L;
          x = Math.abs((XY[j] - XY[j - 3]) * (XY[j + 4] - XY[j + 1]) - (XY[j + 1] - XY[j - 2]) * (XY[j + 3] - XY[j])) / (l * y + 1e-9);
          if (x > 1e-4) DL[i] = Math.min(DL[i], 0.4 * (l + y) / L / x);
        }
      }
      for (i = 0; i < m; i++) {
        j = Math.max(i * 3 - 3, 0); k = Math.min(i * 3 + 3, m * 3 - 3); x = XY[j] - XY[k]; y = XY[j + 1] - XY[k + 1]; l = Math.sqrt(x * x + y * y);
        if (l > 1e-6 * L) { tx = x / l; ty = y / l; }
        for (k = 0; k < 5; k++) {
          l = Math.max(-DL[i], Math.min(DL[i], COL[k])); d = (i * 5 + k) * 6; j = i * 3;
          S[d] = XY[j] - ty * l * L; S[d + 1] = XY[j + 1] + tx * l * L; S[d + 2] = SA[i]; S[d + 3] = l; S[d + 4] = XY[j + 2]; S[d + 5] = l / DL[i];
        }
      }
      return m;
    }

    function communs(u, c, w, h) {
      gl.useProgram(u.p); gl.uniform4fv(u.uB, B); gl.uniform4fv(u.uB2, B2); gl.uniform3fv(u.uCam, c.camera);
      gl.uniform3fv(u.uCiel, CIEL); gl.uniform3fv(u.uEcu, ECU); gl.uniform3fv(u.uOmb, OMB);
      gl.uniform3fv(u.uBr, c.brouillard || ZERO3); gl.uniform2f(u.uEcr, 1 / w, 1 / h); gl.uniform1i(u.uFd, 1);
    }

    return {
      dessiner: function (c) {
        if (c.passe !== 'mer') return;
        var so = c.soleil, nuit = so.nuit, b = c.bateau, L = b.longueur * b.echelle, mpp = c.mpp, X = c.origine[0], Y = c.origine[1], t = c.temps;
        var f = c.vent.force, av = (c.vent.dir + 180) * RAD, calme = 1 - 0.25 * nuit, br = c.brume, cata = b.type === 'cata', i, k, x, y, z, e, a;
        var Q = c.qualite >= 0.75 ? 2 : c.qualite >= 0.25 ? 1 : 0, dens = Math.min(c.dpr || 1, Q > 1 ? 1 : Q ? 0.8 : 0.6), pas = c.pas || 1 / 60;
        // liaison de l'appelant, rétablie après le tampon (cache du client, sans lecture du GPU) ; son viewport est c.taille
        var lie = gl.getParameter(gl.DRAW_FRAMEBUFFER_BINDING), vw = c.taille[0], vh = c.taille[1];
        // l'astre reflété : le vrai soleil, puis la lune (module ciel), éteint au passage de l'un à l'autre
        var A = so.vrai ? (nuit > 0.5 ? so.lune : so.vrai) : so.dir, jour = lisse(-0.03, 0.02, A[2]) * (so.vrai ? lisse(0.1, 0.4, Math.abs(nuit - 0.5)) : 1);
        gl.disable(gl.DEPTH_TEST); gl.depthMask(false); gl.disable(gl.CULL_FACE); gl.disable(gl.STENCIL_TEST); gl.disable(gl.SCISSOR_TEST);
        gl.colorMask(true, true, true, true); gl.blendEquation(gl.FUNC_ADD); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.disable(gl.BLEND);
        gl.activeTexture(gl.TEXTURE0); gl.bindVertexArray(vao); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, fb);
        if (!pret) {   // la texture, rendue une fois sur le GPU
          cible(tex); gl.viewport(0, 0, N, N); gl.useProgram(gen.p); gl.uniform4fv(gen.uW, WV); gl.uniform3fv(gen.uN, NRM);
          gl.drawArrays(gl.TRIANGLES, 0, 3); gl.bindTexture(gl.TEXTURE_2D, tex); gl.generateMipmap(gl.TEXTURE_2D); gl.deleteProgram(gen.p); pret = true;
        }
        // le tampon : un pixel par pixel CSS (0,8 puis 0,6 aux qualités basses), refait si la taille change
        // 2,4 Mpx au plus : un plafond de coût pour les très grands écrans (la recopie bilinéaire d'un voile aussi doux n'y perd rien)
        x = vw * vh * dens * dens / ((c.dpr || 1) * (c.dpr || 1)); if (x > 2.4e6) dens *= Math.sqrt(2.4e6 / x);
        x = Math.max(1, Math.round(vw * dens / (c.dpr || 1))); y = Math.max(1, Math.round(vh * dens / (c.dpr || 1)));
        if (x !== lw || y !== lh) {   // le tampon de la mer et la recopie de la carte, à la même taille
          lw = x; lh = y; gl.deleteTexture(bas); gl.deleteTexture(fond); bas = tampon(x, y); fond = tampon(x, y);
          gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, fbF); cible(fond); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, fb); cible(bas);
        }
        // la carte déjà peinte, réduite au tampon : la mer y lit la terre (rien à peindre) et les hauts-fonds (moins de détail)
        x = gl.getParameter(gl.READ_FRAMEBUFFER_BINDING);
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER, lie); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, fbF);
        gl.blitFramebuffer(0, 0, vw, vh, 0, 0, lw, lh, gl.COLOR_BUFFER_BIT, gl.LINEAR);
        gl.bindFramebuffer(gl.READ_FRAMEBUFFER, x); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, fb);
        gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, fond); gl.activeTexture(gl.TEXTURE0);
        gl.viewport(0, 0, lw, lh); gl.bindTexture(gl.TEXTURE_2D, tex);

        // houle : octaves de 2·1,93^k m, chacune tournée ; au centre, les rangs 3 et 4 (onde de 44 px) ; moutons et éclats sur
        // leurs grilles, densités relayées
        z = Math.log(18 * 44 * mpp) / Math.log(RO); k = Math.floor(z);
        for (i = 0; i < 8; i++) { x = k - 3 + i; repere(i, av + 0.14 * Math.sin(x * 2.4), 2 * Math.pow(RO, x), 0.015, t, X, Y); }
        houle[0] = z - k + 3 - PENTE * Math.log2(mpp / dens); houle[1] = PENTE; houle[2] = 0.7 * lisse(4, 22, f) * calme;
        // soleil bas : moins de relief (sinon chaque facette s'allume, un papier froissé)
        houle[3] = (0.16 + 0.012 * f) * calme * (1 - 0.45 * (1 - lisse(4, 20, so.elevation)) * (1 - nuit));
        x = Math.cos((z - k) * Math.PI / 2); mouton[2] = x * x; mouton[3] = 1 - x * x; mouton[0] = 0.45 * lisse(10, 26, f) * (1 - 0.6 * nuit); mouton[1] = t;
        // trains de houle : longueurs d'onde fixes dans le monde (0,4, 0,52 et 0,33 pion du zoom 10,2), caps du vent, +17°, −24° ;
        // phases réduites en doubles ; éteints s'ils défilaient de plus d'un cinquième d'onde par image (stroboscope)
        for (i = 0; i < 3; i++) {
          e = TRAINS[i]; a = av + e[1] * RAD; x = 2 * Math.PI / e[0]; y = Math.cos(a) * x; x *= Math.sin(a);
          z = x * X + y * Y - 2 * Math.PI * e[2] * t; TR[i * 4] = x; TR[i * 4 + 1] = y; TR[i * 4 + 2] = z - 2 * Math.PI * Math.floor(z / (2 * Math.PI));
          z = Math.abs(x * c.vitesseMonde[0] + y * c.vitesseMonde[1]) * pas / (2 * Math.PI);
          TR[i * 4 + 3] = e[3] * lisse(3, 14, f) * calme * (1 - lisse(0.2, 0.4, z));
        }
        // risées : nettes par vent faible, noyées par vent fort ; par calme, des plaques lisses et claires
        z = Math.log2(mpp * 3.6); k = Math.floor(z); relais(risee, z);
        repere(8, av, N * Math.pow(2, k), 0.01, t, X, Y); repere(9, av, N * Math.pow(2, k + 1), 0.01, t, X, Y);
        risee[2] = lisse(2, 6, f) * (1 - 0.75 * lisse(8, 24, f)); risee[3] = 1 - lisse(1, 5, f);
        // reflet plus large la nuit (chemin de lune) ; éclats argentés moins denses
        // soleil bas : chemin de scintillement plus large (il se voit même un peu hors de l'axe de la caméra)
        z = lisse(15, 3, so.elevation) * (1 - nuit);
        reflet[0] = (0.004 + 0.0018 * f) * (1 + 3 * nuit + 2 * z); reflet[1] = 0.9 * jour * (1 + nuit + 0.5 * z); reflet[2] = 0.45 * lisse(0.1, 0.4, A[2]);
        reflet[3] = 1.4 * jour * (1 - 0.5 * nuit);
        divers[0] = c.vitesseMonde[0] * pas; divers[1] = c.vitesseMonde[1] * pas; divers[2] = 0.05 * lisse(16, 30, f); divers[3] = Q;
        taille[0] = 0.7 + 0.6 * lisse(12, 28, f); taille[1] = dens; taille[2] = Q ? 1 : 1.5; taille[3] = 0.9 + 0.3 * nuit;
        // couleurs « carte de jour », que le voile du ciel (c.soleil.gain) étalonne ensuite ; sans voile, éclairées comme le fond.
        // La nuit, l'écume vire à l'argent bleuté.
        // À l'heure dorée (soleil sous 16°), le ciel reflété garde sa teinte chaude et l'horizon se reflète au loin
        z = lisse(16, 2, so.elevation) * (1 - nuit);
        for (i = 0; i < 3; i++) T[i] = so.ciel.horizon[i] * 0.65 + so.ciel.zenith[i] * 0.35;
        teinte(T, CIEL, (0.3 + 0.5 * nuit) * (1 - 0.8 * z)); teinte(so.disque || so.couleur, ECL, lisse(0.3, 0.7, nuit));
        for (i = 0; i < 3; i++) {
          x = so.gain ? 1 : (so.ambiante[i] + so.couleur[i] * 0.75) * (1 - 0.6 * nuit) + NUIT[i] * 0.6 * nuit;
          CIEL[i] *= ((0.6 + 0.1 * i) * (1 - z) + 0.75 * z) * x; ECU[i] = (ECUME[i] + (ECUME_NUIT[i] - ECUME[i]) * nuit) * x; ECL[i] *= x; OMB[i] = OMBRE[i] * x;
          HOR[i] = (so.ciel.horizon[i] * 0.55 * z + LUNE[i] * 0.5 * nuit) * x;   // le soir, l'horizon doré ; la nuit, une lueur du côté de la lune
        }
        // brume : la mienne, selon la distance à l'œil ; celle de MapLibre si la scène la donne (c.brume)
        x = c.camera[0]; y = c.camera[1]; z = c.camera[2]; B[0] = 1 / (4 * Math.sqrt(x * x + y * y + z * z));
        bat[0] = b.x; bat[1] = b.y; bat[2] = 1 / L; x -= b.x; y -= b.y; bat[3] = 1 / Math.sqrt(x * x + y * y + z * z);
        x = br ? br[0] : 1; y = br ? br[1] : 2; B[1] = y / (y - x); B[2] = x; B[3] = br ? br[2] : 0;
        B2[0] = c.mvp[3]; B2[1] = c.mvp[7]; B2[2] = c.mvp[15]; B2[3] = br ? br[3] * br[4] : 0;

        communs(mer, c, lw, lh); gl.uniform1i(mer.uT, 0); gl.uniform4fv(mer.uO, O); gl.uniform4fv(mer.uTr, TR); gl.uniformMatrix4fv(mer.uInv, false, c.mvpInverse);
        for (i = 0; i < 7; i++) gl.uniform4fv(mer[U4[i]], V4[i]);
        gl.uniform3fv(mer.uSol, A); gl.uniform3fv(mer.uEcl, ECL); gl.uniform3fv(mer.uHor, HOR); gl.drawArrays(gl.TRIANGLES, 0, 3);
        gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, lie); gl.viewport(0, 0, vw, vh); gl.enable(gl.BLEND);
        gl.useProgram(cop.p); gl.bindTexture(gl.TEXTURE_2D, bas); gl.drawArrays(gl.TRIANGLES, 0, 3);

        // demi-largeur d'écume par coque (en L) : cata 0,06 ×2, monocoque 0,075, moteur 0,1 (plus blanche, plus longue)
        z = cata ? 0.06 : b.type === 'moteur' ? 0.1 : 0.075;
        k = ruban(c, L, z + (cata ? 0.21 : 0));
        if (k) {
          communs(sil, c, vw, vh);
          F[0] = cata ? 0.21 : 0; F[1] = z; F[2] = lisse(0.3, 3, b.vitesse); F[3] = b.type === 'moteur' ? 1 : 0;
          x = t * 0.9; G[0] = x - 256 * Math.floor(x / 256); G[1] = 0.9; G[2] = 1 - 0.15 * nuit;
          gl.uniformMatrix4fv(sil.uMvp, false, c.mvp); gl.uniform4fv(sil.uF, F); gl.uniform4fv(sil.uG, G);
          gl.bindVertexArray(vaoS); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, S, 0, k * 30);
          gl.drawElements(gl.TRIANGLES, (k - 1) * 24, gl.UNSIGNED_SHORT, 0);
        }
        gl.bindVertexArray(null); gl.bindBuffer(gl.ARRAY_BUFFER, null); gl.bindTexture(gl.TEXTURE_2D, null);
        gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, null); gl.activeTexture(gl.TEXTURE0);
      },
      liberer: function () {
        if (!pret) gl.deleteProgram(gen.p);
        gl.deleteProgram(mer.p); gl.deleteProgram(sil.p); gl.deleteProgram(cop.p); gl.deleteTexture(tex); gl.deleteTexture(bas); gl.deleteTexture(fond);
        gl.deleteFramebuffer(fb); gl.deleteFramebuffer(fbF); gl.deleteBuffer(buf); gl.deleteBuffer(ibuf); gl.deleteVertexArray(vao); gl.deleteVertexArray(vaoS);
      }
    };
  }

  window.portolea = window.portolea || {};
  window.portolea.cine3d = window.portolea.cine3d || {};
  window.portolea.cine3d.mer = { creer: creer };
})();
