# -*- coding: utf-8 -*-
"""Cartes à glisser (paste-up) : bandes traduites à imprimer, découper et glisser dans la sleeve, par-dessus la carte.
Tout vient de cartes.json, seule référence ; ce moteur en tire les PDF, sans Claude.

    python -X utf8 paste_up.py planche "<…>/paste-up/cartes.json" "<sortie.pdf>" [--langue fr|en] [--cartes 21,22]
           [--une-seule] [--etat "<etat.json>"] [--vignettes "<dossier>"] [--apercu "<image.png>"]
        construit la planche A4 (une bande par exemplaire ; --une-seule : une de chaque) et affiche les compromis ;
        --etat : taille de police et compromis de chaque carte, en JSON ; --vignettes : une image par bande
    python -X utf8 paste_up.py livrer "<…>/paste-up/cartes.json"
        construit et range <Ludothèque>/<Jeu>/<Jeu>_paste-up_FR.pdf (et _EN s'il y a des textes anglais), met à jour
        l'index ; refuse tant qu'un texte déborde (--quand-meme pour passer outre)
    python -X utf8 paste_up.py controle "<…>/paste-up/cartes.json" "<image.png>" [--langue fr|en] [--cartes 21,22]
        images de contrôle : chaque carte seule, puis avec sa bande posée dessus (<image>-2.png… au besoin)
    python -X utf8 paste_up.py vue "<photo>" "<image.png>" [1200]
        petite copie d'une photo (plus grand côté en pixels), pour y lire les coins des cartes
    python -X utf8 paste_up.py redresser "<photo>" "x,y x,y x,y x,y" "<carte.jpg>" --format 54x80 [--vue 1200]
        découpe une carte et la redresse (coins : haut gauche, haut droit, bas droit, bas gauche ; --vue : lus sur la
        petite copie de ce côté)
    python -X utf8 paste_up.py symbole "<carte.jpg>" x0,y0,x1,y1 "<symbole.png>" --format 54x80
        découpe un symbole (coordonnées en mm sur la carte, zone serrée autour de lui) et rend son fond transparent

cartes.json (dans <Ludothèque>/_outils/<Jeu>/paste-up/, chemins relatifs à ce dossier) :
    {
      "jeu": "Stich-Meister", "langue": "allemand", "source": "paste-up anglais de fan (BGG)",
      "format": [56, 87],                          largeur, hauteur d'une carte en mm, confirmées par l'utilisateur
      "options": {"mode": "bande", "fond": "blanc"},   mode : bande / carte (carte entière) ; fond : blanc / carte
      "modeles": {                                 un modèle par disposition de carte
        "regle": {"nom": "Règle de base", "zone": [5, 25, 46, 42],     x, y, largeur, hauteur en mm sur la carte
                  "zone_carte": [0, 0, 56, 87],    place du texte en mode « carte entière » (toute la carte si absente)
                  "image": "images/24.jpg",        carte type, si les cartes n'ont pas chacune la leur (pas imprimée)
                  "police": "ff/Texte.ttf", "gras": "ff/TexteB.ttf", "taille": 10, "couleur": "#222222",
                  "align": "center", "valign": "middle", "interligne": 1.15, "fond": "#f3e6c0"}   tous facultatifs
      },
      "symboles": {"pique": "symboles/pique.png"},   {pique} dans un texte
      "cartes": [
        {"id": "21", "nom": "21", "modele": "regle", "exemplaires": 1, "image": "images/21.jpg",
         "vo": "…", "fr": "…", "en": "…", "compromis": "phrase condensée", "verso": "texte au verso, non traduit"}
      ]
    }
Dans « fr » et « en » : **gras**, *italique*, __souligné__, [#a02020|texte en couleur], {symbole}, \\n à la ligne.
« police » : fichier du dossier, police de Windows (« arial.ttf ») ou police d'un jeu déjà traduit ; la taille (pt) est
réduite au besoin carte par carte, jamais sous 6 pt. « nom » sert d'étiquette à côté de la bande (pas dessus).
"""
import html, io, json, os, re, sys

import pymupdf

MM = 72 / 25.4
A4 = pymupdf.paper_rect("a4")
MARGE, GOUTTIERE, ETIQUETTE = 7 * MM, 1.5 * MM, 3.6 * MM  # l'étiquette (nom de la carte) est sous la bande, hors d'elle
TETE = 7 * MM  # rappel « à 100 % » et règle de 5 cm en haut de page
RETRAIT = 0.5  # mm retirés à la bande, en largeur et en hauteur, pour qu'elle ne déborde pas
DEDANS = 1.0   # mm de marge entre le bord de la bande et le texte
TAILLE, PLANCHER, PAS = 10.0, 6.0, 0.25
FILET = (0.55, 0.55, 0.55)
LANGUES = ("fr", "en")
IMAGES = (".png", ".jpg", ".jpeg", ".webp")


def fail(msg):
    sys.exit(f"ERREUR : {msg}")


