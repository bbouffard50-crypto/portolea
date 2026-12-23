/* Portolea — cinéma 3D : la mer (passe 'mer'), après les couches drapées : elle lit la carte déjà peinte (recopie réduite) et ne
   pose rien sur la terre, moins de détail sur les hauts-fonds. Trois trains de houle orientés par le vent ; risées, moutons en
   comète, traînées d'écume, chemin de l'astre et ses éclats, au pixel CSS dans un tampon recopié en dégradé ; le sillage (écume,
   bras de Kelvin), un ruban à pleine définition. Motifs tenus au monde, tailles tenues à l'écran ; l'image ne dépend que de c. */
(function () {
  'use strict';
  var RAD = Math.PI / 180, N = 256, NV = 96, PTS = 50, RO = 1.93, PENTE = 0.65 / Math.log2(1.93), SMAX = 5, COL = [-9, -0.45, 0, 0.45, 9];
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
// uHoule : x+y·log2(empreinte) = rang d'octave, z clapot, w relief ; uRisee : x, y poids des deux grilles, z force, w seuil ;
// uMouton : x densité, y temps, z taille (px CSS), w traînées ; uReflet : x variance des pentes, y gain, z blanchiment, w éclats ;
// uDivers : xy pas du monde par image (m), z ombre de fond, w qualité 0-2 ; uTaille : x rang des éclats, y densité, z houle, w nuit ;
// uBat : xy bateau, z 1 / longueur à l'écran, w 1 / distance de l'œil au bateau ; uHor : reflet chaud de l'horizon (heure dorée)
uniform vec4 uO[10],uTr[3],uHoule,uRisee,uMouton,uReflet,uDivers,uTaille,uBat;
uniform vec3 uSol,uEcl,uHor;
uniform float uCalme;
uniform sampler2D uT;
vec2 g=vec2(0.);float h=0.;mat2 J;
vec2 rep(int i,vec2 w){vec4 q=uO[i];return vec2(dot(q.xy,w),q.y*w.x-q.x*w.y)+q.zw;}
// un écart dans le repère i (en périodes) → en pixels du tampon : tailles tenues à l'écran, quelle que soit la perspective
vec2 ecran(int i,vec2 d){vec2 q=uO[i].xy;return J*(mat2(q.x,q.y,q.y,-q.x)*d)/dot(q,q);}
// une octave étirée d'un facteur entier a (houle 3,1 : crêtes longues ; clapot 2,3 : étalé) ; ce qui stroboscoperait s'efface
void onde(int i,vec2 w,vec2 a,float s,float p,vec2 d){
 vec4 q=uO[i],t=texture(uT,(rep(i,w)+d)*a)*2.-1.;vec2 u=normalize(q.xy);
 s*=1.-p*smoothstep(.35,.55,length(uDivers.xy)*52.*length(q.xy));
 g+=s*(t.x*u+t.y*a.y/a.x*vec2(u.y,-u.x));h+=s*t.z;
}
// Moutons, un par cellule (40 par période de l'octave) et par vie (2,5 à 4,5 s), nés sur une crête : un croissant blanc en
// travers du vent, cornes au vent, puis l'écume laissée au vent, en dentelle, qui s'allonge et s'efface. La tête claire sous le
// vent, la traîne au vent : sur une image arrêtée, une comète qui dit d'où vient le vent. Tailles en px CSS ; fondu au bord.
float mouton(int i,vec2 w,float dn){
 vec2 c=rep(i,w)*40.,ci=floor(c),e;
 uvec2 h=hache(uvec2(mod(ci,40.))+7u);
 float x=uMouton.y/(2.5+2.*oct(h.x,0))+oct(h.x,1),t=fract(x);
 h=hache(uvec2(h.y,uint(x)));
 if(oct(h.x,0)>=dn)return 0.;
 e=.3+.4*vec2(oct(h.x,1),oct(h.x,2));
 if(textureLod(uT,(ci+e)/40.*vec2(3,1),2.).b<.42)return 0.;
 vec2 px=vec2(length(ecran(i,vec2(.025,0.))),length(ecran(i,vec2(0.,.025))))/uTaille.y,b=smoothstep(0.,.15,c-ci)*smoothstep(1.,.85,c-ci);
 float S=min(uMouton.z*(.7+.6*oct(h.y,0)),.22*px.y),L=S*(.5+2.5*t),u,f;
 e=(c-ci-e)*px;
 u=e.x+.12*e.y*e.y/S;
 // la crête : un trait d'un pixel, vif à la naissance ; l'écume : en amont (x < 0), plus large en s'éloignant
 x=exp(-u*u/(1.2+1.2*exp(-e.y*e.y/(S*S)))-pow(e.y/S,4.))*smoothstep(0.,.05,t)*(1.-smoothstep(.2,.45,t));
 u=-u/L;
 f=smoothstep(-.15,.1,u)*(1.-smoothstep(.4,1.,u))*exp(-pow(e.y/(S*(.8-.3*u)),2.))*smoothstep(.04,.25,t)*(1.-smoothstep(.55,1.,t))
  *(.35+.65*smoothstep(.25,.6,textureLod(uT,c*vec2(.15,.6),max(0.,log2(154./px.y))).b));
 return max(x,.8*f)*b.x*b.y*(1.-smoothstep(.2,.4,length(uDivers.xy)*40.*length(uO[i].xy)));
}
// Éclats du soleil : un par cellule (64 par période) et par vie (0,25 à 0,6 s), tirés selon la densité du chemin p (plus forte
// sur les facettes tournées vers l'astre : ils vont par grappes) ; un point d'un pixel et demi tenu à l'écran (les croix des plus
// vifs faisaient « étoiles », jury du 03/12) ; le scintillement ne dépend que du temps
float eclat(int i,vec2 w,float p){
 vec2 c=rep(i,w)*64.,ci=floor(c),e=c-ci,f;
 uvec2 h=hache(uvec2(mod(ci,64.))+3u);
 float x=uMouton.y/(.25+.35*oct(h.x,0))+oct(h.x,1),t=fract(x),v;
 h=hache(uvec2(h.y,uint(x)));
 v=oct(h.x,0);
 if(v>=p)return 0.;
 f=ecran(i,(e-.3-.4*vec2(oct(h.x,1),oct(h.x,2)))/64.)/uTaille.y;
 x=oct(h.y,0);
 return exp(-dot(f,f)/(.5+.6*x))*pow(sin(3.1416*t),1.5)*smoothstep(0.,.3,p-v)*(.6+.8*x)*(1.-smoothstep(.1,.25,32.*length(uO[i].xy)*length(uDivers.xy)));
}
// Traînées d'écume (vent frais) : des fils clairs dans le lit du vent, un par couloir (64 par période) et par tronçon (8 par
// période), décalés, un peu ondulés, effilés aux deux bouts, en chapelet ; un pixel CSS d'épaisseur ; effacées si les couloirs serrent
float trainee(int i,vec2 w){
 vec2 c=rep(i,w)*vec2(8,64),ci=floor(c),e=c-ci;
 uvec2 h=hache(uvec2(mod(ci,vec2(8,64)))+19u);
 if(oct(h.x,0)>=uMouton.w)return 0.;
 float d=smoothstep(.35,.75,textureLod(uT,c*vec2(.25,.03125),1.).b);
 float py=length(ecran(i,vec2(0.,.015625)))/uTaille.y,y=(e.y-.3-.4*oct(h.x,1)+.1*sin(6.2832*(e.x*(.5+oct(h.x,2))+oct(h.x,3))))*py,
  a=.45*oct(h.y,0),b=a+.3+.25*oct(h.y,1);
 return exp(-y*y*.5)*d*smoothstep(a,a+.15,e.x)*(1.-smoothstep(b-.15,b,e.x))*(.45+.55*oct(h.y,2))*smoothstep(3.,6.,py)
  *(1.-smoothstep(.2,.4,length(uDivers.xy)*64.*length(uO[i].xy)));
}
const float ES=1.0542;   // 1 / log2(1,93) : un rang d'octave par facteur 1,93 de l'empreinte
void main(){
 vec3 p=vA.xyz/vA.w,d=vB.xyz/vB.w-p;
 vec2 w=p.xy-d.xy*(p.z/d.z),dx=dFdx(w),dy=dFdy(w),W,fx=vec2(length(dx),length(dy));
 float fp=max(fx.x,fx.y),cl=clair(w);
 J=inverse(mat2(dx,dy));
 o=vec4(0.);
 if(d.z>=0.||cl<.004)return;
 vec2 fd=fond(w);
 if(fd.x<.004)return;
 vec3 V=normalize(uCam-vec3(w,0.));
 // le détail se tient autour du bateau : au-delà de deux longueurs, et dans le lointain, la mer redevient la carte ; sur les
 // hauts-fonds, il tombe au tiers
 float det=(.1+.9*(1.-smoothstep(1.,2.4,length(w-uBat.xy)*uBat.z))*(1.-smoothstep(1.4,2.8,length(vec3(w,0.)-uCam)*uBat.w)))*(1.-.7*fd.y);
 int Q=int(uDivers.w);
 // vue verticale : houle plus longue, moins de relief ni d'ombrage de biais (sinon, du métal martelé)
 float vt=smoothstep(.8,.97,V.z),l=clamp(uHoule.x+uHoule.y*log2(fp)+.3*vt,2.,6.99),f=fract(l),
  n8=texture(uT,rep(8,w)*vec2(2,6)).a,n9=texture(uT,rep(9,w)*vec2(2,6)).a,nf=Q>0?texture(uT,rep(8,w)*vec2(7,16)+.37).a-.5:0.;
 int k=int(l);
 W=vec2(cos(f*1.5708),sin(f*1.5708));W*=W;W/=length(W);
 // risées : un bruit large étiré dans le lit du vent (trois pour un), bord rompu par une octave fine ; il avance
 // sous le vent ; des plaques à bord doux, plus nombreuses quand le vent forcit (seuil), où le clapot se creuse
 float r=.5+uRisee.x*(n8-.5)+uRisee.y*(n9-.5)+.22*nf,ra=smoothstep(uRisee.w-.14,uRisee.w+.04,r),rv;
 r=smoothstep(uRisee.w,uRisee.w+.14,r)*uRisee.z;rv=r*(1.-.6*vt)*(1.-.7*fd.y);
 // crêtes déformées par un bruit large : plus de rangées régulières (velours côtelé)
 vec2 dw=vec2(n8-.5,n9-.5)*.15;
 onde(k,w,vec2(3,1),.4*W.x*uTaille.z*det,.6,dw);onde(k+1,w,vec2(3,1),.4*W.y*uTaille.z*det,.6,dw);
 // trois trains de houle orientés par le vent (crêtes en travers), d'un tiers à la moitié du pion ; la texture n'est plus qu'un
 // bruit fin dessous
 for(int i=0;i<3;i++){vec4 q=uTr[i];float a=dot(q.xy,w)+q.z;g+=q.w*det*normalize(q.xy)*cos(a);h+=.5*q.w*det*sin(a);}
 float hh=h,x=uHoule.z*(1.-.5*vt)*(det*det+.5*r),gr;vec2 g0=g;
 // clapot ondulé par la houle (pas de quadrillage) : dans les risées, au loin aussi (les vaguelettes qui les font sombres)
 if(Q>0){vec2 dh=vec2(h,g.x)*.012;onde(k-2,w,vec2(2,3),W.x*x,1.,dh);onde(k-1,w,vec2(2,3),W.y*x,1.,dh);}
 gr=clamp((Q>0?h-hh:hh)*5.,-1.,1.);
 float c;
 x=uHoule.w*(1.-.4*vt);g*=x;g0*=x;
 // versant vu de face et creux vers le bleu du large ; versant fuyant, versant à l'astre et crête vers le ciel (crêtes à demi)
 c=(dot(g,V.xy)*.7-dot(g,uSol.xy)*.6)*(1.-.7*vt)+uHoule.w*(smoothstep(0.,.9,hh)-.25)*.15*det;
 // reflet : pentes gaussiennes (Cox et Munk). Le chemin, doux et compressé (pas d'aplat blanc), sur la houle seule : le clapot
 // des risées ne l'éclaircit pas ; les éclats par-dessus, au cœur du chemin, en grappes (crêtes, abords des risées)
 vec3 H=normalize(uSol+V);vec2 e=H.xy/H.z,e1=e+g;e+=g0;
 float F=pow(1.-dot(H,V),5.),pg=exp(-dot(e,e)/uReflet.x),ref=pg*(.45+.55*F)*uReflet.y,sc=0.,m=0.,
  vis=smoothstep(.5,.9,cl)*(1.-.7*fd.y),pe=exp(-2.*dot(e1,e1)/(uReflet.x*(1.+.8*r)))*uReflet.w*(1.-.6*vt)*vis*(.4+.6*ra)*(.5+.5*smoothstep(-.3,.3,hh))*min(1.,.3+3.*F);
 // sur les hauts-fonds clairs, le reflet blanchissait l'eau turquoise autour du bateau (un projecteur, jury du 03/12)
 ref=uTaille.w*(1.-exp(-1.1*ref/uTaille.w))*(1.-.55*fd.y);
 if(Q>0){
  // éclats : la grille dont la cellule fait 7 à 13 px CSS, choisie au pixel (taille constante à l'écran), relayée en fondu ;
  // rien à l'horizon (grille la plus fine dépassée)
  x=uTaille.x+ES*log2(fp);int j=clamp(int(x),0,6);pe*=1.-smoothstep(6.3,6.9,x);x=fract(x);vec2 Z=vec2(cos(x*1.5708),sin(x*1.5708));Z*=Z;
  if(pe>.02)sc=Q>1?Z.x*eclat(j,w,pe)+Z.y*eclat(j+1,w,pe):eclat(Z.x>Z.y?j:j+1,w,pe);
  // traînées d'écume dans le lit du vent
  if(uMouton.w>0.)m=.35*(Q>1?uRisee.x*uRisee.x*trainee(8,w)+uRisee.y*uRisee.y*trainee(9,w):trainee(uRisee.x>uRisee.y?8:9,w));
 }
 // moutons sur les octaves de la houle (plus petits au loin), une seule grille aux qualités basses : ils disent le vent
 vec2 Y=W*W;
 if(uMouton.x>0.)m=max(m,(.55+.45*det)*min(Q>1?Y.x*mouton(k,w,uMouton.x*(.6+.8*r))+Y.y*mouton(k+1,w,uMouton.x*(.6+.8*r)):mouton(Y.x>Y.y?k:k+1,w,uMouton.x*(.6+.8*r)),1.));
 m*=vis;
 // risées : un voile léger, plus sombre sur les vaguelettes (jamais un aplat) ; par calme, des plaques lisses et claires
 float a=(clamp(-c,0.,.3)+uDivers.z+.17*rv*(1.-uCalme)*(.55+.45*gr))*cl*cl;
 o=(vec4(uCiel*(max(c,0.)*(1.-.85*rv*(1.-uCalme))+.12*rv*uCalme)*cl+mix(uEcl,uEcu,uReflet.z)*ref*sqrt(cl)+mix(uEcl,vec3(1),.5)*sc*vis*2.4+uOmb*a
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
  // uF : x coques (±L), y demi-largeur d'une coque, z force (vitesse), w moteur ; uG : x, y instant de passage (phase, pas par
  // seconde), z alpha, w longueur de l'écume (L). Derrière les coques, une écume blanche bouillonnante, large dès le tableau
  // arrière, tenue à l'eau (instant de passage), qui s'émiette et s'efface en 3 à 5 longueurs sur un lait turquoise ; les bras
  // de Kelvin (19,5°), discrets : des crêtes obliques, fixes par rapport au bateau ; la moustache d'étrave.
  var FS_S = COMMUN + `in vec4 v;in vec2 vW;
uniform vec4 uF,uG;
// bruit de valeur, grille hachée de période 256 : aucune répétition le long du sillage
float vb(vec2 p){
 vec2 i=floor(p),f=p-i;uvec2 h=uvec2(ivec2(i)&255),u=uvec2(1,0),m=uvec2(255);f*=f*(3.-2.*f);
 return mix(mix(oct(hache(h).x,0),oct(hache((h+u)&m).x,0),f.x),mix(oct(hache((h+u.yx)&m).x,0),oct(hache((h+1u)&m).x,0),f.x),f.y);
}
void main(){
 float s=v.x,a=abs(v.y),aa=fwidth(v.y),Lf=uG.w,sp=s-.95,sq=sqrt(max(sp,0.)),
  hc=uF.x*(1.-smoothstep(.2,1.8,sp)),wT=uF.y+.05+.09*sq+.03*max(sp,0.)+.75*(uF.x-hc),
  A=uF.x+uF.y+.354*s,wa=max(.018+.022*s,1.2*aa),dA=(a-A)/wa;
 if(abs(a-hc)>1.6*wT+2.*aa+.04&&abs(dA)>4.&&s>.6)discard;   // ni écume ni bras : rien à calculer ni à écrire
 // l'écume : bruit fractal tenu à l'eau (instant de passage × travers, multiples entiers : la phase reboucle sans couture), tordu
 // par lui-même (bouillons), bord déchiqueté ; presque pleine au tableau arrière, en marbrures puis en îlots, effacée sur Lf
 vec2 p=vec2(uG.x-v.z*uG.y,v.y*5.),q=p+.7*vec2(vb(p+vec2(17,3)),vb(p+vec2(5,29)));
 float n=.55*vb(q)+.3*vb(q*vec2(2,2.1)+vec2(37,11))+.15*vb(q*vec2(4,4.3)+vec2(13,71)),
  d=(abs(a-hc)-.5*aa)/wT+.45*(n-.5),fin=1.-smoothstep(.4*Lf,Lf,sp),
  pr=(1.-smoothstep(.45,1.1,d))*smoothstep(-.06,.05,sp)*fin*(1.-smoothstep(12.,24.,v.z)),
  th=mix(.36,.66,smoothstep(0.,Lf,sp))-.1*uF.w,cv=smoothstep(th-.12,th+.12,n),
  fo=pr*mix(1.,cv,smoothstep(0.,.45,sp))*(.9-.4*smoothstep(.2*Lf,Lf,sp)),
  lait=exp(-pow((a-hc)/(1.25*wT+.03),2.))*smoothstep(-.05,.4,sp)*(1.-smoothstep(.5*Lf,1.3*Lf,sp)),
 // bras de Kelvin : crêtes obliques (55° de la route), plus pâles en s'éloignant ; un creux sombre au dehors
  cr=.3+.7*pow(.5+.5*cos(6.2832*(4.5*s-4.2*(a-A))),2.),
  bv=exp(-dA*dA)*cr*exp(-.5*s)*smoothstep(0.,.15,s)*(1.-smoothstep(10.,20.,v.z)),
  tr=exp(-(dA-1.7)*(dA-1.7))*exp(-.6*s)*smoothstep(0.,.3,s)*.16,
  dM=(abs(a-uF.x)-.6*uF.y-.5*s)/max(.025+.04*s,aa),mo=exp(-dM*dM-s/.3)*smoothstep(0.,.04,s),
  ec=max(max(fo,.5*bv),.8*smoothstep(.15,.45,mo-.7*(1.-n))*(.55+.45*n))*uG.z;
 tr*=1.-ec;lait*=.18*(1.-ec);
 o=vec4(uEcu*vec3(.6,.88,.9)*lait+uOmb*tr+uEcu*ec*mix(vec3(.72,.9,.95),vec3(1),max(cv*pr,bv)),tr+ec+.3*lait)
  *uF.z*(1.-smoothstep(.8,1.,abs(v.w)))*clair(vW)*fond(vW).x;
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
    var mer = programme(gl, VS, FS, com + 'uT uO uTr uInv uSol uEcl uHor uCalme ' + U4.join(' ')), sil = programme(gl, VS_S, FS_S, com + 'uMvp uF uG');
    var gen = programme(gl, VS, FS_T, 'uW uN'), cop = programme(gl, VS_C, FS_C, '');
    var tex = gl.createTexture(), bas = null, fb = gl.createFramebuffer(), vao = gl.createVertexArray(), vaoS = gl.createVertexArray();
    var buf = gl.createBuffer(), ibuf = gl.createBuffer(), O = f32(40), TR = f32(12), F = f32(4), G = f32(4), B = f32(4), B2 = f32(4);
    var houle = f32(4), risee = f32(4), mouton = f32(4), reflet = f32(4), divers = f32(4), taille = f32(4), bat = f32(4), V4 = [houle, risee, mouton, reflet, divers, taille, bat];
    var CIEL = f32(3), ECL = f32(3), ECU = f32(3), OMB = f32(3), HOR = f32(3), T = [0, 0, 0], S = f32(PTS * 30), XY = f32(PTS * 3), SA = f32(PTS), DL = f32(PTS);
    var ix = new Uint16Array(PTS * 24), WV = f32(NV * 4), NRM = f32(3), sd = [0, 0, 0], vus = {}, g = 20261127, i, j, k, e, a, x, y;
    function alea() { g = (Math.imul(g, 1664525) + 1013904223) >>> 0; return g / 4294967296; }

    // houle : |k| 11 à 26 par tuile, écart type 11° (des trains orientés), hauteur en k^-1,5 ; bruit : |k| 2 à 24, en 1/k, isotrope
    for (i = 0; i < NV;) {
      j = i < NV / 2;
      if (j) { e = 11 * Math.pow(2.4, alea()); a = (alea() + alea() + alea() - 1.5) * 0.4; } else { e = 2 * Math.pow(12, alea()); a = alea() * 2 * Math.PI; }
      x = Math.round(e * Math.cos(a)); y = Math.round(e * Math.sin(a)); k = x + ',' + y + j;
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
        var f = c.vent.force, av = (c.vent.dir + 180) * RAD, calme = 1 - 0.25 * nuit, br = c.brume, cata = b.type === 'cata', calmeR, i, k, x, y, z, e, a;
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

        // houle : octaves de 2·1,93^k m, chacune tournée ; au centre, les rangs 3 et 4 (onde de 44 px). Moutons et éclats sur ces
        // octaves, choisies au pixel ; éclats : cellules de 13 px CSS (64 par période), au rang taille[0] + log2(empreinte) / log2(1,93)
        z = Math.log(18 * 44 * mpp) / Math.log(RO); k = Math.floor(z);
        for (i = 0; i < 8; i++) { x = k - 3 + i; repere(i, av + 0.14 * Math.sin(x * 2.4), 2 * Math.pow(RO, x), 0.015, t, X, Y); }
        houle[0] = z - k + 3 - PENTE * Math.log2(mpp / dens); houle[1] = PENTE; houle[2] = 0.7 * lisse(4, 22, f) * calme;
        // soleil bas : moins de relief (sinon chaque facette s'allume, un papier froissé)
        houle[3] = (0.16 + 0.012 * f) * calme * (1 - 0.45 * (1 - lisse(4, 20, so.elevation)) * (1 - nuit));
        taille[0] = Math.log(13 * dens * 32) / Math.log(RO) - k + 3;
        // moutons : quelques-uns à 8 nœuds, nombreux à 16, partout à 25, plus grands quand il forcit ; traînées d'écume dans le lit
        // du vent à partir de 13 nœuds. Vue de loin (zoom 9), moitié moins et plus petits : sinon, de la poussière
        x = Math.min(1, Math.max(0, (f - 6) / 22)); y = 1 - 0.5 * lisse(70, 200, mpp);
        mouton[0] = Math.min(1, 1.1 * Math.pow(x, 1.2)) * (1 - 0.6 * nuit) * y; mouton[1] = t; mouton[2] = (2.6 + 2.4 * lisse(10, 28, f)) * (0.6 + 0.4 * y);
        mouton[3] = 0.55 * lisse(13, 28, f) * (1 - 0.5 * nuit) * y;
        // trains de houle : longueurs d'onde fixes dans le monde (0,4, 0,52 et 0,33 pion du zoom 10,2), caps du vent, +17°, −24° ;
        // phases réduites en doubles ; éteints s'ils défilaient de plus d'un cinquième d'onde par image (stroboscope)
        for (i = 0; i < 3; i++) {
          e = TRAINS[i]; a = av + e[1] * RAD; x = 2 * Math.PI / e[0]; y = Math.cos(a) * x; x *= Math.sin(a);
          z = x * X + y * Y - 2 * Math.PI * e[2] * t; TR[i * 4] = x; TR[i * 4 + 1] = y; TR[i * 4 + 2] = z - 2 * Math.PI * Math.floor(z / (2 * Math.PI));
          z = Math.abs(x * c.vitesseMonde[0] + y * c.vitesseMonde[1]) * pas / (2 * Math.PI);
          TR[i * 4 + 3] = e[3] * lisse(3, 14, f) * calme * (1 - lisse(0.2, 0.4, z));
        }
        // risées et traînées : deux grilles relayées dans le lit du vent, qui avancent sous le vent à la même vitesse ; le seuil baisse
        // quand le vent forcit (plus de risées) ; par calme (sous 6 nœuds), des plaques lisses et claires
        z = Math.log2(mpp * 3.6); k = Math.floor(z); relais(risee, z);
        repere(8, av, N * Math.pow(2, k), 0.024, t, X, Y); repere(9, av, N * Math.pow(2, k + 1), 0.012, t, X, Y);
        risee[2] = lisse(1, 6, f); risee[3] = 0.7 - 0.13 * lisse(6, 25, f); calmeR = 1 - lisse(2, 6, f);
        // le chemin de l'astre : pentes plus étalées par vent fort et soleil bas (chemin long, doré par le disque) ; la nuit, un
        // reflet de lune très léger, sans éclats
        z = lisse(15, 3, so.elevation) * (1 - nuit);
        reflet[0] = (0.004 + 0.0018 * f) * (1 + 2 * nuit + 2 * z); reflet[1] = 0.8 * jour * (1 + 0.3 * z) * (1 - 0.6 * nuit); reflet[2] = 0.45 * lisse(0.1, 0.4, A[2]);
        reflet[3] = 3.5 * jour * (1 - nuit);
        divers[0] = c.vitesseMonde[0] * pas; divers[1] = c.vitesseMonde[1] * pas; divers[2] = 0.05 * lisse(16, 30, f); divers[3] = Q;
        taille[1] = dens; taille[2] = Q ? 1 : 1.5; taille[3] = 0.9 + 0.3 * nuit;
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
        gl.uniform3fv(mer.uSol, A); gl.uniform3fv(mer.uEcl, ECL); gl.uniform1f(mer.uCalme, calmeR); gl.uniform3fv(mer.uHor, HOR); gl.drawArrays(gl.TRIANGLES, 0, 3);
        gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, lie); gl.viewport(0, 0, vw, vh); gl.enable(gl.BLEND);
        gl.useProgram(cop.p); gl.bindTexture(gl.TEXTURE_2D, bas); gl.drawArrays(gl.TRIANGLES, 0, 3);

        // demi-largeur d'écume par coque (en L) : cata 0,06 ×2, monocoque 0,075, moteur 0,1 (plus blanche, plus longue)
        z = cata ? 0.06 : b.type === 'moteur' ? 0.1 : 0.075;
        k = ruban(c, L, z + (cata ? 0.21 : 0));
        if (k) {
          communs(sil, c, vw, vh);
          F[0] = cata ? 0.21 : 0; F[1] = z; F[2] = lisse(0.3, 3, b.vitesse); F[3] = b.type === 'moteur' ? 1 : 0;
          x = t * 3; G[0] = x - 256 * Math.floor(x / 256); G[1] = 3; G[2] = 1 - 0.15 * nuit;
          G[3] = (F[3] ? 4.3 : 3.3) * (0.5 + 0.5 * lisse(1, 7, b.vitesse));   // écume : 3 à 4 longueurs à la voile, 4 à 5 au moteur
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
