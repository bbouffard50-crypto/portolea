"""Points « au large » du cinéma 3D (D086, docs/CINEMA-3D.md) : pour chaque nœud du graphe de navigation (itineraire.json) trop près de la terre DESSINÉE
(couche earth du fond antilles.pmtiles, zoom 7, celle que voit le spectateur), le point d'eau le plus proche, joint par l'eau,
qui en est à DEGAGEMENT km au moins ; à défaut, le plus dégagé des environs. Le pion 3D fait ≈ 7 km de long au zoom 10,2 : posé
sur le nœud réel d'un port, il serait sur la terre.

Sortie (JSON, déterministe) : {"v": 1, "nn": nombre de nœuds, "degagement": km, "n": [écart de rang, Δlon, Δlat (1e-4 °), dégagement
(0,1 km), …] pour les seuls nœuds déplacés, "a": [[rang a, rang b, Δlon, Δlat, dégagement, …], …] les points de passage des arêtes
qui touchent ou frôlent la terre, chacun en écart au point d'avant (le nœud a pour le premier). La page (MODE-D-EMPLOI § 5) remplace chaque nœud de la trace par son point au large et règle le pion sur le
dégagement. Bibliothèque standard et Pillow seulement.

Le build (site/build.py, itineraire_large) appelle calculer() quand le graphe change et garde le résultat dans
site/contenu/itineraire-large.json.
  python3 etl/points_au_large.py dist/assets/itineraire.json site/assets/carte/antilles.pmtiles sortie.json
  python3 etl/points_au_large.py --points "lon,lat;lon,lat" site/assets/carte/antilles.pmtiles   # quelques points (essais)
"""
import gzip, heapq, json, math, multiprocessing, os, struct, sys
from PIL import Image, ImageDraw, ImageFilter

DEGAGEMENT = 5.0   # km du centre du pion à la terre : demi-pion (3,5 km au zoom 10,2) + une bande d'eau de 15 px
Z = 9              # trame : pixels du zoom 9 (≈ 295 m à 15° N)
FENETRE = 64       # demi-côté de la fenêtre de recherche, en pixels (≈ 19 km)
PRES = 10          # une arête qui passe à moins de ≈ 3 km de la terre est détournée


def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 0x7F) << s; s += 7
        if c < 0x80: return r, i


