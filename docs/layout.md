# Cithare — Mise en page de la mélodie

Statut : décisions initiales prises le 2026-12-09 (voir « Décisions »). La notation elle-même est décrite
dans `exploratory_research/notation-cithare.md`.

## Le problème

La position **horizontale** de chaque note est imposée : c'est celle de sa
corde. Le seul degré de liberté, c'est la position **verticale** `y` de
chaque note. Il faut choisir ces `y` de façon à obtenir la partition la
**plus compacte possible** (idéalement une seule page), sans perdre en
lisibilité.

Les partitions faites à la main montrent que `y` **n'a pas à croître de façon
régulière**. Une note peut remonter au-dessus de la précédente pour occuper
un espace libre, tant que rien ne se chevauche (précision de l'utilisateur).

## Contraintes dures

1. **Notes** : les boîtes englobantes de deux notes ne se chevauchent pas. La
   boîte comprend la tête, la hampe, les crochets et le point.
2. **Segments** : le segment qui relie deux notes consécutives ne coupe aucun
   autre segment, sauf aux extrémités qu'ils partagent. Les flèches de saut
   rouges (reprises, coda, « pour finir ») ne sont **pas** concernées : elles
   peuvent croiser la mélodie.
3. **Segments contre notes** : un segment ne traverse aucune boîte de note,
   sauf celles de ses deux extrémités.
7. **Libellés d'accord** : aucun segment ne traverse un libellé, même ceux
   de ses deux extrémités, et un libellé ne chevauche ni une note ni un
   autre libellé. Ils sont placés **après** les notes (voir les marques
   ci-dessous).
4. **Zone utile** : chaque note reste entre l'en-tête et le bandeau, et à
   gauche de la ligne de découpe. Celle-ci est calculée à partir de la
   géométrie de l'instrument et de la corde la plus à gauche (voir
   `exploratory_research/notation-cithare.md`).
5. **Notes répétées** : deux notes consécutives sur la même corde
   s'empilent verticalement et sont reliées par un trait vertical.
6. **Éléments portés par un segment** : il doit rester assez de longueur pour
   les barres de mesure, les changements de mesure (2/4) et les indications
   de reprise.

## Critères souples (à pondérer)

- **Hauteur totale minimale** : c'est l'objectif principal.
- **Lecture fluide** : limiter les remontées et la pente des segments.
  **Non implémenté pour l'instant** : on ne l'ajoutera que si les rendus
  le demandent.
- **Espacement régulier** entre « lignes » successives du zigzag, quand cela
  ne coûte rien.
- **Libellés d'accords** placés à gauche ou à droite de la note selon la
  place disponible. C'est un deuxième degré de liberté discret par accord.

## Pistes d'algorithme

Les partitions sont petites : quelques centaines de notes au plus. On peut
donc se permettre des tests de collision géométriques en O(n²) sans index
spatial.

1. **Glouton « remonter au maximum »** : on place les notes dans l'ordre.
   Chaque note prend le `y` le plus haut (dans une fenêtre bornée par la note
   précédente moins la remontée maximale) qui respecte toutes les contraintes
   avec ce qui est déjà placé.
   - Avantages : simple, rapide, déterministe.
   - Risque : il se bloque dans des configurations où une note placée trop
     haut gêne la suite.
2. **Glouton avec anticipation (beam search)** : on discrétise `y`, par
   exemple en demi-millimètres. On garde les k meilleurs placements partiels
   selon la hauteur atteinte et une pénalité de lisibilité, et on avance note
   par note. C'est un bon compromis.
3. **Optimisation globale** : programmation linéaire en nombres entiers avec
   `y` discrétisés, ou recherche locale (recuit simulé) à partir de la
   solution gloutonne. On ne la sort que si les deux premières pistes ne
   suffisent pas.

Pour évaluer la compacité, on comparera la hauteur obtenue sur quelques
morceaux de référence, ressaisis à partir des exemples. Ces exemples ne sont
jamais committés.

