# paste-up — skill du plugin regles-jeu

Traduit le **texte des cartes** d'un jeu et en fait des **cartes à glisser** : des bandes de papier à imprimer, découper
et glisser dans la sleeve, par-dessus la carte, sans rien coller.

Il suffit de demander à Claude Code « fais les cartes à glisser de Stich-Meister ». La skill trouve le texte, annonce le
format et le nombre de cartes, demande votre accord, traduit, puis range `<Jeu>_paste-up_FR.pdf` avec les livrets.

---

## Ce qu'elle fait
- **Trouve le texte**, dans cet ordre : un paste-up de fan sur BoardGameGeek, le livret de règles, des photos ou scans
  des cartes, un texte collé. Rien n'est inventé.
- **Traduit** en français (et en anglais si demandé), avec le vocabulaire du livret. Une carte en plusieurs exemplaires
  n'est traduite qu'une fois ; les symboles sont recopiés de la carte.
- **Adapte la police** au texte, jamais sous 6 pt ; les compromis sont signalés carte par carte.
- **Deux formats**, choisis par jeu, chacun avec sa propre zone de texte :
  - *bande* (par défaut) : seul le texte est couvert, l'illustration de la carte reste visible ;
  - *carte entière* : le texte occupe toute la carte, ou une zone plus petite (`zone_carte`) avec l'illustration autour.
    L'image d'une autre carte n'est jamais imprimée : sans image de la carte, le fond est uni.
- **Retouche quelques cartes seulement**, à la demande de l'app Règles de jeu : les autres cartes ne bougent pas.

## Installation
Le plugin `regles-jeu` et Python avec `pymupdf` et `fonttools` : voir le [README du plugin](../../README.md#installation).

## Imprimer
Feuilles A4 de papier 80 g, **à 100 %** (taille réelle) : la règle de 5 cm en haut de la planche doit mesurer 5 cm.
Couper sur le trait, puis glisser la bande dans la sleeve devant la carte.

## Corriger
Tout vient de `_outils/<Jeu>/paste-up/cartes.json`, seule référence. Une correction (texte, zone, exemplaires, image) refait
le PDF sans Claude, depuis l'app Règles de jeu ou avec `paste_up.py livrer`. Un texte corrigé à la main est gardé si la
skill repasse sur le jeu.

## Contenu
| Fichier | Rôle |
|---|---|
| `SKILL.md` | méthode suivie par Claude |
| `references/photos.md` | photos, scans et images de cartes : redresser, lire, recopier les symboles |
| `scripts/paste_up.py` | moteur : planches, livraison, images de contrôle, redressement, symboles |

## Limites connues
- Recto seulement : un verso avec du texte est signalé, pas traduit.
- Le format vient de BoardGameGeek ou du Game Market : à confirmer sur une vraie carte.
- La lecture des photos est relue à l'œil par Claude ; une carte illisible vous est demandée.
