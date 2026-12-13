# Remise au propre et à plat de photos de feuilles (livret de règles plié, posé sur une table) :
#  1. trouve la feuille sur la photo (ou prend les coins donnés par --coins) ;
#  2. redresse en suivant les bords réels, même courbes ;
#  3. met à plat l'intérieur d'après les lignes de texte, les filets et les marges (aplanir.py) ;
#  4. aplanit l'éclairage, efface les ombres des plis, blanchit le papier, garde les couleurs imprimées ;
#  5. une page PDF par photo.
# python -X utf8 remise_a_plat.py <sortie.pdf> <photo1> [<photo2> ...]
#        [--format A4|A5|letter|auto] [--dpi 200] [--coins "x,y;x,y;x,y;x,y|..."] [--sans-aplanir]
#        [--debug <dossier>]
# Photos : jpg, png… ou un PDF (chaque page est prise comme une photo).
# Dépendances : numpy, pymupdf, opencv-python-headless.
import sys, os, numpy as np, pymupdf as fitz, cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FORMATS = {'A4': (210, 297), 'A5': (148, 210), 'A3': (297, 420), 'letter': (215.9, 279.4)}


def load(p):
    pm = fitz.Pixmap(p)
    if pm.alpha or pm.n != 3:
        pm = fitz.Pixmap(fitz.csRGB, pm)
    return np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width, 3).astype(np.float32)


def photos(chemins):
    """(nom, image) pour chaque photo ; un PDF donne une image par page (rendue à 250 dpi)."""
    for c in chemins:
        if c.lower().endswith('.pdf'):
            d = fitz.open(c)
            for i, pg in enumerate(d):
                pm = pg.get_pixmap(dpi=250)
                a = np.frombuffer(pm.samples, np.uint8).reshape(pm.height, pm.width, pm.n)[..., :3]
                yield '%s p%d' % (os.path.basename(c), i + 1), a.astype(np.float32)
        else:
            yield os.path.basename(c), load(c)


def to_pix(a):
    a = np.ascontiguousarray(np.clip(a + 0.5, 0, 255).astype(np.uint8))
    if a.ndim == 2:
        a = np.ascontiguousarray(np.stack([a] * 3, -1))
    return fitz.Pixmap(fitz.csRGB, a.shape[1], a.shape[0], a.tobytes(), 0)


def box(a, r):
    return cv2.blur(a.astype(np.float32), (2 * r + 1, 2 * r + 1), borderType=cv2.BORDER_REPLICATE)


# ---------- détection de la feuille ----------

def coins_auto(a, dbg=None):
    """4 coins approchés (haut-gauche, haut-droit, bas-droit, bas-gauche) de la plus grande zone claire et lisse."""
    H, W = a.shape[:2]
    k = 800.0 / max(H, W)
    s = cv2.resize(a, (int(W * k), int(H * k)), interpolation=cv2.INTER_AREA)
    # canal le plus clair : un papier teinté (rose, mauve, crème) reste clair, un fond gris ou sombre non
    g = np.clip(s, 0, 255).astype(np.uint8).max(2)
    g = cv2.GaussianBlur(g, (0, 0), 2)
    # papier = clair ; on efface le texte (fermeture) avant de seuiller
    g = cv2.morphologyEx(g, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15)))
    _, m = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # les mouchetures claires du fond (granit, bois) sont petites : ouverture
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    if n < 2:
        raise SystemExit('ERREUR : feuille introuvable sur la photo ; donner les coins avec --coins')
    i = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    if st[i, cv2.CC_STAT_AREA] < 0.15 * m.size:
        raise SystemExit('ERREUR : feuille trop petite ou mal séparée du fond ; donner les coins avec --coins')
    zone = ((lab == i) * 255).astype(np.uint8)
    cnt = max(cv2.findContours(zone, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=cv2.contourArea)
    hull = cv2.convexHull(cnt)
    q = None
    for eps in np.linspace(0.01, 0.08, 15):
        ap = cv2.approxPolyDP(hull, eps * cv2.arcLength(hull, True), True)
        if len(ap) == 4:
            q = ap.reshape(4, 2).astype(float)
            break
    if q is None:
        q = cv2.boxPoints(cv2.minAreaRect(hull)).astype(float)
        print('   (coins approchés par un rectangle : vérifier l\'image de contrôle)')
    # ordre : haut-gauche, haut-droit, bas-droit, bas-gauche
    c = q.mean(0)
    ang = np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])
    q = q[np.argsort(ang)]                       # -pi.. : haut-gauche en premier (angle le plus négatif)
    tl = int(np.argmin(q.sum(1)))
    q = np.roll(q, -tl, axis=0)
    return [p / k for p in q]