# --- cartes.json -----------------------------------------------------------------------------------------------------
def charger(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
    except OSError:
        fail(f"cartes.json introuvable : {chemin}")
    except ValueError as e:
        fail(f"cartes.json illisible : {e}")
    d["_dossier"] = os.path.dirname(os.path.abspath(chemin))
    erreurs = []
    if not d.get("jeu"):
        erreurs.append("« jeu » manque")
    o = d.setdefault("options", {})
    if o.setdefault("mode", "bande") not in ("bande", "carte"):
        erreurs.append("options.mode : « bande » ou « carte »")
    if o.setdefault("fond", "blanc") not in ("blanc", "carte"):
        erreurs.append("options.fond : « blanc » ou « carte »")
    modeles = d.get("modeles") or {}
    if not modeles:
        erreurs.append("aucun modèle de carte (« modeles »)")
    for nom, m in modeles.items():
        try:
            l, h = (float(v) for v in m.get("format") or d["format"])
            x, y, zl, zh = (float(v) for v in (m.get("zone_carte") or (0, 0, l, h) if o["mode"] == "carte" else m["zone"]))
            if not (0 < l <= 190 and 0 < h <= 270):
                erreurs.append(f"modèle « {nom} » : format {l:g} × {h:g} mm impossible sur A4")
            if x < -0.01 or y < -0.01 or zl < 5 or zh < 3 or x + zl > l + 0.01 or y + zh > h + 0.01:
                erreurs.append(f"modèle « {nom} » : zone {[x, y, zl, zh]} hors de la carte ({l:g} × {h:g} mm), ou trop petite")
            m["_format"], m["_zone"] = (l, h), (x, y, zl, zh)
        except (KeyError, TypeError, ValueError):
            erreurs.append(f"modèle « {nom} » : format (mm) et zone [x, y, largeur, hauteur] attendus")
        for c in ("couleur", "fond"):
            if m.get(c) and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(m[c])):
                erreurs.append(f"modèle « {nom} » : {c} « {m[c]} » (attendu : #rrggbb)")
        for c in ("image", "police", "gras"):
            if m.get(c) and not _fichier(d, m[c]):
                erreurs.append(f"modèle « {nom} » : {c} introuvable ({m[c]})")
    for nom, f in (d.get("symboles") or {}).items():
        if not _fichier(d, f):
            erreurs.append(f"symbole « {nom} » introuvable ({f})")
    vus = set()
    for c in d.get("cartes") or []:
        i = c["id"] = str(c.get("id") or "").strip()
        if not i or i in vus:
            erreurs.append(f"identifiant de carte absent ou en double : « {i} »")
        vus.add(i)
        if c.get("modele") not in modeles:
            erreurs.append(f"carte {i} : modèle inconnu « {c.get('modele')} »")
        if c.get("image") and not _fichier(d, c["image"]):
            erreurs.append(f"carte {i} : image introuvable ({c['image']})")
        try:
            c["exemplaires"] = max(0, int(c.get("exemplaires", 1)))
        except (TypeError, ValueError):
            erreurs.append(f"carte {i} : nombre d'exemplaires « {c.get('exemplaires')} »")
        for lg in LANGUES:
            for s in re.findall(r"\{([\w-]+)\}", c.get(lg) or ""):
                if s not in (d.get("symboles") or {}):
                    erreurs.append(f"carte {i} ({lg}) : symbole « {s} » inconnu")
    if not d.get("cartes"):
        erreurs.append("aucune carte")
    if erreurs:
        fail("cartes.json à corriger :\n- " + "\n- ".join(erreurs))
    return d


