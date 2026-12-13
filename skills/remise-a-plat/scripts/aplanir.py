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
            r = np.nonzero(m.any(1))[0]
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


def champ(L, W, H, V=(), nx=21, ny=30, lam=1.5, rot=1.0, bord=20.0):
    gx = np.linspace(0, W, nx); gy = np.linspace(0, H, ny)
    N = nx * ny
    sx = gx[1] - gx[0]; sy = gy[1] - gy[0]

    def base(x, y):
        fx = np.clip(x / sx, 0, nx - 1.0001); fy = np.clip(y / sy, 0, ny - 1.0001)
        i = int(fx); j = int(fy); u = fx - i; v = fy - j
        return [(j * nx + i, (1 - u) * (1 - v)), (j * nx + i + 1, u * (1 - v)),
                ((j + 1) * nx + i, (1 - u) * v), ((j + 1) * nx + i + 1, u * v)]

    G = groupes_gauche(L)
    nl = len(L); ng = len(G); nvt = len(V)
    # inconnues : f (N), g (N), Y_i (nl), X_j (ng), X des filets verticaux (nvt)
    nv = 2 * N + nl + ng + nvt
    rows = []; rhs = []

    def eq(coefs, b, w=1.0):
        r = np.zeros(nv)
        for k, c in coefs:
            r[k] += c * w
        rows.append(r); rhs.append(b * w)

    for i, (xs, ys, x0, y0) in enumerate(L):
        for x, y in zip(xs, ys):
            eq(base(x, y) + [(2 * N + i, 1.0)], y)
    for j, g in enumerate(G):
        for i in g:
            x0, y0 = L[i][2], L[i][3]
            eq([(N + k, c) for k, c in base(x0, y0)] + [(2 * N + nl + j, 1.0)], x0, 1.5)
    for j, (xs, ys) in enumerate(V):
        for x, y in zip(xs, ys):
            eq([(N + k, c) for k, c in base(x, y)] + [(2 * N + nl + ng + j, 1.0)], x)
    # bords
    for a in range(nx):
        eq([(0 * ny + a, 1.0)], 0, bord); eq([((ny - 1) * nx + a, 1.0)], 0, bord)
    for b in range(ny):
        eq([(N + b * nx, 1.0)], 0, bord); eq([(N + b * nx + nx - 1, 1.0)], 0, bord)
    # ancrage léger (pas de glissement des zones sans texte), lissage (différences secondes), rotation
    for k in range(2 * N):
        eq([(k, 1.0)], 0, 0.03)
    for o in (0, N):
        for b in range(ny):
            for a in range(1, nx - 1):
                k = o + b * nx + a
                eq([(k - 1, 1), (k, -2), (k + 1, 1)], 0, lam)
        for b in range(1, ny - 1):
            for a in range(nx):
                k = o + b * nx + a
                eq([(k - nx, 1), (k, -2), (k + nx, 1)], 0, lam)
    for b in range(ny - 1):
        for a in range(nx - 1):
            k = b * nx + a
            # dg/dy = -df/dx
            eq([(N + k + nx, 1 / sy), (N + k, -1 / sy), (k + 1, 1 / sx), (k, -1 / sx)], 0, rot * sx)
    A = np.array(rows); bb = np.array(rhs)
    sol = np.linalg.lstsq(A, bb, rcond=None)[0]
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