def bords_fins(a, q, bande=36, pas=3):
    """Affine les 4 bords autour du quadrilatère approché q (coins mesurés à la main) :
    sur chaque ligne/colonne, le plus fort saut granit -> papier dans une bande de ±bande px."""
    G = a.mean(2)
    L = box(G, 2)
    H, W = G.shape
    tl, tr, br, bl = [np.asarray(p, float) for p in q]
    out = {}
    d = 3
    for nom, p0, p1, vert, signe in (('left', tl, bl, True, 1), ('right', tr, br, True, -1),
                                     ('top', tl, tr, False, 1), ('bottom', bl, br, False, -1)):
        xs, ys = [], []
        if vert:
            for y in np.arange(min(p0[1], p1[1]), max(p0[1], p1[1]), pas):
                t = (y - p0[1]) / (p1[1] - p0[1]); x0 = int(p0[0] + t * (p1[0] - p0[0]))
                yy = int(y)
                if not (0 <= yy < H): continue
                lo, hi = max(d, x0 - bande), min(W - d - 1, x0 + bande)
                seg = L[yy, lo - d:hi + d + 1]
                g = signe * (seg[2 * d:] - seg[:-2 * d])
                xs.append(lo + int(np.argmax(g))); ys.append(yy)
        else:
            for x in np.arange(min(p0[0], p1[0]), max(p0[0], p1[0]), pas):
                t = (x - p0[0]) / (p1[0] - p0[0]); y0 = int(p0[1] + t * (p1[1] - p0[1]))
                xx = int(x)
                if not (0 <= xx < W): continue
                lo, hi = max(d, y0 - bande), min(H - d - 1, y0 + bande)
                seg = L[lo - d:hi + d + 1, xx]
                g = signe * (seg[2 * d:] - seg[:-2 * d])
                ys.append(lo + int(np.argmax(g))); xs.append(xx)
        out[nom] = (np.array(xs, float), np.array(ys, float))
    return out


def fit_line(px, py, vertical):
    ok = ~np.isnan(px) & ~np.isnan(py)
    px, py = px[ok], py[ok]
    a, b = (py, px) if vertical else (px, py)       # b = f(a)
    # RANSAC : la droite qui passe près du plus de points (les faux points du granit sont écartés)
    rng = np.random.default_rng(0)
    best = None
    for _ in range(500):
        i, j = rng.choice(len(a), 2, replace=False)
        if abs(a[i] - a[j]) < len(a) * 0.3:
            continue
        k = (b[j] - b[i]) / (a[j] - a[i]); c = b[i] - k * a[i]
        n = (np.abs(b - (k * a + c)) < 6).sum()
        if best is None or n > best[0]:
            best = (n, k, c)
    _, k, c = best
    sel = np.abs(b - (k * a + c)) < 6
    k, c = np.polyfit(a[sel], b[sel], 1)
    return k, c


def intersect(lv, lh):
    # lv : x = k1*y + c1 ; lh : y = k2*x + c2
    k1, c1 = lv; k2, c2 = lh
    y = (k2 * c1 + c2) / (1 - k2 * k1)
    return np.array([k1 * y + c1, y])


def homographie(src, dst):
    A = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    h = np.linalg.svd(np.array(A))[2][-1]
    return (h / h[-1]).reshape(3, 3)


def appl(Hm, x, y):
    d = Hm[2, 0] * x + Hm[2, 1] * y + Hm[2, 2]
    return (Hm[0, 0] * x + Hm[0, 1] * y + Hm[0, 2]) / d, (Hm[1, 0] * x + Hm[1, 1] * y + Hm[1, 2]) / d