def _fichier(d, nom):
    """Chemin d'un fichier cité par cartes.json : dans son dossier, sinon une police de Windows."""
    nom = str(nom).replace("\\", "/")
    polices = [os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"),
               os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Fonts")]
    for base in [d["_dossier"]] + (polices if nom.lower().endswith((".ttf", ".otf", ".ttc")) else []):
        p = os.path.join(base, nom)
        if os.path.isfile(p):
            return p
    return None


# --- texte -----------------------------------------------------------------------------------------------------------
def _typo(t, langue):
    if langue != "fr":
        return t
    t = re.sub(r"[ \u00a0]*([;:!?])(?=\s|$|[*_\]»)])", "\u00a0\\1", t)
    t = re.sub(r"(?<=\d) (?=[*_]{0,2}[a-zà-ÿœ])", "\u00a0", t)  # « 3 cartes » d'un seul tenant
    t = re.sub(r"«\s*", "«\u00a0", re.sub(r"\s*»", "\u00a0»", t))
    return t.replace("'", "’")


def _balises(t, langue, d, taille):
    """Texte de cartes.json → HTML : échappé, gras / italique / souligné / couleur, symboles en images."""
    t = html.escape(_typo(str(t).strip(), langue), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t, flags=re.S)
    t = re.sub(r"__(.+?)__", r"<u>\1</u>", t, flags=re.S)
    t = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<i>\1</i>", t)
    t = re.sub(r"\[(#[0-9a-fA-F]{6})\|([^\]]*)\]", r'<span style="color:\1">\2</span>', t)

    def image(m):
        p = _fichier(d, d["symboles"][m.group(1)])
        l, h = _taille_image(p)
        k = taille * 0.92 / h
        return f'<img src="{html.escape(_arch(d, p))}" width="{l * k:.2f}" height="{h * k:.2f}">'
    t = re.sub(r" \{", "\u00a0{", t)  # un symbole ne commence pas une ligne
    t = re.sub(r"\{([\w-]+)\}", image, t)
    return "<br>".join(x.strip(" ") for x in t.split("\n"))


def _arch(d, chemin):
    """Nom d'un fichier dans l'archive donnée à MuPDF."""
    noms = d.setdefault("_noms", {})
    if chemin not in noms:
        noms[chemin] = f"f{len(noms)}{os.path.splitext(chemin)[1].lower()}"
        with open(chemin, "rb") as f:
            d.setdefault("_archive", pymupdf.Archive()).add(f.read(), noms[chemin])
    return noms[chemin]


_TAILLES = {}


def _taille_image(p):
    if p not in _TAILLES:
        x = pymupdf.Pixmap(p)
        _TAILLES[p] = (x.width, x.height)
    return _TAILLES[p]


def _polices(d, m):
    """(css des polices, police normale, police grasse) d'un modèle ; à défaut de fichier : Arial de Windows."""
    normal = _fichier(d, m.get("police") or "arial.ttf")
    gras = _fichier(d, m["gras"]) if m.get("gras") else (None if m.get("police") else _fichier(d, "arialbd.ttf"))
    ital = None if m.get("police") else _fichier(d, "ariali.ttf")
    css = ""
    for p, style in ((normal, ""), (gras, "font-weight:bold;"), (ital, "font-style:italic;")):
        if p:
            css += f"@font-face {{ font-family: pu; {style} src: url({_arch(d, p)}); }}\n"
    d.setdefault("_archive", pymupdf.Archive())
    return css, normal, gras or normal


_FONTES = {}


def _fonte(p):
    if p not in _FONTES:
        _FONTES[p] = pymupdf.Font(fontfile=p) if p else pymupdf.Font("helv")
    return _FONTES[p]


def _mots_trop_longs(t, fontes, taille, largeur):
    """Un mot plus large que la zone déborde sans que MuPDF le signale."""
    nu = re.sub(r"\[#\w{6}\||\]", "", re.sub(r"\{[\w-]+\}", "M", t))
    for i, part in enumerate(re.split(r"\*\*", nu)):
        f = _fonte(fontes[i % 2])
        for mot in re.sub(r"[*_]", "", part).split():
            if f.text_length(mot, taille) > largeur + 0.2:
                return True
    return False


def composer(d, m, texte, langue, l, h):
    """Plus grande taille (entre celle du modèle et 6 pt) où le texte tient dans l × h points.
    → (Story prête à poser, hauteur du texte, taille, tient ?)"""
    css_p, normal, gras = _polices(d, m)
    voulue = max(PLANCHER, float(m.get("taille") or TAILLE))
    n = int(round((voulue - PLANCHER) / PAS))
    for i in range(n + 1):
        taille = voulue - i * PAS if i < n else PLANCHER
        css = css_p + f"""
        body, p {{ margin: 0; padding: 0; }}
        body {{ font-family: {'pu' if normal else 'sans-serif'}; font-size: {taille}pt;
                line-height: {float(m.get('interligne') or 1.15)}; color: {m.get('couleur') or '#1a1a1a'};
                text-align: {m.get('align') or 'center'}; }}"""
        corps = f"<p>{_balises(texte, langue, d, taille)}</p>"
        faire = lambda: pymupdf.Story(html=corps, user_css=css, archive=d["_archive"])
        _, rempli = faire().place(pymupdf.Rect(0, 0, l, 10000))
        haut = rempli[3]
        tient = haut <= h + 0.3 and not _mots_trop_longs(texte, (normal, gras), taille, l)
        if tient or taille <= PLANCHER:
            return faire(), haut, taille, voulue, tient


# --- couleurs de la carte --------------------------------------------------------------------------------------------
def _rgb(c):
    return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))


def couleur_zone(chemin, format_, zone):
    """Couleur dominante (le fond) de la zone de texte d'une image de carte."""
    p = pymupdf.Pixmap(chemin)
    if p.alpha or (p.colorspace and p.colorspace.n != 3):
        p = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.Pixmap(p, 0) if p.alpha else p)
    kx, ky = p.width / format_[0], p.height / format_[1]
    x0, y0 = int(zone[0] * kx), int(zone[1] * ky)
    x1, y1 = min(p.width, int((zone[0] + zone[2]) * kx)), min(p.height, int((zone[1] + zone[3]) * ky))
    pas = max(1, int(((x1 - x0) * (y1 - y0) / 20000) ** 0.5))
    s, cases = p.samples, {}
    for y in range(y0, y1, pas):
        for x in range(x0, x1, pas):
            o = y * p.stride + x * p.n
            c = s[o:o + 3]
            cases.setdefault(tuple(v >> 4 for v in c), []).append(c)
    if not cases:
        return "#ffffff"
    top = max(cases.values(), key=len)
    return "#" + "".join(f"{sum(c[i] for c in top) // len(top):02x}" for i in range(3))


def _image_carte(d, c):
    """Image de la carte elle-même, sinon celle de son modèle (None sans image)."""
    f = c.get("image") or d["modeles"][c["modele"]].get("image")
    return _fichier(d, f) if f else None


def _image_propre(d, c):
    """Image de cette carte-là, la seule qu'on imprime : la sienne, ou celle d'un modèle qui n'a qu'elle, ou qui porte
    son numéro (images/30.jpg) ; None si l'image du modèle montre une autre carte."""
    img = _image_carte(d, c)
    if img and (c.get("image") or os.path.splitext(os.path.basename(img))[0] == c["id"]
                or sum(1 for x in d["cartes"] if x["modele"] == c["modele"]) == 1):
        return img
    return None