## Décisions (2026-12-09)

1. **Algorithme** : glouton « remonter au maximum » (piste 1). On ne passe
   aux pistes 2 ou 3 que si la compacité ne suffit pas.
2. **Pente et remontée** : pas de limite pour l'instant. La fenêtre de
   recherche du glouton n'est bornée que par la zone utile. On ajoutera une
   limite si les rendus deviennent illisibles.
3. **Flèches de saut** : elles peuvent croiser la mélodie et sont exclues des
   tests de collision.
4. **Une seule page** : on suppose que le morceau tient sur une page. Changer
   de page n'est pas réaliste avec ce format, puisque la feuille est posée
   sous les cordes.
   - Si un morceau déborde, on écrit plus petit : on réduit la taille des
     notes, des libellés et des espacements verticaux minimaux.
   - L'écart entre cordes, lui, est fixé par l'instrument et ne change
     jamais.
   - Ce repli n'est pas implémenté pour l'instant. Un débordement est
     signalé comme une erreur.

## Implémentation (2026-12-09)

### Première version : glouton avec retour arrière (abandonnée)

On plaçait les notes dans l'ordre, chacune au plus haut. Deux problèmes
sont apparus :

- **Sans limite de remontée**, les notes repartaient en haut de la page dès
  qu'une zone était libre et atteignable sans croiser de trait.
- **Les poches.** Une note qui remonte peut entrer dans une poche fermée par
  les traits déjà tracés ; la suivante n'a alors plus aucune place. Sur des
  marches aléatoires de 60 notes, 10 graines sur 11 se bloquaient. Un
  retour arrière borné (redescendre la note précédente) les débloquait,
  mais le rendu restait peu compact.

### Version actuelle : compaction (`cithare.layout.compact`)

Idée de l'utilisateur.

1. **Départ trivial** : chaque note est placée sous la précédente, sa boîte
   sous celle de la précédente. Les y croissent strictement, donc chaque
   trait occupe sa propre tranche horizontale : aucun croisement, aucun
   trait à travers une boîte. Ce départ peut dépasser le bas de la page.
2. **Passes** : dans l'ordre de la mélodie, chaque note remonte au plus haut
   où **toute** la configuration reste valide, vérifiée contre toutes les
   autres notes, avant et après elle. Les passes se répètent jusqu'à un
   point fixe ou jusqu'à `Style.time_limit` (10 s).
3. **Vérification finale** : tout doit tenir au-dessus du bandeau, sinon
   c'est une erreur de débordement.

La configuration est valide à chaque étape : il n'y a plus d'impasse, et
plus besoin de retour arrière.

