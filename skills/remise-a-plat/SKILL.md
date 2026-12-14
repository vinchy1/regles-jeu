---
name: remise-a-plat
description: Remet au propre et à plat des photos de feuilles (livret de règles plié, feuille gondolée, posée sur une table) et en fait un PDF propre, une page par photo — feuille trouvée sur la photo, redressée, mise à plat d'après les lignes de texte (plis, ondulations), ombres et plis effacés, papier blanc, couleurs imprimées gardées. À utiliser dès que l'utilisateur demande de nettoyer, redresser, remettre à plat ou « remettre au propre » des photos ou un scan de travers de règles ou de documents, ou d'en faire un PDF clean.
---

# Remise au propre et à plat de photos de feuilles

L'utilisateur parle français et ne touche pas aux scripts : réponds-lui en français, sans jargon.
Ce qu'il attend : un PDF où la feuille est **plate** (lignes de texte droites, marges verticales), blanche,
sans plan de travail ni ombres de plis, qui ressemble à un bon scan.

## Environnement
Python 3 avec numpy, pymupdf et **opencv-python-headless** ; lancer avec `-X utf8`. Si `import cv2` échoue,
demander à l'utilisateur de lancer lui-même `! <python> -m pip install opencv-python-headless` (une
installation lancée par l'agent peut être refusée).

Script : `<skill>/scripts/remise_a_plat.py` (utilise `aplanir.py` du même dossier). Dossier de la ludothèque
et rangement : ceux de la skill `traduire` (`references/dossiers.md`).

```
python -X utf8 remise_a_plat.py <sortie.pdf> <photo1> [<photo2> ...]
       [--format A4|A5|A3|letter|auto] [--dpi 200] [--coins "x,y;x,y;x,y;x,y|..."]
       [--sans-aplanir] [--debug <dossier>]
```
- Photos : jpg, png… ou un PDF (chaque page traitée comme une photo). Une page de sortie par photo, dans
  l'ordre donné (recto puis verso).
- `--format` : A4 par défaut. `auto` : A4 ou letter selon les proportions mesurées, sinon les proportions
  de la feuille. Une photo ne donne pas la taille : pour un livret A5, le dire (`--format A5`).
- `--coins` : seulement si la détection automatique échoue — 4 coins approchés par photo (haut-gauche,
  haut-droit, bas-droit, bas-gauche, en pixels de la photo), photos séparées par `|`, `auto` pour garder la
  détection sur une photo.
- `--sans-aplanir` : pas de mise à plat par le texte (page sans texte : photo, carte, plateau).
- `--debug` : images de contrôle `pageN_bords.png` (bords trouvés en rouge, coins en vert) et
  `pageN_lignes0.png` (lignes de texte repérées).

## Méthode
1. **Regarder les photos** : une vue réduite de chacune (≈ 900 px de côté). Repérer l'ordre (recto / verso),
   le format probable, ce qui gêne (plis, reflets, fond clair proche du papier, coin écorné).
2. **Lancer** avec `--debug` dans le dossier de travail temporaire, sortie provisoire au même endroit.
   Le journal donne par photo : coins, format, nombre de lignes et de marges repérées, **écart** moyen des
   lignes à l'horizontale avant / après (bon résultat : ≤ 1 px ; mauvais : > 1,5 px ou peu de lignes).
3. **Contrôler** :
   - `pageN_bords.png` : les points rouges suivent le bord de la feuille ? Sinon relancer avec `--coins`
     (relever les coins sur un zoom de la photo).
   - le PDF : une vue réduite des pages (≤ 60 dpi), puis 2 ou 3 **zooms** (90-110 dpi) là où les plis étaient
     les plus marqués : lignes droites, colonnes verticales, pas de bord de table, pas de zone déformée
     (dessins étirés). Un défaut localisé → le signaler plutôt que tout reprendre.
4. **Livrer** : sauf autre demande, `<nom>_propre.pdf` à côté des photos (sans écraser un fichier existant
   sans accord). Résumer : fichier, nombre de pages, ce qui a été corrigé, ce qui reste (voir Limites).

## Avant une traduction (skill `traduire`)
Photos d'un livret papier à traduire (déposées dans `A traduire/` ou données par l'utilisateur) : d'abord cette
skill, puis `traduire` sur le PDF propre, qui devient le livret d'origine.
- Nom : celui du livret (`<jeu>.pdf`, ex. `dungeon_5_tribes.pdf`), dans le même dossier que les photos ; les
  photos sont gardées et rangées dans le dossier du jeu avec le livret d'origine.
- Dans `_outils/<Jeu>/NOTES.md` (section « Sources ») : noter que le livret vient de photos remises à plat
  par cette skill, avec les noms des photos et la commande lancée (options, `--coins` éventuels), pour qu'un
  ami puisse refaire le même PDF.
- C'est un scan (`references/scan.md` de `traduire`) : grâce à la remise à plat, « recouvrir » donne un résultat
  propre (lignes droites, fond blanc uni) ; « recomposer » reste possible.

## Ce que fait le script
1. Feuille trouvée sur la photo (plus grande zone claire, canal le plus clair pour qu'un papier teinté
   compte), puis bords affinés sur le saut fond → papier, en suivant leurs courbes.
2. Redressement : homographie sur les 4 coins + correction des bords courbes.
3. Mise à plat (`aplanir.py`, 3 passes) : champ de déplacement sur une grille fine (un nœud tous les 40 px)
   pour que lignes de texte et filets deviennent horizontaux, débuts de lignes alignés et filets verticaux
   verticaux ; bords de page fixes. Lignes repérées au centre du corps des lettres (les jambages ne comptent
   pas). **Plis** : là où toute une rangée (pli horizontal) ou toute une colonne (pli vertical) de la grille
   casse net, le lissage y est relâché, pour que la correction plie au pli au lieu d'étaler la cassure sur les
   lignes voisines ; jamais un point isolé (sinon les mots sautilleraient).
4. Nettoyage : fond du papier estimé (fermeture morphologique) et divisé → plis et ombres effacés ; fond
   teinté (dégradé rose, mauve) estimé sur le canal le plus clair pour garder sa couleur ; encre et aplats
   sombres jamais éclaircis ; balance des blancs, niveaux, léger renfort de netteté ; restes du plan de
   travail dans les coins passés en blanc.
5. PDF : une image JPEG par page, 200 dpi par défaut.

## Limites (à dire à l'utilisateur quand elles se voient)
- La finesse reste celle de la photo ; un reflet efface le texte dessous (pâle, non récupérable).
- Une feuille très pliée perd souvent son encre le long des plis (lettres craquelées, coupées par un trait
  blanc) : c'est l'usure du papier, visible aussi au scanner, pas un défaut du nettoyage.
- Les traînées de pli peuvent rester très légèrement grises.
- Sans texte (illustration pleine page), seule la mise à plat par les bords s'applique.
- Fond aussi clair et lisse que le papier (table blanche) : détection difficile → `--coins`.

## Économiser les jetons
Pas de vue entière à plus de 60-80 dpi ; zooms ciblés (`clip=`) ; ne pas lire les scripts (tout est ci-dessus) ;
lire le journal plutôt que des images.
