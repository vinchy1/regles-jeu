# Photos et scans de cartes

- **Demander** (photos de l'utilisateur) : cartes à plat, bien éclairées, sans reflet, hors de leur sleeve si possible,
  plusieurs par photo, téléphone au-dessus et à l'horizontale. Les ranger dans `_outils/<Jeu>/paste-up/photos/` le temps
  du travail (supprimées à la livraison : elles pèsent, et la ludothèque est synchronisée).
- **Images de BoardGameGeek** : `https://api.geekdo.com/api/images?ajax=1&gallery=all&nosession=1&objectid=<id>&objecttype=thing&pageid=1&showcount=50&size=thumb&sort=hot`
  (liste : `imageid`, `caption`), puis `https://api.geekdo.com/api/images/<imageid>` (adresse du fichier d'origine :
  `images.original.url`). Sans clé. Les légendes « cards », « rule cards »… d'abord. Les images servent à lire le texte
  et à situer la zone, pas à être diffusées.
- **Redresser** : `paste_up.py vue "<photo>" vue.png 1200`, regarder `vue.png`, relever les quatre coins de chaque carte
  (à l'arrondi près : prolonger les bords droits), puis
  `paste_up.py redresser "<photo>" "x,y x,y x,y x,y" "images/<id>.jpg" --format 54x80 --vue 1200`.
  Cartes nombreuses : un script qui boucle sur la liste des coins. Vérifier sur `controle` que les bords sont droits.
  Plusieurs modèles identiques : une carte redressée par modèle suffit si la photo est mauvaise.
- **Lire** : `ocr.py "<photo>" ja zones.py` (langues installées : `ocr.py --langues`), puis **relire chaque carte à l'œil**.
  Un caractère douteux : zoom sur la carte. Illisible : le demander, ne pas deviner.
- **Symboles** : `paste_up.py symbole "images/<id>.jpg" x0,y0,x1,y1 symboles/pique.png --format 54x80`, zone serrée (le plus
  petit rectangle qui contient tout le symbole, sans lettre voisine), sur la carte la plus nette. Trop flou à l'arrivée
  (moins de 40 px de haut) : caractère de « Segoe UI Symbol » (♠ ♥ ♦ ♣) rendu en image, à la couleur de la carte.
- **Fond « couleur de la carte »** : prélevé sur l'image. Une photo tire souvent sur le rose ou le gris : fixer « fond » dans
  le modèle si la teinte ne convient pas (une carte blanche photographiée reste blanche : « #ffffff »).