**Déplacement limité par passe** (heuristique de l'utilisateur). Si les
passes sont entièrement libres, les premières notes montent très haut et
laissent de longues diagonales vers les suivantes, encore en bas ; ces
diagonales font barrage, et deux graines débordaient de la page. Chaque
passe ne remonte donc une note que de 2 interlignes au plus
(`Style.max_move`). Une grande pente reste possible, si elle continue de
payer sur plusieurs passes. Au point fixe, des passes libres terminent.
(Un premier essai limitait seulement la première passe à 3 interlignes au
plus au-dessus de la note précédente : moins bon.)

Comparaison sur les marches aléatoires de 60 notes (bas de la dernière
boîte, en mm, page utile jusqu'à 287) :

| Graine | Glouton + retour arrière | Compaction libre | 1re passe limitée | 2 interlignes par passe |
|---|---|---|---|---|
| 1 | 222 | 174 | 174 | 174 |
| 2 | 182 | 113 | 113 | 113 |
| 4 | 274 | 333 (déborde) | 272 | 253 |
| 7 | 201 | 372 (déborde) | 189 | 161 |
| 10 | — | 177 | 176 | 167 |
| Moyenne (11 graines) | — | — | 181 | 176 |

**Accélérations** (positions identiques à chaque étape) :

- Préfiltre par boîtes englobantes : avant les tests exacts, on compare
  avec la boîte de ce qui bouge ; presque toute la page est écartée en
  quatre comparaisons.
- Bloquants mémorisés (idée de l'utilisateur) : un essai raté note ce qui
  l'a bloqué, ramené à des indices de notes (une boîte, c'est sa note ; un
  trait, ses deux extrémités ; plus les deux voisines, qui fixent les
  traits de la note). Si aucun n'a bougé depuis, l'essai est sauté : chaque
  hauteur échouerait de la même façon.

**Intervalles interdits.** Au lieu d'essayer les hauteurs une à une (pas de
0,25 mm), chaque obstacle donne directement l'intervalle de hauteurs qu'il
interdit à la note :

- boîte contre boîte : recouvrement vertical ;
- trait existant contre les boîtes de la note : plage de hauteurs du trait
  dans la bande verticale de chaque boîte ;
- trait de la note (depuis une voisine fixe) contre un obstacle : l'ombre
  de l'obstacle vue depuis la voisine, projetée sur la corde de la note.
  Pour un obstacle convexe, c'est un intervalle, atteint aux sommets.

On prend la plus haute hauteur hors de leur union, puis les tests exacts
la revérifient (filet de sécurité). Un déplacement de moins d'un pas
(0,25 mm) est ignoré : sinon les voisines avancent de quelques centièmes à
chaque passe, pendant des centaines de passes.

**Trajet.** Le départ empile les notes (65 cm pour El Condor Pasa) et la
limite par passe imposait plus de 100 passes pour les remonter. Une
première phase les remonte donc d'un coup, chacune restant au moins un
interligne sous la précédente (`Style.approach_drop`). Mesuré sur quatre
morceaux (somme des bas) : laisser monter les notes pendant ce trajet est
nettement moins bon (4,4 mm au-dessus : 953 mm ; 22 mm : 1 244), un
escalier descendant serré est le meilleur (865 mm, contre 878 sans cette
phase), et le plus rapide.

**Arrêt dès que ça rentre** (demande de l'utilisateur). Compacter plus que
la page ne sert à rien, et l'espace aide la lecture : on vérifie après le
départ, puis après chaque passe, et on s'arrête dès que tout tient
au-dessus du bandeau. Un court morceau reste donc l'escalier de départ ;
un long est tassé en haut et reste aéré en bas (l'escalier du trajet).
Essayé avant : chercher par dichotomie la plus grande marge autour des
boîtes qui tient encore ; ça remplissait la page de façon uniforme mais
coûtait jusqu'à 6 mises en page (6 s), et la marge n'est pas forcément le
bon levier de lisibilité.

**Les notes aérées d'abord** (idée de l'utilisateur). Avec l'arrêt dès
que ça rentre, des passes de haut en bas laissent le haut tassé et le bas
aéré : les premières notes partent presque à leur place et la gagnent en
quelques passes, les dernières partent 20 à 30 cm sous la page. Ni un
ordre aléatoire ni des pas plus petits n'y changent rien (essayés). On
remonte donc d'abord la note la plus éloignée, verticalement, de celle
qui la précède (file de priorité), de 4,4 mm au plus à la fois, jusqu'à
ce que tout rentre ; une note bloquée attend qu'un de ses bloquants bouge.
Les plus grands écarts se réduisent d'abord : l'espace se répartit sur la
page, et les longues diagonales se raréfient (Moon River, Yesterday).
0,2 à 1,3 s par morceau. Essayé avant : choisir la note qui a le plus de
place au-dessus d'elle ; même idée, mais calculer cette place sur toute la
hauteur coûtait trop (10 s sans finir Moon River). Les passes restent en
renfort si la file ne suffit pas.

Hypothèse de l'utilisateur, à vérifier : ce qui rend lisible, c'est que
des notes proches dans le temps soient proches sur la page.

### Recuit simulé (`cithare.layout.anneal`)

Énergie de lisibilité proposée par l'utilisateur (première heuristique,
amenée à changer), longueurs en mm :

- dépassement sous la page utile : très pénalisé (`Energy.overflow`) ;
- hauteur de page utilisée : bonus (`Energy.used`) ;
- longueur du trait de la mélodie : pénalisée (`Energy.distance`), d'un
  poids proche du bonus, pour ne pas créer de longues lignes juste pour
  remplir la page ;
- croisements (deux traits, un trait dans une boîte, deux boîtes) : très
  pénalisés (`Energy.violation`), mais moins que le dépassement. S'il le
  faut pour rentrer, on accepte des croisements : il y a toujours une
  sortie (avec un avertissement).

- glyphe moins bon que le préféré (soupir couché plutôt que droit) :
  pénalisé (`Energy.fallback_glyph`, 30 mm de trait par rang).

La compaction aussi ne prend un glyphe moins bon que s'il fait monter la
note d'au moins 10 mm (`Style.fallback_gain`) : sinon le recuit hérite de
soupirs couchés qu'il ne peut pas redresser (redresser demande de la place
qu'aucun mouvement isolé ne libère). Plus aucun soupir couché sur les
morceaux de test.

Mouvements : une note (ou une mesure entière) monte ou descend d'une
quantité aléatoire qui diminue avec la température, ou change d'option.
Le bandeau, la ligne de coupe et les bords restent des limites strictes.
Métropolis, refroidissement géométrique, graine fixe. Les variations
d'énergie sont calculées localement. Le recuit part du résultat de la
compaction : 1,3 à 4,5 s par morceau. Les traits deviennent plus
horizontaux.

**Blocs** (idée de l'utilisateur). Quand plus aucune note ne bouge seule,
on essaie de remonter d'un seul tenant, depuis chaque début de mesure :
tout jusqu'à la fin, sinon la phrase (`Style.phrase`, 4 mesures : les
fichiers ne marquent pas les phrases), sinon la mesure. L'intérieur du
bloc ne change pas ; on ne vérifie que le bloc contre le reste et ses deux
traits de liaison. Essayés à chaque passe, les blocs ralentissaient (3 s
au lieu de 0,9 s pour Moon River) et menaient parfois à un moins bon
résultat (231 mm au lieu de 215) ; au point fixe, ils ne coûtent presque
rien et débloquent parfois (Scarborough Fair : 227 → 216 mm).

Mesures sur des transcriptions Wikifonia (`exemples/abc/`, non committés ;
transposées pour commencer au Do4 de l'instrument) :

| Morceau | Événements | Temps | Bas |
|---|---|---|---|
| Scarborough Fair | 71 | 1,0 s | 216 mm |
| Moon River | 89 | 1,1 s | 215 mm |
| Yesterday | 100 | 0,9 s | 250 mm |
| El Condor Pasa | 133 | 0,6 s | 200 mm |
| La vie en rose | 134 | 3 s | déborde (note 110) |
| The Sound of Silence (4 couplets) | 274 | 10 s (limite) | déborde |

Une marche de 120 notes tient sur les deux tiers de la page, en 3,6 s.

**Remontée** : pas de limite par défaut (`Style.max_rise = None`). Selon
l'utilisateur, remonter beaucoup n'est pas un problème tant que ça ne crée
pas de blocage. La limite reste disponible comme paramètre.

Autres choix :

- Un silence n'a pas de corde : il se place à mi-chemin entre les notes
  qui l'entourent, et le trait de la mélodie passe par lui.
- Pour le soupir, la version droite est essayée avant la version couchée,
  à chaque hauteur.
- Calcul en `float` (mm) dans `cithare.layout.geometry` ; tests de collision
  en O(n²) par position essayée.

### Temps de calcul (2026-12-10)

Avant ce réglage, le recuit prenait les deux tiers du temps (300 essais
par note), la compaction le reste. Elle est rapide par remontée
(0,1 ms) mais en fait des milliers : la disposition empilée de départ
descend à 845 mm (Moon River) ou 1050 mm (Yesterday) pour une page qui
s'arrête à 287 mm, et chaque pas est limité à 4,4 mm. Essais :

- arrêter la compaction à 50 mm de la page et laisser le recuit finir :
  3 morceaux sur 4 débordent, le recuit affine mais ne déplace pas un
  morceau entier ;
- de grands pas d'abord, divisés par deux à chaque passe jusqu'à 4,4 mm :
  une seconde gagnée au mieux, mais Yesterday déborde, et plus les
  premiers pas sont grands, pire c'est ;
- 150 essais de recuit par note au lieu de 300 : 30 à 40 % de temps en
  moins, mélodie environ 1 % plus longue. Retenu.

### Marques ajoutées après la mise en page (`cithare.layout.marks`)

Les barres de mesure (et, plus bas, les reprises) se placent une fois les
notes fixées ; elles ne déplacent jamais rien et n'entrent pas dans les
tests de collision des notes.

**Libellés d'accord (2026-12-10).** Ils ne comptent pas dans le
placement des notes : chacun se place ensuite près de sa note, à la
position la plus proche (centre du libellé au point de la note) qui ne
touche ni glyphe, ni segment, ni libellé déjà placé, et reste dans la
page : à droite ou à gauche, au niveau de la tête, ou de plus en plus
au-dessus ou au-dessous, plus ou moins loin (`marks.chord_labels`).
Faute de place libre, celle qui touche le moins, avec un avertissement.

Trois façons essayées pour qu'aucun segment ne traverse un libellé, ce
que l'utilisateur préfère pourtant à un croisement de lignes :

| | Scarborough | Moon River | El Condor | Yesterday |
|---|---|---|---|---|
| libellé dans la boîte de la note, règle dure | 1980 mm, 2,1 s | 2668 mm, 3,2 s | 2494 mm, 4,1 s | 6 croisements, 6,3 s |
| règle souple (le recuit la pénalise) | 4 libellés barrés, 1,1 s | 2 barrés, 1,8 s | 2494 mm, 4,1 s | 3 barrés, 2,9 s |
| libellés placés après (retenu) | 1803 mm, aucun barré, 1,0 s | 2585 mm, 1,5 s | 2499 mm, 3,9 s | 1868 mm, aucun croisement, 2,4 s |

Placés après, les libellés ne touchent plus rien sur ces morceaux, chacun
reste plus près de sa note que de toute autre (6,6 mm au plus du point
de la note), et les notes, libres de leurs libellés, se tassent mieux.
La moitié des libellés de Yesterday quittent la position par défaut.

**Barres de mesure.** Un petit trait rouge en travers du segment de la
mélodie, perpendiculaire à lui (`notation-cithare.md`). Les événements
couvrent tout le temps (les silences comblent les trous), donc une barre
tombe au début d'un événement : elle va sur le segment qui arrive à cet
événement. Une position proportionnelle au temps la mettrait donc
toujours sur la tête de la note ; on la met sur la **partie visible** du
segment, entre la tête (ou le silence) de départ et celle d'arrivée, **le
plus près possible du milieu**. On essaie le milieu, puis de plus en
plus loin de part et d'autre (9 positions au plus), et on garde la
première qui ne touche rien : glyphes entiers avec hampes et crochets,
libellés d'accord, autres segments. Sinon, celle qui touche le moins de
choses, la plus proche du milieu à égalité. Un signe de
reprise est testé sur toute sa largeur. Au milieu fixe, les traits
touchaient une tête ou une hampe 14 fois sur 47 dans El Condor Pasa ;
il n'en reste presque plus (2026-12-10). Pas de barre au début du
morceau, ni dans le dernier événement.

**Reprises.** Elles ne sont pas dépliées : la partition est gravée telle
qu'écrite. Une barre de reprise remplace la barre de mesure au même
endroit, par les signes SMuFL ‖: et :‖ (rouges) tournés selon le segment,
les points du côté du passage répété ; :‖: si une fin et un début
tombent ensemble. Une reprise au tout début se dessine au-dessus de la
première note, une reprise à la toute fin sous la dernière : c'est le
« double trait rouge avec deux points sous la note de fin de reprise »
des exemples.

**Fins alternatives.** Le numéro (« 1. », « 2. ») s'écrit en rouge à côté
de la première note de chaque fin : à gauche, à droite, puis au-dessus ou
au-dessous, à la première place qui ne touche ni note, ni libellé, ni
trait, ni barre, et reste dans la page. Faute de place libre, il va là où
il touche le moins de choses, avec un avertissement. Pas de crochet de
volta : les exemples n'en ont pas, et il couperait la mélodie.

**Segno, coda, sauts.** Même placement que les numéros de fin, en rouge :
le segno (𝄋) et la coda (⊕, glyphes SMuFL) à côté de la note qu'ils
marquent ; les sauts écrits (« D.C. al Fine », « D.S. al Coda »,
« Fine », « To Coda » suivi de ⊕) à côté de la note **après** laquelle on
saute. Le texte est repris tel qu'écrit dans la partition, sans
traduction. Les flèches de saut en pointillés des exemples ne sont pas
dessinées. Lecture : music21 ne les reconnaît qu'en MusicXML (`<segno/>`,
`<coda/>`, mots comme « D.C. al Fine ») ; en ABC, `S`, `O`, `!segno!`,
`!coda!`, `!D.C.!`, `!fine!` et les annotations `"^D.C."` sont perdus à
la lecture.

### Position de la feuille et encart des accords (2026-12-10)

Par défaut, la note la plus aiguë tombe sur l'avant-dernière corde de la
feuille (`RIGHT_MARGIN` : la dernière est au bord de la page, sans place
pour un crochet ou une étiquette), sans descendre sous la corde la plus
grave de l'instrument. Les notes n'y gagnent aucune place (chaque corde
garde sa longueur), mais les cordes inutilisées à gauche sont longues :
le haut à gauche n'est plus coupé, place pour le titre et l'encart.

L'encart (`cithare.layout.legend`) liste les accords du morceau, dans
l'ordre des groupes de l'instrument, avec ce qu'ils demandent : corde à
baisser pour un mineur, cordes mélodiques, absent de l'instrument. Placé
en dernier, comme les étiquettes : premier emplacement libre en partant
du haut à gauche, sous le titre. Version complète (un accord par ligne)
si elle tient quelque part, sinon les accords seuls sur une ligne, sinon
rien (avertissement).

Pistes : d'autres ordres de passe (heuristiques), accélérer les tests de
collision si les morceaux réels sont lents, repli « écrire plus petit ».

### Triolets et autres n-olets (2026-12-16)

En notation classique, un triolet se signale par un « 3 » sur un crochet ou
une ligature au-dessus de ses trois notes. Ici, les notes d'un groupe
peuvent être loin l'une de l'autre sur la feuille : un crochet n'aurait pas
de sens. Un « 3 » sur la note du milieu ne marche pas non plus, car on
commence le groupe avant d'avoir vu cette note.

Décision : un petit chiffre (le nombre du n-olet, glyphes SMuFL `tupletN`, à
0,6 fois leur taille) sur **chaque** note ou silence du groupe. Il est à
gauche du haut de la hampe, le crochet étant à droite ; il est au-dessus de
la tête pour une ronde, et au-dessus du glyphe pour un silence. Il fait
partie de la boîte du symbole, donc la mise en page le garde dégagé. Sur une
croche, il tient dans le rectangle formé par la tête et la hampe, et ne
coûte aucune place.

Les notes d'un n-olet gardent leur durée réelle (1/3 de noire pour une
croche de triolet) et le rapport (3, 2) ; la valeur écrite s'en déduit. Elles
ne fusionnent jamais (liaisons, silences) : une fusion changerait le groupe.
Les n-olets imbriqués sont refusés.