def _fond(d, c):
    m = d["modeles"][c["modele"]]
    if d["options"]["fond"] != "carte":
        return "#ffffff"
    if m.get("fond"):
        return m["fond"]
    img = _image_carte(d, c)
    if not img:
        return "#ffffff"
    cle, fonds = (img, m["_zone"]), d.setdefault("_fonds", {})
    if cle not in fonds:
        fonds[cle] = couleur_zone(img, m["_format"], m["_zone"])
    return fonds[cle]


# --- planche ---------------------------------------------------------------------------------------------------------
def _taille_bande(d, c):
    """Largeur, hauteur imprimées (mm) : la zone de texte, ou la carte entière, moins 0,5 mm."""
    m = d["modeles"][c["modele"]]
    l, h = m["_format"] if d["options"]["mode"] == "carte" else m["_zone"][2:]
    return l - RETRAIT, h - RETRAIT


def _toute_la_carte(m):
    return m["_zone"][2:] == m["_format"]


def _zone_texte(d, c, r):
    """Rectangle du texte (points) dans la bande posée en r."""
    m = d["modeles"][c["modele"]]
    if d["options"]["mode"] == "carte":
        x, y, l, h = m["_zone"]
        r = pymupdf.Rect(r.x0 + (x - RETRAIT / 2) * MM, r.y0 + (y - RETRAIT / 2) * MM,
                         r.x0 + (x - RETRAIT / 2 + l) * MM, r.y0 + (y - RETRAIT / 2 + h) * MM) & r
    return r, pymupdf.Rect(r.x0 + DEDANS * MM, r.y0 + DEDANS * MM, r.x1 - DEDANS * MM, r.y1 - DEDANS * MM)


def _placer(tailles):
    """Places des bandes sur des A4, en rangées : [(page, Rect)]. Les bandes arrivent groupées par taille."""
    out, page, x, y, rang = [], 0, MARGE, MARGE + TETE, 0
    for l, h in tailles:
        l, h = l * MM, h * MM
        if x > MARGE and x + l > A4.width - MARGE + 0.1:
            x, y, rang = MARGE, y + rang, 0
        if y > MARGE + TETE and y + h + ETIQUETTE > A4.height - MARGE + 0.1:
            page, x, y, rang = page + 1, MARGE, MARGE + TETE, 0
        out.append((page, pymupdf.Rect(x, y, x + l, y + h)))
        x, rang = x + l + GOUTTIERE, max(rang, h + ETIQUETTE)
    return out


def construire(d, sortie, langue="fr", ids=None, une_seule=False):
    """Écrit la planche ; → (état par carte, nombre de pages, cartes sans texte, rectangle de chaque carte)."""
    choix = [c for c in d["cartes"] if ids is None or c["id"] in ids]
    inconnus = set(ids or ()) - {c["id"] for c in d["cartes"]}
    if inconnus:
        fail(f"cartes inconnues : {', '.join(sorted(inconnus))}")
    vides = [c["id"] for c in choix if not (c.get(langue) or "").strip()]
    bandes = [(c, k + 1, n) for c in choix if c["id"] not in vides
              for n in [1 if une_seule else c["exemplaires"]] for k in range(n)]
    if not bandes:
        fail(f"rien à imprimer en « {langue} » (aucun texte, ou aucune carte choisie)")
    bandes.sort(key=lambda b: tuple(-v for v in _taille_bande(d, b[0])))  # même taille ensemble (tri stable)
    places = _placer([_taille_bande(d, c) for c, _, _ in bandes])

    etat, premiers, zones = {}, {}, []
    tampon = io.BytesIO()
    w = pymupdf.DocumentWriter(tampon)
    page, dev = -1, None
    for (c, _, _), (p, r) in zip(bandes, places):
        while page < p:
            if dev:
                w.end_page()
            dev, page = w.begin_page(A4), page + 1
        m = d["modeles"][c["modele"]]
        zone, t = _zone_texte(d, c, r)
        story, haut, taille, voulue, tient = composer(d, m, c[langue], langue, t.width, t.height)
        dy = {"top": 0, "bottom": t.height - haut}.get(m.get("valign"), (t.height - haut) / 2)
        # un texte qui déborde est coupé au bas de sa bande : il n'empiète pas sur ses voisines
        # hauteur large quand il tient (au plus juste, MuPDF retient les deux dernières lignes : veuves)
        reste, _ = story.place(pymupdf.Rect(t.x0, t.y0 + max(0, dy), t.x1, t.y1 + 500 if tient else t.y1))
        tient = tient and not reste
        story.draw(dev)
        zones.append(zone)
        if c["id"] not in etat:
            avis = []
            if not tient:
                avis.append("texte trop long : il déborde même en 6 pt")
            elif taille <= voulue - 0.5:
                avis.append(f"police réduite à {taille:g} pt (au lieu de {voulue:g})".replace(".", ","))
            if c.get("compromis"):
                avis.append(str(c["compromis"]))
            if c.get("verso"):
                avis.append("verso avec du texte, non traduit")
            if d["options"]["mode"] == "carte" and not _toute_la_carte(m) and not _image_propre(d, c):
                avis.append("carte entière : fond uni, car l'image du modèle est celle d'une autre carte" if _image_carte(d, c)
                            else "carte entière sans image de la carte : fond uni")
            etat[c["id"]] = {"taille": taille, "deborde": not tient, "avis": avis}
            premiers[c["id"]] = (p, r)
    w.end_page()
    w.close()

    doc = pymupdf.open("pdf", tampon.getvalue())
    for (c, k, n), (p, r), zone in zip(bandes, places, zones):  # fonds glissés sous le texte, du dessus au dessous
        pg = doc[p]
        fond = _fond(d, c)
        if d["options"]["mode"] == "carte":
            # le texte occupe toute la carte : son image serait entièrement couverte
            img = None if _toute_la_carte(d["modeles"][c["modele"]]) else _image_propre(d, c)
            if fond != "#ffffff" or img:
                pg.draw_rect(zone, color=None, fill=_rgb(fond), overlay=False)
            if img:
                pg.insert_image(r, filename=img, keep_proportion=False, overlay=False)
        elif fond != "#ffffff":
            pg.draw_rect(r, color=None, fill=_rgb(fond), overlay=False)
        pg.draw_rect(r, color=FILET, width=0.25)  # trait de coupe
        nom = str(c.get("nom") or c["id"]) + (f"  ({k}/{n})" if n > 1 else "")
        _texte_ligne(pg, (r.x0, r.y1 + 6.4), nom, 5.5, r.width, d, c)
    titre = f"{d['jeu']} — cartes à glisser ({langue.upper()})"
    for n, pg in enumerate(doc):
        y = MARGE + 5
        _texte_ligne(pg, (MARGE, y), f"{titre} · imprimer à 100 % (taille réelle), papier 80 g · "
                                     f"page {n + 1} / {len(doc)}", 7, A4.width - 2 * MARGE - 60 * MM, d, None)
        x0, x1 = A4.width - MARGE - 50 * MM, A4.width - MARGE  # règle de contrôle : 5 cm
        pg.draw_line((x0, y), (x1, y), color=(0, 0, 0), width=0.4)
        for x in (x0, x1):
            pg.draw_line((x, y - 2.5), (x, y + 2.5), color=(0, 0, 0), width=0.4)
        pg.insert_text(((x0 + x1) / 2 - 8, y - 1.5), "5 cm", fontsize=6)
    doc.set_metadata({"title": titre, "creator": "regles-jeu"})
    # taille réelle par défaut dans l'aperçu d'impression (Edge, Chrome, Acrobat)
    doc.xref_set_key(doc.pdf_catalog(), "ViewerPreferences", "<</PrintScaling/None>>")
    doc.subset_fonts()
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    tmp = sortie + ".tmp"
    doc.save(tmp, garbage=4, deflate=True)
    pages = len(doc)
    doc.close()
    os.replace(tmp, sortie)
    return etat, pages, vides, premiers


