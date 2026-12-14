# Dossiers, noms et index

Le `CLAUDE.md` de la ludothèque peut nommer autrement le dossier de dépôt ; ses chemins machine (python.exe…)
s'y notent aussi, pas dans la skill (dépôt git partagé).

- **dépôt** : les PDF à traduire sont déposés dans `<Ludothèque>/A traduire/`.
- **outils** : pendant le travail, tout ce qui sert au jeu va dans `<Ludothèque>/_outils/<Jeu>/` — jamais dans
  le dossier de dépôt ni dans le dossier du jeu. Après livraison il ne garde que `spec.py` (la traduction), les
  scripts, `ff/` (polices allégées) et `NOTES.md`.
- **livraison** : le PDF d'origine et `<nom>_FR.pdf` sont **déplacés** dans `<Ludothèque>/<Jeu>/` (créé si
  besoin) — `livrer.py` le fait. Les dossiers de jeu ne contiennent que les livrets et ce que l'utilisateur y a
  mis lui-même : ne rien y toucher d'autre, ne rien écraser sans demander.
- **index** : `<Ludothèque>/_outils/LISEZMOI.md`, une ligne par jeu (Jeu | Langue | Éditeur | Type |
  Polices | Date), tenue par `livrer.py`. Ne pas le lire en entier quand il est long : `grep -i` sur l'éditeur,
  la police ou la langue.
- **notes du jeu** : `_outils/<Jeu>/NOTES.md` (livrets, langue d'origine, éditeur, type, polices et leur origine,
  vocabulaire propre au jeu, choix et compromis, astuces du spec). Écrites à la main avant `livrer.py`, qui lit
  « Langue d'origine : » et « Éditeur : » pour l'index. Ne lire que celles des jeux proches.
- Livret déjà rangé dans `<Ludothèque>/<Jeu>/` (retraduction) : outils dans `<Ludothèque>/_outils/<Jeu>/`,
  reconnu par le dossier `_outils` voisin ; rien n'est déplacé.
- Livret seulement consultable en ligne (lien Google Drive sans téléchargement) : `en-ligne.md`.
- Sans dossier de dépôt (PDF posé ailleurs) : outils dans `_outils/<Jeu>/` à côté du PDF, rien n'est déplacé.

## Nom du fichier du livret (écriture non latine)
`preparer.py` refuse un livret nommé en japonais, chinois… ; relancer avec `--nom-fichier "<nom>"`, qui le renomme
sur place (le `_FR.pdf` en découle). Nom : le titre `<Jeu>` en lettres latines (titre anglais officiel s'il
existe, sinon la romanisation imprimée), puis les autres mots traduits en anglais (説明書, ルール, ルールブック →
`Rules` ; 正誤表 → `Errata` ; 拡張 → `Expansion` ; サマリー → `Summary`), en gardant langue, version et date
(`_JP`, `v1.2`) : `コスモショーファー_JP_Rule_v1.2.pdf` → `Cosmo Chauffeur_JP_Rule_v1.2.pdf`, `夜連_説明書.pdf` →
`Who follows me_Rules.pdf`. Noter l'ancien nom dans `NOTES.md` (« Sources » : « renommé en … »).

## Nom `<Jeu>`
Titre imprimé en lettres latines (titre anglais officiel ou romanisation pour un titre japonais, chinois…),
nettoyé pour Windows — `preparer.py` le fait :
- supprimer les virgules, les points d'exclamation et `\ / : * ? " < > |` (« After You, Betobeto-san » →
  « After You Betobeto-san », « Dune: Imperium » → « Dune Imperium ») ;
- garder accents, apostrophes, tirets et parenthèses ; une seule espace entre les mots, ni espace ni point final ;
- noms réservés de Windows (`CON`, `PRN`, `AUX`, `NUL`, `COM1`…, `LPT1`…) : ajouter « (jeu) ».
Si un dossier du jeu existe déjà (autre édition, extension, nom choisi par l'utilisateur), s'en servir tel quel
(passer ce nom à `preparer.py`). S'il est renommé après coup : relancer `livrer.py` n'est pas utile, mettre à
jour `SRC` dans `spec.py`, la ligne d'index et `NOTES.md`.

**Extension** (couverture, texte qui renvoie au jeu de base, fiche BoardGameGeek en `/boardgameexpansion/`) :
- le jeu de base n'a pas de dossier dans la ludothèque : `<Jeu> - <Extension>`, le « : » du titre devenant « - »
  (« Heaven & Ale: Kegs & More » → « Heaven & Ale - Kegs & More »). Jamais le nom du jeu de base seul : l'extension
  passerait pour lui (catalogue, fiche BoardGameGeek), et sa place serait prise le jour où il arrive ;
- le jeu de base a déjà son dossier : s'en servir, comme ci-dessus ;
- dans les deux cas, `NOTES.md` : le dire dans « Sources », avec le lien BoardGameGeek **de l'extension** (pas celui
  du jeu de base).
**Mode solo, variante, FAQ, scénarios… d'un jeu qui a déjà son dossier** (ex. le Mautoma, mode solo de fan de
The Great Zimbabwe) : ce n'est pas un jeu à part, ses livrets vont **dans le dossier du jeu de base**, mais ses
outils restent à part, un livret par dossier d'outils :
- outils : `_outils/<Jeu> - <Mode>` (« The Great Zimbabwe - Mautoma ») — passer ce nom à `preparer.py` ;
- dans leur `NOTES.md`, deux lignes, avant `livrer.py` :
  `- Dossier du jeu : <Jeu>` (dossier existant : `livrer.py` y livre au lieu de créer `<Jeu> - <Mode>/`) et
  `- Nature : mode solo` (ou `variante`, `FAQ`, `scénarios`, `aide de jeu`… : l'app le range dans « Autres
  documents » et ne s'en sert pas comme règles du jeu) ;
- la ligne d'index garde le nom des outils. L'app rattache ces livrets au jeu par la ligne `SRC` de `spec.py`.
Une **extension** vendue à part (fiche BoardGameGeek à elle) n'est pas concernée : voir ci-dessus.
`preparer.py` signale « EXTENSION ? » quand le texte parle plusieurs fois d'une extension et du jeu de base. C'est
un indice (une règle de base peut citer ses extensions) : vérifier sur la planche. Nom à corriger : supprimer le
dossier d'outils que `preparer.py` vient de créer (il n'y a rien d'autre dedans), puis le relancer avec le bon nom.