def lisse(t, d, n=200):
    """Écart d (fonction de t ∈ [0,1]) : médiane glissante, puis moyenne, sur une grille de n points."""
    ok = ~np.isnan(d) & (t > -0.02) & (t < 1.02) & (np.abs(d) < 0.025)
    t, d = t[ok], d[ok]
    g = np.linspace(0, 1, n)
    out = np.full(n, np.nan)
    for i, x in enumerate(g):
        s = np.abs(t - x) < 0.02
        if s.sum() >= 3:
            out[i] = np.median(d[s])
    ok = ~np.isnan(out)
    out = np.interp(g, g[ok], out[ok])
    k = 7
    out = np.convolve(np.pad(out, k, mode='edge'), np.ones(2 * k + 1) / (2 * k + 1), 'valid')
    return g, out


def taille(q, fmt, dpi):
    """Taille de page (mm) : format demandé (orienté comme la feuille), ou mesurée si « auto »."""
    q = np.asarray(q, float)
    l = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    h = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
    r = h / l
    if fmt == 'auto':
        # A4 ou letter si les proportions s'en approchent (A3 / A5 ont celles de l'A4 : la photo ne dit pas
        # la taille, seulement les proportions), sinon proportions mesurées (base 210 mm)
        best = None
        for nom, (w, hh) in FORMATS.items():
            if nom not in ('A4', 'letter'):
                continue
            for ww, h2 in ((w, hh), (hh, w)):
                e = abs(h2 / ww - r) / r
                if best is None or e < best[0]:
                    best = (e, nom, ww, h2)
        if best[0] < 0.04:
            mm = (best[2], best[3]); print('   format : %s' % best[1])
        else:
            mm = (210.0, 210.0 * r) if r >= 1 else (297.0 / r, 297.0)
            print('   format : proportions mesurées %.0f x %.0f mm' % mm)
    else:
        w, hh = FORMATS[fmt]
        mm = (w, hh) if r >= 1 else (hh, w)
    return mm, round(mm[0] / 25.4 * dpi), round(mm[1] / 25.4 * dpi)