def hilbert(z, d):   # rang de Hilbert → x, y
    x = y = 0; s = 1; n = 1 << z
    while s < n:
        rx = 1 & (d // 2); ry = 1 & (d ^ rx)
        if ry == 0:
            if rx == 1: x, y = s - 1 - x, s - 1 - y
            x, y = y, x
        x += s * rx; y += s * ry; d //= 4; s *= 2
    return x, y


def tuiles(chemin, zoom):
    f = open(chemin, 'rb'); h = f.read(127)
    if h[:7] != b'PMTiles' or h[7] != 3: raise ValueError('PMTiles v3 attendu')
    root_off, root_len, _, _, leaf_off, _, data_off = struct.unpack('<7Q', h[8:64])
    comp = h[97]
    def dez(b): return gzip.decompress(b) if comp == 2 else b
    def lire(o, n): f.seek(o); return f.read(n)
    def repertoire(o, n):
        b = dez(lire(o, n)); k, i = varint(b, 0); ids, runs, lens, offs = [], [], [], []
        t = 0
        for _ in range(k): v, i = varint(b, i); t += v; ids.append(t)
        for _ in range(k): v, i = varint(b, i); runs.append(v)
        for _ in range(k): v, i = varint(b, i); lens.append(v)
        for j in range(k):
            v, i = varint(b, i); offs.append(offs[j - 1] + lens[j - 1] if v == 0 and j else v - 1)
        return list(zip(ids, runs, lens, offs))
    base = sum(4 ** q for q in range(zoom))
    pile = [(root_off, root_len)]
    while pile:
        o, n = pile.pop()
        for tid, run, ln, off in repertoire(o, n):
            if run == 0: pile.append((leaf_off + off, ln)); continue
            for r in range(run):
                d = tid + r - base
                if 0 <= d < 4 ** zoom:
                    x, y = hilbert(zoom, d); yield x, y, dez(lire(data_off + off, ln)) if h[98] == 2 else lire(data_off + off, ln)


def champs(b):   # protobuf : (numéro, type, valeur)
    i = 0
    while i < len(b):
        k, i = varint(b, i); t = k & 7
        if t == 0: v, i = varint(b, i)
        elif t == 2: n, i = varint(b, i); v = b[i:i + n]; i += n
        elif t == 5: v = b[i:i + 4]; i += 4
        elif t == 1: v = b[i:i + 8]; i += 8
        else: raise ValueError('protobuf')
        yield k >> 3, t, v


def anneaux(geom):   # commandes MVT → anneaux (coordonnées de tuile)
    cmds, i = [], 0
    while i < len(geom): v, i = varint(geom, i); cmds.append(v)
    r, a, x, y, j = [], [], 0, 0, 0
    while j < len(cmds):
        c = cmds[j] & 7; n = cmds[j] >> 3; j += 1
        if c == 7: r.append(a); a = []; continue
        for _ in range(n):
            dx = (cmds[j] >> 1) ^ -(cmds[j] & 1); dy = (cmds[j + 1] >> 1) ^ -(cmds[j + 1] & 1); j += 2
            x += dx; y += dy
            if c == 1 and a: r.append(a); a = []
            a.append((x, y))
    return r


def aire(a): return sum(a[k - 1][0] * a[k][1] - a[k][0] * a[k - 1][1] for k in range(len(a))) / 2   # > 0 : extérieur (MVT)


class Terre:
    """La terre dessinée, en trame de pixels du zoom 9 sur l'emprise demandée (lon0, lat0, lon1, lat1)."""
    def __init__(self, fond, emprise):
        n = 256 << Z
        self.x0 = int(self.px(emprise[0], 0)[0]) - FENETRE - 2; self.y0 = int(self.px(0, emprise[3])[1]) - FENETRE - 2
        x1 = int(self.px(emprise[2], 0)[0]) + FENETRE + 2; y1 = int(self.px(0, emprise[1])[1]) + FENETRE + 2
        # Hors des tuiles du fond, pas de terre dessinée : la trame s'arrête une tuile au-delà (tampon MVT, flou de PRES), même
        # résultat. Sur l'emprise du graphe monde (D116), elle pesait plusieurs Go et tuait la construction sur GitHub (D122).
        ts = list(tuiles(fond, 7))
        if ts:
            self.x0 = max(self.x0, min(t[0] for t in ts) * 1024 - 1024); x1 = min(x1, (max(t[0] for t in ts) + 2) * 1024)
            self.y0 = max(self.y0, min(t[1] for t in ts) * 1024 - 1024); y1 = min(y1, (max(t[1] for t in ts) + 2) * 1024)
        w = max(1, x1 - self.x0); h = max(1, y1 - self.y0)
        im = Image.new('1', (w, h), 0); d = ImageDraw.Draw(im)
        for tx, ty, b in ts:
            for no, _, couche in champs(b):
                if no != 3: continue
                nom, ext, feats = None, 4096, []
                for k, _, v in champs(couche):
                    if k == 1: nom = v.decode()
                    elif k == 5: ext = v
                    elif k == 2: feats.append(v)
                if nom != 'earth': continue
                e = 1024.0 / ext   # tuile du zoom 7 = 4 × 256 pixels du zoom 9
                for ft in feats:
                    typ, geom = 0, b''
                    for k, _, v in champs(ft):
                        if k == 3: typ = v
                        elif k == 4: geom = v
                    if typ != 3: continue
                    for a in anneaux(geom):   # MVT : extérieur dans le sens des aiguilles (écran), trous dans l'autre
                        if len(a) < 3: continue
                        pts = [(tx * 1024 + x * e - self.x0, ty * 1024 + y * e - self.y0) for x, y in a]
                        d.polygon(pts, fill=1 if aire(a) > 0 else 0)
        self.im = im; self.w, self.h = w, h; self.n = n
        self.pix = im.load()
        # « près de la terre » : à moins de PRES pixels (≈ 3 km, carré), pour repérer les arêtes qui frôlent un cap
        self.pres = im.convert('L').point(lambda v: 255 if v else 0).filter(ImageFilter.BoxBlur(PRES)).load()

    @staticmethod
    def px(lon, lat):
        n = 256 << Z; s = math.sin(lat * math.pi / 180)
        return (lon + 180) / 360 * n, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n

    def ll(self, X, Y):
        n = 256 << Z
        return X / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * Y / n))))

    def taille(self, lat): return 40075016.686 * math.cos(lat * math.pi / 180) / (256 << Z) / 1000   # km par pixel

    def fenetre(self, cx, cy, x1=None, y1=None):   # masque de terre (lignes) : carré de 2·FENETRE+1 centré en (cx, cy), ou [cx, x1[ × [cy, y1[
        if x1 is None: cx -= FENETRE; cy -= FENETRE; x1 = cx + 2 * FENETRE + 1; y1 = cy + 2 * FENETRE + 1
        return [[1 if 0 <= i < self.w and 0 <= j < self.h and self.pix[i, j] else 0 for i in range(cx, x1)] for j in range(cy, y1)]

    def coupe(self, a, b, pres=False):   # le segment a → b (lon, lat) touche-t-il la terre dessinée (ou la frôle-t-il, hors des bouts) ?
        X0, Y0 = self.px(*a); X1, Y1 = self.px(*b); l = math.hypot(X1 - X0, Y1 - Y0); n = max(2, int(l * 3))
        for i in range(n + 1):
            x = int(X0 + (X1 - X0) * i / n) - self.x0; y = int(Y0 + (Y1 - Y0) * i / n) - self.y0
            if not (0 <= x < self.w and 0 <= y < self.h): continue
            if self.pix[x, y]: return True
            if pres and self.pres[x, y] and min(i, n - i) * l / n > 5: return True
        return False