def _texte_ligne(pg, point, t, taille, largeur, d, c):
    """Une ligne de texte (étiquette, titre), en Arial pour les accents ; coupée si elle dépasse."""
    p = _fichier(d, "arial.ttf")
    f = _fonte(p)
    if p and any(not f.has_glyph(ord(x)) for x in t):  # nom japonais…
        p = _fichier(d, "YuGothR.ttc") or p
        f = _fonte(p)
    while len(t) > 2 and f.text_length(t, taille) > largeur:
        t = t[:-2].rstrip(" …") + "…"
    pg.insert_text(point, t, fontsize=taille, color=(0.35, 0.35, 0.35), **(
        {"fontname": "Arial" if p.lower().endswith("arial.ttf") else "Cjk", "fontfile": p} if p else {}))


def rapport(d, etat, pages, vides, langue):
    n = sum(c["exemplaires"] for c in d["cartes"] if c["id"] in etat)
    print(f"{langue.upper()} : {len(etat)} cartes distinctes, {n} exemplaires, {pages} page(s) A4")
    for i, e in etat.items():
        if e["avis"]:
            print(f"  {'DÉBORDE' if e['deborde'] else 'COMPROMIS'} carte {i} : {' ; '.join(e['avis'])}")
    if vides:
        print(f"  sans texte {langue.upper()} (non imprimées) : {', '.join(vides)}")


