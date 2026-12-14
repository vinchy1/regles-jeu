# Mise à plat d'une page photographiée (plis, gondolement) d'après ses lignes de texte.
# Champ de déplacement lisse (grille, interpolation bilinéaire) tel que :
#   - chaque ligne de texte devienne horizontale (f : déplacement vertical) ;
#   - les débuts de lignes alignés (marges, puces) deviennent verticaux (g : déplacement horizontal) ;
#   - une rotation locale qui penche les lignes penche aussi les verticales (cohérence f / g) ;
#   - le haut et le bas (f) et les côtés (g) restent en place (déjà redressés sur les bords de la feuille).
# Sortie : cartes (mx, my) telles que sortie(x, y) = entrée(mx, my).
import numpy as np, cv2


def lignes(img, dbg=None):
    """Lignes de texte : liste de (xs, ys) (axe médian échantillonné), et début gauche (x0, y0)."""
    g = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    ink = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 35, 18)
    n, lab, st, _ = cv2.connectedComponentsWithStats(ink, 8)
    # garder les signes de la taille d'un caractère (pas les bandeaux, dessins, filets, bruit)
    ok = (st[:, cv2.CC_STAT_HEIGHT] <= 40) & (st[:, cv2.CC_STAT_WIDTH] <= 50) & (st[:, cv2.CC_STAT_AREA] >= 6)
    ok[0] = False
    car = (ok[lab]).astype(np.uint8) * 255
    blob = cv2.morphologyEx(car, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 1)))
    blob = cv2.morphologyEx(blob, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (9, 3)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(blob, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if w < 140 or h < 10 or h > 46 or w < 4 * h:
            continue
        sub = (lab[y:y + h, x:x + w] == i) & (car[y:y + h, x:x + w] > 0)
        cols = sub.any(0)
        xs, ys = [], []
        for b in range(0, w - 15, 16):
            m = sub[:, b:b + 16]
            if m.sum() < 8:
                continue
            # centre du corps des lettres (hauteur d'x) : rangées les plus encrées ; les jambages (l, d, g, p),
            # peu encrés, ne le déplacent pas
            cnt = m.sum(1)
            r = np.nonzero(cnt >= 0.5 * cnt.max())[0]
            xs.append(x + b + 8); ys.append(y + (r[0] + r[-1]) / 2)
        if len(xs) < 6:
            continue
        xs = np.array(xs, float); ys = np.array(ys, float)
        p = np.polyfit(xs, ys, 2)
        res = ys - np.polyval(p, xs)
        k = np.abs(res) < 4
        if k.sum() < 6:
            continue
        x0 = x + np.argmax(cols)
        out.append((xs[k], ys[k], x0, np.polyval(p, x0)))
    # filets horizontaux (soulignements, bords d'encadrés) : mêmes contraintes que les lignes de texte
    for xs, ys in _filets(ink, True):
        out.append((xs, ys, np.nan, ys.mean()))
    if dbg is not None:
        d = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        for xs, ys, x0, y0 in out:
            for a, b in zip(xs, ys):
                cv2.circle(d, (int(a), int(b)), 2, (0, 0, 255), -1)
            if not np.isnan(x0):
                cv2.circle(d, (int(x0), int(y0)), 4, (0, 160, 0), -1)
        cv2.imwrite(dbg, d[::2, ::2])
    return out


def _filets(ink, horiz):
    """Traits fins et longs : liste de (xs, ys) échantillonnés le long du trait."""
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (61, 1) if horiz else (1, 61))
    t = cv2.morphologyEx(ink, cv2.MORPH_OPEN, k)
    n, lab, st, _ = cv2.connectedComponentsWithStats(t, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        lg, ep = (w, h) if horiz else (h, w)
        if lg < 150 or ep > 14:
            continue
        sub = lab[y:y + h, x:x + w] == i
        xs, ys = [], []
        for b in range(0, lg - 7, 16):
            m = sub[:, b:b + 8] if horiz else sub[b:b + 8, :]
            idx = np.nonzero(m.any(1) if horiz else m.any(0))[0]
            if len(idx) == 0:
                continue
            c = (idx[0] + idx[-1]) / 2
            if horiz:
                xs.append(x + b + 4); ys.append(y + c)
            else:
                xs.append(x + c); ys.append(y + b + 4)
        if len(xs) >= 6:
            out.append((np.array(xs, float), np.array(ys, float)))
    return out


def filets_verticaux(img):
    g = cv2.cvtColor(np.clip(img, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)
    ink = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 35, 18)
    return _filets(ink, False)


def groupes_gauche(L, tol=7, dy=90):
    """Débuts de lignes alignés verticalement (même marge), en chaînes."""
    idx = sorted(range(len(L)), key=lambda i: L[i][3])
    grp = []
    for i in idx:
        x0, y0 = L[i][2], L[i][3]
        for g in grp:
            j = g[-1]
            if abs(L[j][2] - x0) < tol and 0 < y0 - L[j][3] < dy:
                g.append(i)
                break
        else:
            grp.append([i])
    return [g for g in grp if len(g) >= 3]


def champ(L, W, H, V=(), pas=40.0, lam=1.5, rot=1.0, bord=20.0, plis=3):
    """Champ de déplacement sur une grille fine (un nœud tous les `pas` px). Le lissage (différences secondes)
    est robuste : après une première résolution, les endroits où la feuille casse net (plis) voient leur
    lissage relâché (moindres carrés repondérés, `plis` tours), pour que la correction puisse plier là aussi
    au lieu d'étaler la cassure sur les lignes voisines. Système creux, résolu par ses équations normales."""
    nx = max(4, int(round(W / pas)) + 1); ny = max(4, int(round(H / pas)) + 1)
    gx = np.linspace(0, W, nx); gy = np.linspace(0, H, ny)
    N = nx * ny
    sx = gx[1] - gx[0]; sy = gy[1] - gy[0]
    G = groupes_gauche(L)
    nl = len(L); ng = len(G); nvt = len(V)
    # inconnues : f (N), g (N), Y_i (nl), X_j (ng), X des filets verticaux (nvt)
    nv = 2 * N + nl + ng + nvt

    def bases(x, y):
        """Indices et poids bilinéaires (4 nœuds) de points (tableaux)."""
        fx = np.clip(np.asarray(x, float) / sx, 0, nx - 1.0001); fy = np.clip(np.asarray(y, float) / sy, 0, ny - 1.0001)
        i = fx.astype(int); j = fy.astype(int); u = fx - i; v = fy - j
        k = j * nx + i
        return np.stack([k, k + 1, k + nx, k + nx + 1], 1), np.stack([(1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v], 1)

    # équations (une ligne par équation, au plus 5 termes) : indices, coefficients, second membre, poids
    I, C, B, Wt = [], [], [], []

    def ajoute(idx, co, b, w):
        idx = np.atleast_2d(idx); co = np.atleast_2d(co).astype(float)
        if idx.shape[1] < 5:
            p = 5 - idx.shape[1]
            idx = np.hstack([idx, np.zeros((len(idx), p), int)]); co = np.hstack([co, np.zeros((len(co), p))])
        I.append(idx); C.append(co)
        B.append(np.broadcast_to(np.asarray(b, float), (len(idx),)).copy())
        Wt.append(np.broadcast_to(np.asarray(w, float), (len(idx),)).copy())

    for i, (xs, ys, x0, y0) in enumerate(L):
        k, c = bases(xs, ys)
        ajoute(np.hstack([k, np.full((len(xs), 1), 2 * N + i)]), np.hstack([c, np.ones((len(xs), 1))]), ys, 1.0)
    for j, g in enumerate(G):
        x0 = np.array([L[i][2] for i in g]); y0 = np.array([L[i][3] for i in g])
        k, c = bases(x0, y0)
        ajoute(np.hstack([N + k, np.full((len(g), 1), 2 * N + nl + j)]), np.hstack([c, np.ones((len(g), 1))]), x0, 1.5)
    for j, (xs, ys) in enumerate(V):
        k, c = bases(xs, ys)
        ajoute(np.hstack([N + k, np.full((len(xs), 1), 2 * N + nl + ng + j)]), np.hstack([c, np.ones((len(xs), 1))]), xs, 1.0)
    # bords : f nul en haut et en bas, g nul à gauche et à droite (déjà redressés sur les bords de la feuille)
    a = np.arange(nx); b = np.arange(ny)
    for k in (a, (ny - 1) * nx + a, N + b * nx, N + b * nx + nx - 1):
        ajoute(k[:, None], np.ones((len(k), 1)), 0, bord)
    # ancrage léger (pas de glissement des zones sans texte)
    k = np.arange(2 * N)
    ajoute(k[:, None], np.ones((len(k), 1)), 0, 0.03)
    # rotation : une rotation locale qui penche les lignes penche aussi les verticales (dg/dy = -df/dx)
    A2, B2 = np.meshgrid(np.arange(nx - 1), np.arange(ny - 1)); k = (B2 * nx + A2).ravel()
    ajoute(np.stack([N + k + nx, N + k, k + 1, k], 1), np.tile([1 / sy, -1 / sy, 1 / sx, -1 / sx], (len(k), 1)), 0, rot * sx)
    n_fixe = sum(len(x) for x in I)
    # lissage : différences secondes de f et g, le long de x et de y (pondérées à part : relâchées aux plis)
    lis = []
    for o in (0, N):
        A2, B2 = np.meshgrid(np.arange(1, nx - 1), np.arange(ny)); k = o + (B2 * nx + A2).ravel()
        lis.append(np.stack([k - 1, k, k + 1], 1))
        A2, B2 = np.meshgrid(np.arange(nx), np.arange(1, ny - 1)); k = o + (B2 * nx + A2).ravel()
        lis.append(np.stack([k - nx, k, k + nx], 1))
    lis = np.vstack(lis)
    lis_c = np.tile([1.0, -2.0, 1.0], (len(lis), 1))
    I0 = np.vstack(I); C0 = np.vstack(C); B0 = np.concatenate(B); W0 = np.concatenate(Wt)

    def resout(wl):
        Ia = np.vstack([I0, np.hstack([lis, np.zeros((len(lis), 2), int)])])
        Ca = np.vstack([C0, np.hstack([lis_c, np.zeros((len(lis), 2))])])
        w = np.concatenate([W0, wl]); bb = np.concatenate([B0, np.zeros(len(lis))])
        Cw = Ca * w[:, None]
        AtA = np.zeros((nv, nv)); Atb = np.zeros(nv)
        for p in range(5):
            np.add.at(Atb, Ia[:, p], Cw[:, p] * bb * w)
            for q in range(5):
                np.add.at(AtA, (Ia[:, p], Ia[:, q]), Cw[:, p] * Cw[:, q])
        AtA[np.diag_indices(nv)] += 1e-9
        return np.linalg.solve(AtA, Atb)

    wl = np.full(len(lis), lam)
    sol = resout(wl)
    # plis : un pli est une droite qui traverse la feuille. La cassure se lit donc sur toute une rangée de la
    # grille (pli horizontal : différences secondes le long de y) ou toute une colonne (pli vertical : le long
    # de x) ; seules ces rangées / colonnes sont relâchées, jamais un nœud isolé (sinon la correction suit le
    # bruit des lettres et les mots sautillent)
    # repère de chaque équation de lissage : sens (0 : le long de x, 1 : le long de y) et rang (colonne ou rangée)
    sens = np.concatenate([np.zeros(ny * (nx - 2), int), np.ones(nx * (ny - 2), int)] * 2)
    rang = np.concatenate([(np.arange(ny * (nx - 2)) % (nx - 2)) + 1, np.arange(nx * (ny - 2)) // nx + 1] * 2)
    for _ in range(plis):
        r = np.abs((sol[lis] * lis_c).sum(1))
        wl = np.full(len(lis), lam)
        for d, n in ((0, nx), (1, ny)):
            m = sens == d
            prof = np.array([np.median(r[m & (rang == q)]) if (m & (rang == q)).any() else 0 for q in range(n)])
            s = max(np.median(prof[1:-1]) * 1.4826, 0.02)
            relache = lam / np.sqrt(1 + (prof / (4 * s)) ** 2)
            wl[m] = relache[rang[m]]
        sol = resout(wl)
    F = sol[:N].reshape(ny, nx); Gd = sol[N:2 * N].reshape(ny, nx)
    return F, Gd, len(G)


def cartes(F, Gd, W, H):
    # nœuds de la grille sur les bords de la page : interpolation bilinéaire explicite
    ny, nx = F.shape
    X, Y = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    fx = X / (W / (nx - 1)); fy = Y / (H / (ny - 1))
    f = cv2.remap(F.astype(np.float32), fx, fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    g = cv2.remap(Gd.astype(np.float32), fx, fy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return X + g, Y + f


def ecart(L):
    """Écart moyen des lignes à l'horizontale (px) : pente et courbure."""
    e = []
    for xs, ys, *_ in L:
        e.append(np.abs(ys - ys.mean()).mean())
    return float(np.mean(e)) if e else 0.0