def edt1(f):   # distance euclidienne au carré, 1 D (Felzenszwalb et Huttenlocher)
    n = len(f); d = [0.0] * n; v = [0] * n; z = [0.0] * (n + 1); k = 0; v[0] = 0; z[0] = -1e20; z[1] = 1e20
    for q in range(1, n):
        while True:
            s = ((f[q] + q * q) - (f[v[k]] + v[k] * v[k])) / (2 * q - 2 * v[k])
            if s <= z[k]: k -= 1
            else: break
        k += 1; v[k] = q; z[k] = s; z[k + 1] = 1e20
    k = 0
    for q in range(n):
        while z[k + 1] < q: k += 1
        d[q] = (q - v[k]) ** 2 + f[v[k]]
    return d


def degagements(m):   # distance (pixels) de chaque case à la terre la plus proche
    INF = 1e10; H, W = len(m), len(m[0])
    rows = [edt1([0.0 if c else INF for c in r]) for r in m]
    cols = [edt1([rows[j][i] for j in range(H)]) for i in range(W)]
    return [[math.sqrt(cols[i][j]) for i in range(W)] for j in range(H)]


def detour(terre, a, b, cible=DEGAGEMENT, cote=256):
    """Points de passage par l'eau de a à b (lon, lat), loin de la terre quand on le peut, quand le segment droit la touche :
    plus court chemin sur la trame, chaque pas coûtant plus cher à moins de `cible` km de la terre, puis simplifié. Une arête
    longue (traversée) se calcule sur une trame réduite (`cote` cases au plus de côté) : même chemin à la maille près."""
    A0 = terre.px(*a); B0 = terre.px(*b); M = 40
    X0 = int(min(A0[0], B0[0])) - terre.x0 - M; Y0 = int(min(A0[1], B0[1])) - terre.y0 - M
    X1 = int(max(A0[0], B0[0])) - terre.x0 + M + 1; Y1 = int(max(A0[1], B0[1])) - terre.y0 + M + 1
    red = max(1, -(-max(X1 - X0, Y1 - Y0) // cote))   # facteur de réduction
    X1 = X0 + -(-(X1 - X0) // red) * red; Y1 = Y0 + -(-(Y1 - Y0) // red) * red
    im = terre.im.crop((X0, Y0, X1, Y1)).convert('L')
    if red > 1: im = im.resize(((X1 - X0) // red, (Y1 - Y0) // red), Image.BOX)   # une case est terre si un pixel l'est
    W, H = im.size; px = im.load()
    m = [[1 if px[i, j] else 0 for i in range(W)] for j in range(H)]
    dg = degagements(m); km = terre.taille((a[1] + b[1]) / 2) * red; seuil = cible / km
    x0, y0 = X0, Y0
    A = ((A0[0] - terre.x0 - X0) / red + terre.x0 + X0, (A0[1] - terre.y0 - Y0) / red + terre.y0 + Y0)
    B = ((B0[0] - terre.x0 - X0) / red + terre.x0 + X0, (B0[1] - terre.y0 - Y0) / red + terre.y0 + Y0)
    def case(P):
        i, j = int(P[0]) - terre.x0 - x0, int(P[1]) - terre.y0 - y0
        if m[j][i]: j, i = min(((q - j) ** 2 + (p - i) ** 2, q, p) for q in range(H) for p in range(W) if not m[q][p])[1:]
        return j, i
    s, f = case(A), case(B)
    vu, tas, avant = {s: 0.0}, [(0.0, s)], {}
    while tas:
        c, q = heapq.heappop(tas)
        if q == f: break
        if c > vu[q]: continue
        for dj, di, w in ((0, 1, 1), (1, 0, 1), (0, -1, 1), (-1, 0, 1), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)):
            r = (q[0] + dj, q[1] + di)
            if not (0 <= r[0] < H and 0 <= r[1] < W) or m[r[0]][r[1]]: continue
            e = c + w * (1 + 6 * max(0.0, 1 - dg[r[0]][r[1]] / seuil) ** 2)
            if e < vu.get(r, 1e18): vu[r] = e; avant[r] = q; heapq.heappush(tas, (e, r))
    if f not in avant: return None
    ch = [f]
    while ch[-1] != s: ch.append(avant[ch[-1]])
    ch.reverse()
    # simplification : du point courant, le plus loin qu'on voie en droite ligne sans perdre de dégagement
    def ok(p, q, g):
        n = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) * 2))
        return all(dg[int(round(p[0] + (q[0] - p[0]) * k / n))][int(round(p[1] + (q[1] - p[1]) * k / n))] >= g for k in range(n + 1))
    pts, i = [], 0
    while i < len(ch) - 1:
        g = 0.9 * min(seuil, min(dg[q[0]][q[1]] for q in ch[i:]))
        j = len(ch) - 1
        while j > i + 1 and not ok(ch[i], ch[j], g): j -= 1
        if j < len(ch) - 1: pts.append(ch[j])
        i = j
    out = []
    for j, i in pts:
        lo, la = terre.ll(terre.x0 + x0 + (i + 0.5) * red, terre.y0 + y0 + (j + 0.5) * red)
        out.append((round(lo, 4), round(la, 4), round(dg[j][i] * km, 1)))
    return out


def au_large(terre, lon, lat, cible=DEGAGEMENT):
    """(lon, lat, dégagement km) du point d'eau le plus proche, par l'eau, dégagé de `cible` km ; le nœud lui-même s'il l'est."""
    X, Y = terre.px(lon, lat); cx, cy = int(X) - terre.x0, int(Y) - terre.y0; km = terre.taille(lat)
    m = terre.fenetre(cx, cy); dg = degagements(m); C = FENETRE; seuil = cible / km
    if dg[C][C] >= seuil: return None
    # départ : la case d'eau la plus proche du nœud (un port est souvent dessiné dans la terre au zoom 7)
    dep = min(((i - C) ** 2 + (j - C) ** 2, j, i) for j in range(len(m)) for i in range(len(m)) if not m[j][i])[1:]
    vu, tas, meil = {dep: 0.0}, [(0.0, dep)], None
    while tas:
        c, (j, i) = heapq.heappop(tas)
        if c > vu.get((j, i), 1e9): continue
        if dg[j][i] >= seuil: meil = (j, i); break
        if meil is None or dg[j][i] > dg[meil[0]][meil[1]] + 1e-9: meil = (j, i)
        for dj, di, w in ((0, 1, 1), (1, 0, 1), (0, -1, 1), (-1, 0, 1), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)):
            q = (j + dj, i + di)
            if 0 <= q[0] < len(m) and 0 <= q[1] < len(m) and not m[q[0]][q[1]] and c + w < vu.get(q, 1e9):
                vu[q] = c + w; heapq.heappush(tas, (c + w, q))
    j, i = meil
    lo, la = terre.ll(terre.x0 + cx - C + i + 0.5, terre.y0 + cy - C + j + 0.5)
    return round(lo, 4), round(la, 4), round(dg[j][i] * km, 2)