# --- contrôle visuel -------------------------------------------------------------------------------------------------
def controle(d, sortie, langue, ids):
    """Chaque carte seule, puis avec sa bande : planches d'images à regarder (relecteur visuel)."""
    tmp = sortie + ".pdf"
    etat, _, _, premiers = construire(d, tmp, langue, ids, une_seule=True)
    src = pymupdf.open(tmp)
    cartes = [c for c in d["cartes"] if c["id"] in premiers]
    haut = 250
    larg = max(int(haut * m["_format"][0] / m["_format"][1]) for m in d["modeles"].values())
    cols = max(1, 1500 // (2 * larg + 30))
    par = cols * 4
    n = 0
    for debut in range(0, len(cartes), par):
        lot = cartes[debut:debut + par]
        doc = pymupdf.open()
        pg = doc.new_page(width=cols * (2 * larg + 30), height=((len(lot) - 1) // cols + 1) * (haut + 24))
        for i, c in enumerate(lot):
            m = d["modeles"][c["modele"]]
            k = haut / m["_format"][1]
            x, y = (i % cols) * (2 * larg + 30) + 8, (i // cols) * (haut + 24) + 16
            l = m["_format"][0] * k
            img = _image_carte(d, c)
            for j in range(2):
                r = pymupdf.Rect(x + j * (larg + 6), y, x + j * (larg + 6) + l, y + haut)
                if img:
                    pg.insert_image(r, filename=img, keep_proportion=False)
                pg.draw_rect(r, color=(0.6, 0.6, 0.6), width=0.5)
            zx, zy, zl, zh = (0, 0, *m["_format"]) if d["options"]["mode"] == "carte" else m["_zone"]
            q, b = premiers[c["id"]]
            dr = pymupdf.Rect(r.x0 + (zx + RETRAIT / 2) * k, r.y0 + (zy + RETRAIT / 2) * k,
                              r.x0 + (zx + zl - RETRAIT / 2) * k, r.y0 + (zy + zh - RETRAIT / 2) * k)
            pg.draw_rect(dr, color=None, fill=(1, 1, 1))
            pg.show_pdf_page(dr, src, q, clip=b, keep_proportion=False)
            pg.insert_text((x, y - 4), f"{c['id']}{' *' if etat[c['id']]['avis'] else ''}", fontsize=10)
        n += 1
        racine, ext = os.path.splitext(sortie)
        nom = sortie if n == 1 else f"{racine}-{n}{ext}"
        pg.get_pixmap(dpi=96).save(nom)
        print(f"contrôle -> {nom}")
        doc.close()
    src.close()
    os.remove(tmp)
    return etat


def vignettes(pdf, premiers, dossier):
    """Image de chaque bande (nom du fichier : numéro d'ordre), pour l'app ; → {id: fichier}."""
    os.makedirs(dossier, exist_ok=True)
    out = {}
    with pymupdf.open(pdf) as doc:
        for i, (cid, (p, r)) in enumerate(premiers.items()):
            nom = f"b{i}.png"
            doc[p].get_pixmap(clip=r, dpi=220).save(os.path.join(dossier, nom))
            out[cid] = nom
    return out


# --- photos ----------------------------------------------------------------------------------------------------------
def _format(t):
    m = re.fullmatch(r"\s*([\d.,]+)\s*[x×]\s*([\d.,]+)\s*", t or "")
    if not m:
        fail("--format 54x80 (largeur x hauteur de la carte, en mm) attendu")
    return tuple(float(v.replace(",", ".")) for v in m.groups())


def _pixmap(photo):
    """Photo droite (orientation de l'appareil appliquée), en RVB."""
    if not os.path.isfile(photo):
        fail(f"image introuvable : {photo}")
    with pymupdf.open(photo) as doc:  # ouverte comme un document : l'orientation EXIF est appliquée
        r = doc[0].rect
        brut = pymupdf.Pixmap(photo)
        k = max(brut.width, brut.height) / max(r.width, r.height)
        return doc[0].get_pixmap(matrix=pymupdf.Matrix(k, k), alpha=False)


def vue(photo, sortie, cote):
    p = _pixmap(photo)
    with pymupdf.open(photo) as doc:
        k = cote / max(doc[0].rect.width, doc[0].rect.height)
        v = doc[0].get_pixmap(matrix=pymupdf.Matrix(k, k), alpha=False)
    v.save(sortie)
    print(f"{sortie} ({v.width} × {v.height} ; photo : {p.width} × {p.height})")


def _homographie(dest, src):
    """Coefficients de la perspective qui envoie 4 points dest sur 4 points src (système 8 × 8, pivot de Gauss)."""
    a = []
    for (x, y), (u, v) in zip(dest, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y, u])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y, v])
    for i in range(8):
        p = max(range(i, 8), key=lambda r: abs(a[r][i]))
        if abs(a[p][i]) < 1e-9:
            fail("les quatre coins ne forment pas une carte")
        a[i], a[p] = a[p], a[i]
        a[i] = [v / a[i][i] for v in a[i]]
        for r in range(8):
            if r != i:
                f = a[r][i]
                a[r] = [v - f * w for v, w in zip(a[r], a[i])]
    return [r[8] for r in a]


def redresser(photo, coins, sortie, format_, cote_vue):
    p = _pixmap(photo)
    try:
        pts = [tuple(float(v) for v in c.split(",")) for c in coins.split()]
        assert len(pts) == 4 and all(len(c) == 2 for c in pts)
    except (ValueError, AssertionError):
        fail("quatre coins « x,y » séparés par des espaces (haut gauche, haut droit, bas droit, bas gauche)")
    k = max(p.width, p.height) / cote_vue if cote_vue else 1
    pts = [(x * k, y * k) for x, y in pts]
    H = 840
    L = round(H * format_[0] / format_[1])
    a, b, c, dd, e, f, g, h = _homographie([(0, 0), (L, 0), (L, H), (0, H)], pts)
    s, st, n, W, HH = p.samples, p.stride, p.n, p.width - 1, p.height - 1
    out = bytearray(L * H * 3)
    o = 0
    for y in range(H):
        for x in range(L):
            z = g * x + h * y + 1
            u = min(max((a * x + b * y + c) / z, 0), W - 0.001)
            v = min(max((dd * x + e * y + f) / z, 0), HH - 0.001)
            iu, iv = int(u), int(v)
            fu, fv = u - iu, v - iv
            q = iv * st + iu * n
            for t in range(3):
                haut = s[q + t] * (1 - fu) + s[q + n + t] * fu
                bas = s[q + st + t] * (1 - fu) + s[q + st + n + t] * fu
                out[o + t] = int(haut * (1 - fv) + bas * fv)
            o += 3
    r = pymupdf.Pixmap(pymupdf.csRGB, L, H, bytes(out), False)
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    r.save(sortie, **({"jpg_quality": 85} if sortie.lower().endswith((".jpg", ".jpeg")) else {}))
    print(f"{sortie} ({L} × {H})")


def _garder_symbole(alpha):
    """Efface les petites taches (bout d'une lettre voisine, grain de la photo) : reste le symbole, et ses morceaux."""
    h, l = len(alpha), len(alpha[0])
    vus, taches = set(), []
    for y in range(h):
        for x in range(l):
            if alpha[y][x] <= 60 or (y, x) in vus:
                continue
            pile, t = [(y, x)], []
            vus.add((y, x))
            while pile:
                b, a = pile.pop()
                t.append((b, a))
                for q in ((b - 1, a), (b + 1, a), (b, a - 1), (b, a + 1)):
                    if 0 <= q[0] < h and 0 <= q[1] < l and q not in vus and alpha[q[0]][q[1]] > 60:
                        vus.add(q)
                        pile.append(q)
            taches.append(t)
    grand = max(map(len, taches))
    for t in taches:
        if len(t) < 0.15 * grand:
            for y, x in t:
                alpha[y][x] = 0


def symbole(carte, zone, sortie, format_):
    """Symbole découpé d'une carte, fond clair rendu transparent (le symbole garde sa couleur)."""
    p = _pixmap(carte)
    kx, ky = p.width / format_[0], p.height / format_[1]
    x0, y0, x1, y1 = (float(v) for v in zone.split(","))
    X0, Y0, X1, Y1 = int(x0 * kx), int(y0 * ky), int(x1 * kx), int(y1 * ky)
    if not (0 <= X0 < X1 <= p.width and 0 <= Y0 < Y1 <= p.height):
        fail(f"zone hors de la carte ({format_[0]:g} × {format_[1]:g} mm)")
    px = [[p.pixel(x, y) for x in range(X0, X1)] for y in range(Y0, Y1)]
    bord = px[0] + px[-1] + [r[0] for r in px] + [r[-1] for r in px]
    fond = tuple(sorted(c[i] for c in bord)[len(bord) // 2] for i in range(3))
    ecart = lambda c: max(abs(c[i] - fond[i]) for i in range(3))
    plein = max(max(ecart(c) for c in r) for r in px)
    if plein < 30:
        fail("rien de visible dans cette zone")
    alpha = [[min(255, max(0, int((ecart(c) / plein - 0.2) / 0.45 * 255))) for c in r] for r in px]
    _garder_symbole(alpha)
    ys = [i for i, r in enumerate(alpha) if max(r) > 100]
    xs = [j for j in range(len(px[0])) if max(r[j] for r in alpha) > 100]
    forts = [c for r, al in zip(px, alpha) for c, v in zip(r, al) if v == 255]
    encre = tuple(sorted(c[i] for c in forts)[len(forts) // 2] for i in range(3)) if forts else (0, 0, 0)
    if max(encre) < 140 and max(encre) - min(encre) < 30:
        net = (26, 26, 26)  # noir de la carte, grisé par la photo : imprimé noir
    else:
        net = encre
    proche = lambda c: max(abs(c[i] - encre[i]) for i in range(3)) < 60
    uni = sum(map(proche, forts)) > 0.8 * max(1, len(forts))  # symbole d'une seule encre : sa couleur, nette
    out = bytearray()
    for y in range(ys[0], ys[-1] + 1):
        for x in range(xs[0], xs[-1] + 1):
            c, v = net if uni else px[y][x], alpha[y][x]
            out += bytes(int(t * v / 255) for t in c) + bytes([v])  # prémultiplié, comme MuPDF l'attend
    L, H = xs[-1] - xs[0] + 1, ys[-1] - ys[0] + 1
    q = pymupdf.Pixmap(pymupdf.csRGB, L, H, bytes(out), True)
    os.makedirs(os.path.dirname(os.path.abspath(sortie)), exist_ok=True)
    q.save(sortie)
    print(f"{sortie} ({L} × {H} px)")


# --- livraison -------------------------------------------------------------------------------------------------------
def livrer(d, quand_meme):
    """<Ludothèque>/_outils/<Jeu>/paste-up/cartes.json → <Ludothèque>/<Jeu>/<Jeu>_paste-up_FR.pdf (et _EN), index."""
    outils = os.path.dirname(d["_dossier"])
    jeu, racine = os.path.basename(outils), os.path.dirname(outils)
    if os.path.basename(racine) != "_outils" or os.path.basename(d["_dossier"]) != "paste-up":
        fail("cartes.json doit être dans <Ludothèque>/_outils/<Jeu>/paste-up/")
    ludo = os.path.dirname(racine)
    langues = [lg for lg in LANGUES if any((c.get(lg) or "").strip() for c in d["cartes"])]
    if not langues:
        fail("aucun texte traduit")
    faits = []
    for lg in langues:
        essai = os.path.join(d["_dossier"], f"_essai_{lg}.pdf")
        etat, pages, vides, _ = construire(d, essai, lg)
        rapport(d, etat, pages, vides, lg)
        faits.append((lg, essai, [i for i, e in etat.items() if e["deborde"]]))
    trop = [f"{lg.upper()} {i}" for lg, _, l in faits for i in l]
    if trop and not quand_meme:
        for _, essai, _ in faits:
            os.remove(essai)
        fail(f"texte trop long, à condenser avant de livrer : {', '.join(trop)}")
    os.makedirs(os.path.join(ludo, jeu), exist_ok=True)
    for lg, essai, _ in faits:
        dest = os.path.join(ludo, jeu, f"{jeu}_paste-up_{lg.upper()}.pdf")
        try:
            os.replace(essai, dest)
        except PermissionError:
            for _, e, _ in faits:
                if os.path.exists(e):
                    os.remove(e)
            fail(f"{os.path.basename(dest)} est ouvert dans un autre programme : le fermer, puis recommencer")
        print(f"cartes à glisser -> {dest} ({os.path.getsize(dest) / 1024:.0f} Ko)")
    indexer(ludo, jeu, outils, d)


TYPE = "cartes à glisser"


def indexer(ludo, jeu, outils, d):
    """Ligne du jeu dans _outils/LISEZMOI.md : « + cartes à glisser » ajouté au type d'un livret déjà traduit (le reste
    de sa ligne ne bouge pas), sinon une ligne neuve de ce seul type."""
    import datetime
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "traduire", "scripts"))
    import livrer as L  # la même table que les livrets
    index = os.path.join(ludo, "_outils", "LISEZMOI.md")
    texte = open(index, encoding="utf8").read() if os.path.isfile(index) else L.HEADER
    lignes = texte.rstrip("\n").split("\n")
    for i, l in enumerate(lignes):
        if l.startswith(f"| {jeu} |"):
            cols = [c.strip() for c in l.strip().strip("|").split("|")]
            if len(cols) == 6 and TYPE not in cols[3]:
                cols[3] += f" + {TYPE}"
                lignes[i] = "| " + " | ".join(cols) + " |"
            break
    else:
        notes = os.path.join(outils, "NOTES.md")
        ligne = (f"| {jeu} | {d.get('langue') or L.from_notes(notes, chr(76) + 'angue d.origine') or '?'} | "
                 f"{L.from_notes(notes, 'Éditeur') or '?'} | {TYPE} | "
                 f"{L.font_families(os.path.join(d['_dossier'], 'ff')) or '—'} | {datetime.date.today().isoformat()} |")
        table = [i for i, l in enumerate(lignes) if l.startswith("|")]
        lignes.insert(table[-1] + 1 if table else len(lignes), ligne)
    with open(index, "w", encoding="utf8") as f:
        f.write("\n".join(lignes) + "\n")
    print("index à jour")


# --- ligne de commande -----------------------------------------------------------------------------------------------
def main():
    a = sys.argv[1:]
    avec = ("--langue", "--cartes", "--etat", "--vignettes", "--apercu", "--format", "--vue")
    sans = ("--une-seule", "--quand-meme")
    opt = {}
    pos = []
    i = 0
    while i < len(a):
        if a[i] in avec and i + 1 < len(a):
            opt[a[i]] = a[i + 1]
            i += 2
        elif a[i] in sans:
            opt[a[i]] = True
            i += 1
        elif a[i].startswith("--"):
            fail(f"option inconnue ou incomplète : {a[i]}")
        else:
            pos.append(a[i])
            i += 1
    cmd, args = (pos[0], pos[1:]) if pos else (None, [])
    langue = opt.get("--langue", "fr").lower()
    if langue not in LANGUES:
        fail("--langue fr ou en")
    ids = {x.strip() for x in opt["--cartes"].split(",") if x.strip()} if "--cartes" in opt else None
    if cmd == "planche" and len(args) == 2:
        d = charger(args[0])
        etat, pages, vides, premiers = construire(d, args[1], langue, ids, "--une-seule" in opt)
        if "--vignettes" in opt:
            for cid, nom in vignettes(args[1], premiers, opt["--vignettes"]).items():
                etat[cid]["vignette"] = nom
        if "--etat" in opt:
            with open(opt["--etat"], "w", encoding="utf-8") as f:
                json.dump({"cartes": etat, "pages": pages, "vides": vides}, f, ensure_ascii=False)
        if "--apercu" in opt:
            with pymupdf.open(args[1]) as doc:
                for n, pg in enumerate(doc):
                    r, ext = os.path.splitext(opt["--apercu"])
                    pg.get_pixmap(dpi=80).save(opt["--apercu"] if n == 0 else f"{r}-{n + 1}{ext}")
        rapport(d, etat, pages, vides, langue)
        print(f"OK : {args[1]}")
    elif cmd == "livrer" and len(args) == 1:
        livrer(charger(args[0]), "--quand-meme" in opt)
    elif cmd == "controle" and len(args) == 2:
        controle(charger(args[0]), args[1], langue, ids)
    elif cmd == "vue" and len(args) in (2, 3):
        vue(args[0], args[1], int(args[2]) if len(args) == 3 else 1200)
    elif cmd == "redresser" and len(args) == 3:
        redresser(args[0], args[1], args[2], _format(opt.get("--format")), float(opt.get("--vue", 0)))
    elif cmd == "symbole" and len(args) == 3:
        symbole(args[0], args[1], args[2], _format(opt.get("--format")))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