def redresser(a, fmt='A4', dpi=200, q0=None, aplanir=True, marge=0.004, dbg=None):
    if q0 is None:
        q0 = coins_auto(a)
        # coins approchés (papier teinté ou ombré pris pour du fond) : recherche large du vrai bord
        b = bords_fins(a, q0, bande=int(0.06 * max(a.shape[:2])))
        lv = fit_line(*b['left'], True); rv = fit_line(*b['right'], True)
        th = fit_line(*b['top'], False); bh = fit_line(*b['bottom'], False)
        q0 = [intersect(lv, th), intersect(rv, th), intersect(rv, bh), intersect(lv, bh)]
    b = bords_fins(a, q0)
    lv = fit_line(*b['left'], True); rv = fit_line(*b['right'], True)
    th = fit_line(*b['top'], False); bh = fit_line(*b['bottom'], False)
    q = [intersect(lv, th), intersect(rv, th), intersect(rv, bh), intersect(lv, bh)]
    print('   coins :', '; '.join('%d,%d' % tuple(p) for p in q))
    mm, W, Hh = taille(q, fmt, dpi)
    Hm = homographie([(0, 0), (1, 0), (1, 1), (0, 1)], q)       # carré unité -> photo
    Hi = np.linalg.inv(Hm)
    # écarts des bords réels dans l'espace redressé
    dev = {}
    for k in ('left', 'right', 'top', 'bottom'):
        u, v = appl(Hi, *[np.asarray(z, float) for z in b[k]])
        if k in ('left', 'right'):
            dev[k] = lisse(v, u - (0 if k == 'left' else 1))[1]
        else:
            dev[k] = lisse(u, v - (0 if k == 'top' else 1))[1]
    g = np.linspace(0, 1, 200)
    X, Y = np.meshgrid((np.arange(W) + 0.5) / W, (np.arange(Hh) + 0.5) / Hh)
    X = marge + X * (1 - 2 * marge); Y = marge + Y * (1 - 2 * marge)
    dL = np.interp(Y, g, dev['left']); dR = np.interp(Y, g, dev['right'])
    dT = np.interp(X, g, dev['top']); dB = np.interp(X, g, dev['bottom'])
    U = X + (1 - X) * dL + X * dR
    V = Y + (1 - Y) * dT + Y * dB
    px, py = appl(Hm, U, V)
    if dbg is not None:
        d = a.copy()
        for k in b:
            xx, yy = b[k]
            ok = ~np.isnan(xx) & ~np.isnan(yy)
            xx = xx[ok].astype(int); yy = yy[ok].astype(int)
            d[np.clip(yy, 0, a.shape[0] - 1), np.clip(xx, 0, a.shape[1] - 1)] = (255, 0, 0)
        for p in q:
            x, y = int(p[0]), int(p[1])
            d[max(0, y - 8):y + 8, max(0, x - 8):x + 8] = (0, 255, 0)
        to_pix(d[::3, ::3]).save(dbg + '_bords.png')
    px = px.astype(np.float32); py = py.astype(np.float32)
    R = cv2.remap(a, px, py, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    if not aplanir:
        return R, mm
    # mise à plat d'après les lignes de texte (plis à l'intérieur de la feuille), en 3 passes
    from aplanir import lignes, champ, cartes, ecart, filets_verticaux
    for passe in range(3):
        L = lignes(R, dbg=(dbg + '_lignes%d.png' % passe) if dbg and passe == 0 else None)
        if len(L) < 12:
            print('   mise à plat : trop peu de lignes de texte (%d), page gardée telle quelle' % len(L))
            break
        e0 = ecart(L)
        F, Gd, ng = champ(L, W, Hh, V=filets_verticaux(R))
        mx, my = cartes(F, Gd, W, Hh)
        if passe == 0:
            print('   mise à plat : %d lignes, %d marges ; écart avant %.2f px' % (len(L), ng, e0))
        px = cv2.remap(px, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        py = cv2.remap(py, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        R = cv2.remap(a, px, py, cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
    else:
        print('   mise à plat : écart après %.2f px' % ecart(lignes(R)))
    return R, mm


# ---------- nettoyage ----------

def nettoyer(img):
    H, W = img.shape[:2]
    ell = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))

    def fond(Y):
        # fond du papier à pleine résolution : fermeture étroite (efface le texte, suit les plis fins),
        # large (enjambe bandeaux noirs et dessins) ; on prend la large là où l'étroite reste sombre
        fin = cv2.morphologyEx(Y, cv2.MORPH_CLOSE, ell(12))
        fin = cv2.medianBlur(np.clip(fin, 0, 255).astype(np.uint8), 5).astype(np.float32)
        s = cv2.resize(Y, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        large = cv2.morphologyEx(s, cv2.MORPH_CLOSE, ell(22))
        large = cv2.GaussianBlur(large, (0, 0), 6)
        large = cv2.resize(large, (W, H), interpolation=cv2.INTER_LINEAR)
        m = (fin < large * 0.75).astype(np.float32)
        m = cv2.GaussianBlur(cv2.dilate(m, ell(4)), (0, 0), 3)
        sh = m * large + (1 - m) * fin
        return cv2.GaussianBlur(sh, (0, 0), 2.5)

    wb = np.median(img.reshape(-1, 3)[img.reshape(-1, 3).mean(1) > np.percentile(img.mean(2), 70)], 0)
    iw = (img * (wb.max() / wb)).astype(np.float32)
    # papier blanc : éclairage sur la luminance (blanc franc, plis effacés) ;
    # fond teinté (dégradé rose de l'en-tête) : sur le canal le plus clair, pour garder la teinte
    shL = fond(iw @ np.array([0.299, 0.587, 0.114], np.float32))
    shM = fond(iw.max(2))
    s = cv2.resize(iw, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bg = cv2.dilate(s, ell(4))
    # fond rose/mauve (rouge et bleu au-dessus du vert) ; les reflets bleutés des plis n'en sont pas
    mag = (np.minimum(bg[..., 0], bg[..., 2]) - bg[..., 1]) / np.maximum(bg.max(2), 1)
    w = cv2.GaussianBlur(np.clip((cv2.blur(mag, (13, 13)) - 0.04) / 0.04, 0, 1), (0, 0), 6)
    w = cv2.resize(w, (W, H), interpolation=cv2.INTER_LINEAR)
    sh = w * shM + (1 - w) * shL
    gain = np.clip(252.0 / np.maximum(sh, 1), 1.0, 2.2)
    # l'encre et les aplats sombres (bandeaux noirs) ne sont pas éclaircis : sinon leur grain ressort
    Yi = img @ np.array([0.299, 0.587, 0.114], np.float32)
    gain = 1 + (gain - 1) * np.clip((Yi - 50) / 90, 0, 1)
    o = img * gain[..., None]
    # balance des blancs globale (le papier devient neutre, le dégradé rose de l'en-tête reste rose)
    Yo = o @ np.array([0.299, 0.587, 0.114], np.float32)
    clair = o[Yo > np.percentile(Yo, 60)]
    ref = np.median(clair, 0)
    o = o * (ref.mean() / ref)
    # niveaux : papier -> blanc, encre -> noir franc
    lo, hi = 40.0, 222.0
    o = (o - lo) / (hi - lo)
    o = np.clip(o, 0, 1) ** 1.08 * 255
    # léger renfort de netteté
    bl = cv2.GaussianBlur(o.astype(np.float32), (0, 0), 1.0)
    o = np.clip(o + 0.6 * (o - bl), 0, 255)
    # restes du plan de travail (coins écornés) : sombre, relié au bord, dans une bande de 40 px -> blanc
    Yb = o @ np.array([0.299, 0.587, 0.114], np.float32)
    m = (Yb < 200).astype(np.uint8)
    bande = np.zeros_like(m); e = 40
    bande[:e] = 1; bande[-e:] = 1; bande[:, :e] = 1; bande[:, -e:] = 1
    n, lab, st, _ = cv2.connectedComponentsWithStats(m * bande, 8)
    H2, W2 = m.shape
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if (x == 0 or y == 0 or x + w == W2 or y + h == H2) and a > 30:
            o[cv2.dilate((lab == i).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0] = 255
    return o


def main():
    args = sys.argv[1:]

    def opt(nom, defaut=None):
        if nom in args:
            i = args.index(nom); v = args[i + 1]; del args[i:i + 2]
            return v
        return defaut
    dpi = int(opt('--dpi', 200)); dbg = opt('--debug'); fmt = opt('--format', 'A4')
    c = opt('--coins')        # "x,y;x,y;x,y;x,y|..." (haut-gauche, haut-droit, bas-droit, bas-gauche), approchés
    coins = None
    if c:
        coins = [None if f.strip() in ('', 'auto') else [tuple(map(float, p.split(','))) for p in f.split(';')]
                 for f in c.split('|')]
    plat = '--sans-aplanir' not in args
    args = [x for x in args if x != '--sans-aplanir']
    if fmt != 'auto' and fmt not in FORMATS:
        raise SystemExit('ERREUR : --format %s inconnu (A4, A5, A3, letter, auto)' % fmt)
    if len(args) < 2:
        raise SystemExit(__doc__ or 'usage : remise_a_plat.py sortie.pdf photo1 [photo2 ...]')
    out, chemins = args[0], args[1:]
    if dbg:
        os.makedirs(dbg, exist_ok=True)
    doc = fitz.open()
    for k, (nom, a) in enumerate(photos(chemins)):
        print(nom)
        q0 = coins[k] if coins and k < len(coins) else None
        r, mm = redresser(a, fmt, dpi, q0=q0, aplanir=plat,
                          dbg=os.path.join(dbg, 'page%d' % (k + 1)) if dbg else None)
        c = nettoyer(r)
        pg = doc.new_page(width=mm[0] / 25.4 * 72, height=mm[1] / 25.4 * 72)
        pg.insert_image(pg.rect, stream=to_pix(c).tobytes('jpeg', jpg_quality=88))
    doc.save(out, garbage=4, deflate=True)
    print('->', out, '%d page(s), %.1f Mo' % (len(doc), os.path.getsize(out) / 1e6))


if __name__ == '__main__':
    main()
