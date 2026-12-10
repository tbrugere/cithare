# Réharmonisation (piste, non implémentée)

Si on l'implémente, elle sera **désactivée par défaut** (option).

## Ce que font les partitions d'exemple

- Les accords absents de l'instrument n'y apparaissent pas : l'adaptateur
  choisit une tonalité où presque tout tombe sur les groupes, puis
  remplace le reste par des accords voisins (Yesterday en G n'a que G,
  Em, C, D, A ; Moon River n'a ni Bm ni B).
- Quand rien ne convient, l'accord est remplacé par deux notes rouges sur
  les cordes mélodiques, reliées par un « + », avec une mention qui dit
  qu'elles remplacent l'accord.
- Une fondamentale en majeur et en mineur (A et Am dans Moon River) n'est
  pas résolue : seul le mineur est expliqué dans l'encadré.

## Algorithme envisagé

Après la transposition, et seulement pour les accords qui restent
absents (fondamentale hors des groupes ; septièmes déjà simplifiées).

Candidats : les accords jouables sans changer l'accordage décidé. Un
groupe déjà joué en majeur ne propose que son majeur, un groupe déjà
joué en mineur que son mineur, un groupe libre les deux. Pas de nouveau
conflit majeur/mineur.

Classement :

1. notes en commun avec l'accord d'origine (Bm → G ou D : deux sur
   trois) ;
2. durée des notes de mélodie, pendant l'accord, qui appartiennent au
   candidat (départage G et D pour Bm) ;
3. accord déjà présent dans le morceau.

Seuil : au moins deux notes en commun, sinon l'accord reste absent
(avertissement ; plus tard, notes de remplacement rouges). B (B D# F#)
n'a qu'une note en commun avec chaque accord de la cithare 6/4.

Affichage : l'étiquette montre l'accord joué ; un avertissement par
remplacement (« Bb → Dm ») ; éventuellement, l'encart rappelle l'accord
d'origine (« Dm (pour Bb) »).
