# Brass : Birmingham – aide de jeu

- Source : `aide-de-jeu/aide.html` (A4, 3 pages), avec les pictos tirés de la règle française officielle
  (`aide-de-jeu/pictos/`) et les polices Cinzel et EB Garamond (`aide-de-jeu/polices/`).
- PDF : `Brass Birmingham/Brass_Birmingham_aide-de-jeu_FR.pdf`, imprimé depuis Chromium
  (Playwright : `page.pdf({format:'A4', printBackground:true, preferCSSPageSize:true})`).
- Dans le HTML, `:charbon:`, `:fer:`, `:biere:`, `:liaison:`, `:ere-canal:`, `:ere-rail:`… sont remplacés par leur picto.
- Contenu repris de l'aide de jeu de DCDP, réorganisé et vérifié sur la règle. Corrections apportées :
  une double liaison ferroviaire coûte 2 charbons (et non 1) ; la bière vient de plusieurs Brasseries (et non
  « Usines ») ; la première construction n'importe où vaut si le joueur n'a aucune tuile à lui ; pas de revenu
  à la dernière manche ; ajout des Fermes-Brasseries, des bonus de bière des Marchands et de la légende des pictos.
