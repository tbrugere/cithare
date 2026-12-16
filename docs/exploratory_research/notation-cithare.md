# Notation des partitions pour cithare à accords

Date : 2026-12-09

Description du format, tirée des partitions d'exemple du dossier `exemples/`.
Ce dossier contient des œuvres sous droits : il est dans `.gitignore` et ne doit
jamais être committé. Ce document décrit le format sans en reproduire le contenu.

## Principe

La cithare à accords se joue à deux mains :

- une main joue les **accords** : des groupes de cordes préaccordés, joués d'un
  balayage ;
- l'autre main joue la **mélodie**, corde par corde.

La partition est une feuille glissée **sous les cordes**. Elle n'utilise pas de
portée : la **position horizontale** d'une note est celle de la corde à pincer,
juste au-dessus. Lire la partition revient à suivre un chemin qui relie les
notes dans l'ordre.

## Anatomie d'une page (A4 portrait)

### Cordes de mélodie

- Des **lignes verticales grises**, une par corde, régulièrement espacées.
  Les exemples en montrent environ 24, une par demi-ton (échelle chromatique).
- Un **bandeau en bas de page** donne le nom de chaque corde, en français
  (Do, Do#, Ré…) et en anglais (C, C#, D…).
  - Les dièses ont une case grise, les naturelles une case blanche, comme sur
    un clavier.
  - Le Si est noté « H B », à l'allemande et à l'anglaise.
- **La note la plus basse varie** selon la partition (Do, Ré ou Ré#).
  Hypothèse : la feuille est décalée pour que la tonalité tienne sur
  l'instrument.
- **Trait vertical épais à gauche** : il repère la **corde la plus à gauche
  de la partition**. C'est en général le Do, mais certains exemples
  commencent à Ré ou Ré#. Ce n'est pas le repère pour caler la feuille.
  - Quand la partition commence plus haut que Do, la ligne de découpe doit
    être déplacée d'autant. Sinon, une fois la feuille calée, les notes ne
    tomberaient plus sous les bonnes cordes (confirmé par l'utilisateur).
- **Grande lettre rouge à gauche** (« D », « E ») : contrairement aux autres
  lettres rouges, qui sont des accords, celle-ci **nomme la corde du trait
  épais**. Il n'y a pas de lettre quand le trait est sur Do, qui semble donc
  implicite.

#### Relevé du trait épais

Les positions sont lues à l'œil sur les PDF, à une corde près.

| Partition | Tonalité | Trait épais sur | Grande lettre | Première note | Note la plus grave |
|---|---|---|---|---|---|
| Scarborough Fair | Am | Do | aucune | La | Sol |
| Yesterday | G | Do | aucune | Sol | Mi |
| Moon River | C/F | Do | aucune | Sol | Do |
| The Sound of Silence | Em | Do | aucune | Mi | Ré |
| Le Château dans le ciel | Am | Do | aucune | Sol | Ré |
| La vie en rose | G | Ré | D | Sol | Sol |
| La Tendresse | Am | Mi | E | Fa | La |
| El Condor Pasa | Am | Mi | E | Mi | Mi |

Ce que montre ce relevé :

- Le trait ne correspond ni à la tonique, ni à la première note (sauf une
  fois), ni à la note la plus grave.
- La seule régularité : la grande lettre est le nom de la corde du trait.

**Hypothèse retenue** (validée par l'utilisateur) : le trait et sa lettre
indiquent **sur quelle corde de l'instrument tombe ce trait**. C'est un repère
de contrôle, en complément de la découpe. Les décalages vers Ré ou Mi
viendraient d'une adaptation à un autre instrument ou d'une transposition.

**Règle déduite** (proposée par l'utilisateur) : le trait épais est sur la
**corde la plus à gauche qui n'est pas altérée**. Elle correspond aux huit
exemples :

- bandeau qui commence à Do : trait sur Do, la première corde ;
- bandeau qui commence à Ré : trait sur Ré, la première corde ;
- bandeau qui commence à Ré# (La Tendresse, El Condor Pasa) : trait sur Mi,
  la deuxième corde, parce que Ré# est altérée.

**Rendu dans Cithare** : on trace le trait épais sur la première corde non
altérée de la partition. Quand ce n'est pas Do, on ajoute une grande lettre
qui donne son nom en notation anglaise.

### Ligne de découpe et calage sur l'instrument

En haut à droite, **plusieurs lignes diagonales en pointillés** de styles
différents indiquent **où découper la feuille** (confirmé par l'utilisateur).
Une fois découpée, la feuille épouse le bord en biais de la cithare (les
cordes aiguës sont plus courtes) et **se cale toute seule**. C'est le vrai
repère d'alignement.

- Il y a plusieurs lignes parce que chacune correspond à un modèle de cithare
  différent (hypothèse de l'utilisateur, plausible).
- Aucune note n'est placée à droite de ces lignes : elles imposent aussi une
  **contrainte de mise en page**.
- **Décision** : la ligne de découpe n'est pas un réglage de la partition.
  Elle est **calculée à partir de la géométrie de l'instrument** (voir
  « Géométrie de l'instrument » plus bas) et de la note de la corde la plus
  à gauche de la partition.

### En-tête

- Titre, compositeur ou origine (« Air traditionnel anglais »).
- Numéro de catalogue en grand, en haut à droite (106, 152, 220…).
- Mesure (3/4, 4/4, parfois 3|4), tempo éventuel (♩ = 60), tonalité
  (« en G », « en Am », « en LA mineur »).
- Une illustration décorative, sans rôle musical.

### Pied de page

Signature de l'adaptateur, date d'adaptation (mm/aaaa), et un avertissement
récurrent : « Les accords notés peuvent être joués selon la technique et la
sensibilité personnelle de l'interprète. »

## La mélodie

- **Sens de lecture** : de haut en bas dans tous les exemples. L'utilisateur
  parle de « bas en haut -ish » : ce n'est pas important, puisque les notes
  sont reliées dans l'ordre.
- **Une note** est une tête de note classique, avec hampe et éventuels
  crochets, posée sur la ligne de sa corde.
- **Les durées** utilisent les figures habituelles : ronde, blanche, noire,
  croche, valeurs pointées. On trouve aussi des **silences** (soupir,
  demi-soupir).
- **Les notes consécutives** sont reliées par un **segment fin**. Le chemin
  zigzague de gauche à droite et, globalement, descend. Une note peut
  toutefois **remonter** par rapport à la précédente pour gagner de la place,
  tant que rien ne se chevauche (ni les notes, ni les segments). Voir
  `../layout.md`.
- **Les notes répétées** sur la même corde s'empilent verticalement et sont
  reliées par un trait vertical.
- **Les barres de mesure** sont de petits traits courts qui coupent le
  segment de liaison.
- **L'espacement vertical** n'est pas proportionnel au temps. Il sert
  seulement à la lisibilité.
- **Parenthèses** : ce sont des **liaisons de prolongation**, dessinées
  verticalement entre deux notes empilées sur la même corde (confirmé par
  l'utilisateur). La seconde note n'est pas rejouée : sa durée s'ajoute à
  celle de la première.
  - Une liaison sert notamment à tenir une note pendant un **changement
    d'accord**. Chaque note de la paire porte alors son propre accord. Par
    exemple, dans Moon River, un Ré tenu 5 temps s'écrit comme une blanche
    pointée sous Dm (3 temps) liée à une blanche sous E (2 temps).
  - Le « ( » se place à gauche de la paire, le « ) » à droite, selon la
    place disponible.
- **Faux tildes** : ce sont des **soupirs couchés** (confirmé par l'utilisateur
  et sur un rendu agrandi de Yesterday et de The Sound of Silence).
  - On les trouve sur les segments verticaux, entre deux notes empilées sur
    la même corde. Le soupir y est tourné de 90°. Hypothèse de
    l'utilisateur, **à vérifier** : c'est seulement une question de place,
    car debout il serait trop haut pour l'espace entre les deux notes.
  - Sur les segments presque horizontaux, le soupir est debout.
  - Le demi-soupir (forme de « 7 ») reste debout, même sur un segment
    vertical (Yesterday).
  - Dans le PDF, ce n'est **pas** du texte (ni police musicale, ni « ~ »
    avec un « C »). C'est un **tracé vectoriel**, probablement un glyphe
    vectorisé : le soupir debout et le soupir couché de Yesterday ont
    exactement la même structure de chemin (1 `m`, 24 `l`, 19 `c`), tournée.
- **Barres de mesure sur un segment vertical** : le petit trait rouge est
  horizontal, donc perpendiculaire au segment, comme sur les segments
  horizontaux.
- **Texte tourné** : dans Yesterday, les barres de mesure rouges sont un
  caractère « / » en Arial tourné selon la pente du segment, et les
  parenthèses de liaison un « ( » en Arial.

## Les accords

- Ils sont écrits **en rouge**, en notation anglaise (C, D, G, Am, Em, Dm, F,
  E, A…), **à côté de la note** où l'accord change.
- Les **mineurs** s'écrivent avec un suffixe « m » (parfois « em » en
  minuscule).
- Il y a parfois une alternative : « Am (ou E) », « F (ou Am) ».
- Un **encadré rouge** sous l'en-tête rappelle comment obtenir chaque mineur
  utilisé :
  - « Am : C# devient C »
  - « Em : G# devient G »
  - « Dm : F# devient F »

### Modèle d'instrument

Ces informations viennent du document explicatif des exemples.

- La cithare « 6/4 » a 6 groupes d'accords majeurs préaccordés, numérotés de 6
  à 1, avec leur basse. La photo montre des groupes nommés E-B-G#-E,
  A-E-C#-A, D-A-F#-D, F-C-A-F, G-D-B-G, C-G-E-C.
- On joue un accord mineur en **baissant d'un demi-ton** une corde de l'accord
  majeur (la tierce). Il faut donc réaccorder, ou utiliser des « modulateurs »
  (leviers), devenus rares.
- La cithare « 6/7 » a les cordes concernées en double, ce qui permet un
  accord « hybride ».
- Les diagrammes fonctionnent aussi sur un **psaltérion**.
- Une partition indique parfois le numéro du groupe à côté de l'accord :
  « Accord A (5) = La mineur ».

## Structure et navigation

Ces éléments sont dessinés en rouge, sauf mention contraire :

- **Reprises** : barres de reprise (𝄆 𝄇), ou double trait rouge avec deux
  points sous la note de fin de reprise.
- **Coda** : symbole ⊕, avec « pour finir aller à ⊕ » et « la 2è x aller
  à ⊕ ».
- **Sauts** : flèches en pointillés rouges, avec des indications comme « la 2è
  x », « pour finir », « Aller au début ».
- **Intro** : notes et liaisons entièrement en rouge, avec l'étiquette
  « Intro ».
- **Notes de remplacement** : par exemple, deux blanches reliées par un « + »
  avec l'indication « (en remplacement de l'accord) ».
- **Changements de mesure** en cours de morceau (2/4 ↔ 4/4), écrits sur le
  segment.
- **Indications d'expression** : « ralentir », « decrescendo ».

## Conséquences pour le logiciel

1. **Modèle de données minimal** : une suite d'événements (note avec hauteur,
   durée, éventuel accord attaché et éventuelle liaison avec la note
   suivante ; silence ; barre de mesure ; marqueur
   de reprise, de coda ou de saut), plus des métadonnées (titre, compositeur,
   mesure, tempo, tonalité, numéro).
2. **Géométrie fixée par l'instrument** : ces valeurs forment un profil
   d'instrument, réglable et mesuré sur la vraie cithare. Elles doivent être
   justes au millimètre, ce qui impose une impression à l'échelle 100 %.
   Les paramètres sont décrits dans « Géométrie de l'instrument » plus bas.
   Ils ne dépendent que du modèle de cithare : on les saisit une fois dans
   le fichier de configuration.

   S'y ajoute un réglage propre à chaque partition : la **corde la plus à
   gauche** (Do, Ré, Ré#…), qui reçoit le trait épais. Elle fixe la position
   de la feuille sur l'instrument, et donc la ligne de découpe.
3. **La mise en page se réduit surtout au placement vertical** :
   - éviter les chevauchements de libellés d'accords avec les liaisons ;
   - rester à gauche de la diagonale ;
   - gérer le passage à une deuxième page.
4. **Transposition et choix de la plage** : choisir la note de départ (ou une
   transposition) pour que toutes les notes tombent sur des cordes existantes.
5. **Entrées possibles** : saisie maison, ABC, MusicXML, MIDI. À étudier.

## Géométrie de l'instrument

Décision du 2026-12-09.

Les cordes de mélodie sont verticales, chromatiques et régulièrement
espacées. Leurs pieds sont alignés sur une horizontale. Leur sommet bute sur
une paroi en biais, qui descend vers la droite (les cordes aiguës sont plus
courtes). **Le bas de la feuille est calé au pied des cordes** (confirmé par
l'utilisateur).

Quatre paramètres, propres au modèle de cithare, suffisent :

| Paramètre | Clé de config | Rôle |
|---|---|---|
| Note la plus grave | `instrument.lowest_note` | Note de la corde la plus à gauche de l'instrument |
| Espacement entre deux cordes | `instrument.string_spacing` | |
| Pente de la paroi | `instrument.wall_angle` | Angle avec l'horizontale |
| Longueur de la corde la plus grave | `instrument.lowest_string_length` | Du pied de la corde à la paroi : donne la hauteur de la paroi |

Avec la note de la corde la plus à gauche de la partition, on connaît la
position de la feuille. On en déduit :

- `décalage = note de départ − note la plus grave`, en demi-tons, donc en
  cordes ;
- la paroi coupe la corde de la feuille d'indice `i` à la hauteur
  `longueur_grave − (i + décalage) × écart × tan(pente)`, mesurée depuis le
  bas de la feuille ;
- la ligne de découpe est cette droite, limitée au rectangle de la page.

Les réglages de page (format, marge entre le bord gauche et la corde la plus
à gauche) sont dans une section `page` séparée. Le tout est lu dans
`~/.config/cithare/config.yaml` (voir `cithare.config`).

## Valeurs par défaut

Ces valeurs sont mesurées dans les tracés vectoriels des exemples, avec un
script pypdf jetable qui n'est pas dans le dépôt. Ce sont des **valeurs par
défaut**, pas des mesures de l'instrument : les vraies mesures viendront plus
tard.

| Paramètre | Défaut | D'où ça vient |
|---|---|---|
| Format de page | A4 portrait (210 × 297 mm) | Format de tous les exemples |
| Écart entre deux cordes | **9,0 mm** | Écarts entre lignes de cordes : 17,9 à 18,1 mm pour deux cordes, 27,0 mm pour trois (Scarborough Fair) |
| Marge gauche | corde la plus à gauche à **11,5 mm** du bord gauche | Trait épais de Scarborough Fair |
| Nombre de cordes visibles | environ 23 | La largeur A4 limite à ⌊(210 − 11,5) / 9⌋ + 1 = 23 |
| Note la plus grave | **Do 4** | Les exemples sur Do commencent à la première corde. L'octave n'est **pas vérifiée** |
| Pente de la paroi | **57° avec l'horizontale** | Les quatre diagonales sont à 33° de la verticale, parallèles à 0,5° près |
| Longueur de la corde la plus grave | **477 mm** | Déduite : la ligne du milieu de Scarborough Fair coupe le haut de la page à corde la plus à gauche + 117 mm, soit une paroi à 180 mm au-dessus du haut de la feuille sur cette corde (297 + 180). Autres lignes : +114, +120 (tirets) et +143 mm (pointillés) |
| Nombre de cordes mélodiques | **25** (Do 4 à Do 6) | Jeux de cordes du commerce pour cithare à 6 accords : « 6/25 », 6 accords de 4 cordes et 25 cordes mélodiques |
| Forme du cadre | horizontal puis en pente | Vu sur des photos : le cadre est horizontal au-dessus des cordes graves avant de descendre. Les 477 mm prolongent la pente jusqu'à la corde la plus grave : c'est la hauteur du cadre si la pente commence sur elle (`slope_start: 0 mm`, le défaut). Sur la vraie forme, la hauteur du cadre est plus faible et la pente commence plus à droite ; seule la ligne de pente est connue par les feuilles A4 (elle passe à 297 mm de haut, 117 mm à droite de Do 4). À mesurer : `frame_height`, `slope_start` |

Vérification du décalage de la découpe avec la corde de départ : par rapport
à Scarborough Fair (départ sur Do), les diagonales sont décalées de −20 mm
sur La vie en rose (départ sur Ré, −18 mm attendus) et de −26,7 mm sur El
Condor Pasa (départ sur Ré#, −27 mm attendus). C'est cohérent à la précision
d'un tracé fait à la main.

## Questions ouvertes

- Mesures à faire, pour chaque modèle visé : note la plus grave, écartement,
  nombre de cordes, hauteur du cadre (partie horizontale), début de la pente
  (depuis la corde la plus grave), pente du cadre.