def degagement(terre, lon, lat):
    X, Y = terre.px(lon, lat); m = terre.fenetre(int(X) - terre.x0, int(Y) - terre.y0)
    return degagements(m)[FENETRE][FENETRE] * terre.taille(lat)


_T = None   # la trame, héritée par les processus de calcul (fork)
def _noeud(p): return au_large(_T, p[0], p[1])
def _arete(pq): return detour(_T, pq[0], pq[1]) if _T.coupe(pq[0], pq[1], True) else False


def main(a):
    global _T
    if a[0] == '--points':
        pts = [tuple(map(float, p.split(','))) for p in a[1].split(';')]
        lo = [p[0] for p in pts]; la = [p[1] for p in pts]
        t = Terre(a[2], (min(lo) - 0.3, min(la) - 0.3, max(lo) + 0.3, max(la) + 0.3))
        for p in pts:
            r = au_large(t, *p)
            print('%.4f,%.4f  dégagement %.2f km  au large : %s' % (p[0], p[1], degagement(t, *p), r))
        return
    res = calculer(json.load(open(a[0], encoding='utf-8')), a[1])
    json.dump(res, open(a[2], 'w', encoding='utf-8'), separators=(',', ':'))


def calculer(d, fond):
    """{v, nn, degagement, n, a} pour le graphe d (noeuds, aretes de itineraire.json) sur la terre du fond `fond`."""
    global _T
    nd = d['noeuds']
    lo = [p[0] for p in nd]; la = [p[1] for p in nd]
    t = Terre(str(fond), (min(lo) - 0.3, min(la) - 0.3, max(lo) + 0.3, max(la) + 0.3))
    # chaque nœud, puis chaque arête, est un calcul indépendant : réparti sur les cœurs, même résultat qu'en série (ordre gardé)
    _T = t; pool = multiprocessing.get_context('fork').Pool(int(os.environ.get('LARGE_PROCESSUS', os.cpu_count() or 1)))
    res = pool.map(_noeud, [(p[0], p[1]) for p in nd], chunksize=16)
    n, sub, k0 = [], {}, 0
    for k, p in enumerate(nd):
        r = res[k]
        if not r: continue
        sub[k] = r
        n += [k - k0, int(round((r[0] - p[0]) * 1e4)), int(round((r[1] - p[1]) * 1e4)), int(round(r[2] * 10))]; k0 = k
    def pos(k): return (round(nd[k][0] + n_[k][0], 4), round(nd[k][1] + n_[k][1], 4)) if k in n_ else (nd[k][0], nd[k][1])
    n_ = {k: (int(round((r[0] - nd[k][0]) * 1e4)) / 1e4, int(round((r[1] - nd[k][1]) * 1e4)) / 1e4) for k, r in sub.items()}
    det, reste = [], 0
    ws = pool.map(_arete, [(pos(e[0]), pos(e[1])) for e in d['aretes']], chunksize=4); pool.close()
    for e, w in zip(d['aretes'], ws):
        if w is False: continue
        if w is None: reste += 1; continue
        if not w: continue
        x, y, v = round(nd[e[0]][0] * 1e4), round(nd[e[0]][1] * 1e4), [e[0], e[1]]   # écarts entiers (1e-4 °) au point d'avant
        for lo, la, g in w: X, Y = round(lo * 1e4), round(la * 1e4); v += [X - x, Y - y, int(round(g * 10))]; x, y = X, Y
        det.append(v)
    print('Points au large : %d nœuds, %d déplacés, %d sous le dégagement visé ; %d arêtes détournées, %d sans chemin'
          % (len(nd), len(sub), sum(1 for r in sub.values() if r[2] < DEGAGEMENT - 0.01), len(det), reste))
    return {'v': 1, 'nn': len(nd), 'degagement': DEGAGEMENT, 'n': n, 'a': det}


if __name__ == '__main__':
    main(sys.argv[1:])
