# Formats d'entrée pour Cithare

Date : 2026-12-09

État de l'art des formats qui pourraient décrire une mélodie avec accords
pour Cithare. Les besoins viennent de `notation-cithare.md`. Les versions et
dates ont été vérifiées le 2026-12-09 :

- paquets opam : index local (opam 2.5.2) et pages opam.ocaml.org ;
- paquets Python : API JSON de PyPI ;
- logiciels : API GitHub des releases ;
- le reste : pages des projets citées en fin de document.

Ce qui n'a pas pu être confirmé est marqué UNVERIFIED. Aucun outil n'a été
installé ni lancé localement. Les PDF de `exemples/` n'ont pas été ouverts.
Les exemples de code de ce document sont inventés.

> **Mise à jour (2026-12-09) : le projet est passé à Python** (voir
> `../stack.md`). Les sections « Coût en OCaml » et les paquets opam sont
> gardés pour l'historique. Elles ne s'appliquent plus : en Python, music21
> lit directement MusicXML, ABC, MIDI, MEI et kern. Le choix du format
> d'entrée reste ouvert.

## Synthèse

**Verdict** : **ABC comme format principal**, restreint à un sous-ensemble
strict, avec quelques directives `%%cithare-…` pour ce qui est propre à la
cithare. Pour l'import, **MusicXML est le format pivot** : on le convertit
en ABC avec `xml2abc` (Python, lancé via `uv`). On n'écrit pas de lecteur
MusicXML en OCaml tant que ce n'est pas nécessaire.

- **Pourquoi ABC.**
  - C'est du texte qu'un musicien tape à la main, ligne à ligne.
  - Tous nos besoins s'y expriment nativement :
    - accords `"Am"` collés à la note ;
    - liaison `-` ;
    - reprises `|: :|` et voltas `[1 [2` ;
    - `!coda!`, `!segno!`, `!D.C.!`, `!fine!` ;
    - changement de mesure en ligne `[M:2/4]` ;
    - tempo `Q:` ;
    - texte libre `"^ralentir"` ;
    - parties `P:Intro`.
  - Des éditeurs gratuits avec aperçu immédiat existent : EasyABC, et les
    éditeurs web basés sur abcjs.
  - Des corpus énormes existent, surtout pour le folk : environ 800 000 airs
    indexés sur abcnotation.com.
  - Le mécanisme `%%` permet d'ajouter nos directives sans casser les autres
    outils.
- **Pourquoi pas un DSL maison.** Il serait un peu plus simple à analyser,
  mais sans éditeur, sans aperçu, sans corpus ni convertisseur. Chaque
  morceau saisi y serait enfermé. Le gain est faible : un parseur pour le
  sous-ensemble ABC utile coûte de l'ordre de 800 à 1 200 lignes d'OCaml
  (estimation), contre 300 à 500 pour un DSL. Voir la section dédiée.
- **Pourquoi pas MusicXML en principal.** C'est le meilleur format
  d'échange : MuseScore, Audiveris, Finale, Dorico et music21 l'exportent.
  Mais on ne l'écrit pas à la main, et le lire en OCaml demande un parseur XML
  plus 600 à 1 000 lignes de logique (estimation). On l'utilise donc comme
  porte d'entrée, convertie en ABC.
- **Les autres formats** :
  - MEI, Humdrum `**kern` et LilyPond sont expressifs, mais plus coûteux à
    saisir ou à analyser, sans gain pour nous ;
  - MIDI perd les accords, les reprises et la structure ;
  - ChordPro ne porte pas de mélodie ;
  - MNX n'est encore qu'un brouillon, sans symboles d'accords.
- **Partitions existantes** : l'OMR (Audiveris, ou la conversion de
  MuseScore 4.7.6) est réaliste pour une **partition classique sur portée**,
  avec une relecture. Il ne l'est pas pour les partitions de cithare, qui
  n'ont pas de portée. La chaîne conseillée : PDF ou scan classique →
  Audiveris ou MuseScore → corrections dans MuseScore → MusicXML → `xml2abc`
  → retouches en ABC → Cithare.

### Les trois faits qui ont décidé

1. **ABC couvre tous les besoins sans extension**, y compris l'accord qui
   change sur une note liée (`"Dm"d3- | "E"d2`) et le changement de mesure
   en cours de morceau (`[M:2/4]`). Seul le spécifique cithare (corde la
   plus à gauche, variantes d'accord, intro en rouge) demande des
   conventions. Le mécanisme `%%` les accueille sans sortir du standard.
2. **Aucun paquet opam ne lit un format musical symbolique**. Il n'y a ni
   ABC, ni MusicXML, ni MEI, ni kern. Le seul paquet est `llama_midi` 0.1.0
   (2023) pour MIDI. Il faudra donc écrire un parseur quel que soit le choix.
   Autant écrire celui du format que l'utilisateur tapera, le plus compact.
3. **MuseScore 4 n'exporte pas l'ABC** mais exporte MusicXML. Wim Vree
   maintient `xml2abc` et `abc2xml`, qui font le pont dans les deux sens.
   Une seule commande externe suffit donc pour tout importer, sans second
   parseur OCaml.

## Ce que le format doit porter

Rappel de `notation-cithare.md`, avec la colonne utilisée dans le tableau.

| Besoin | Remarque |
|---|---|
| Mélodie monodique : hauteur, durée (pointées), liaisons | L'orthographe (Ré# ou Mib) ne compte pas pour le placement : les cordes sont chromatiques |
| Silences | Soupir, demi-soupir |
| Barres de mesure, mesure, changement de mesure en cours | 2/4 ↔ 4/4 |
| Tempo | ♩ = 60 |
| Accords attachés à une note | Notation anglaise, et variantes « Am (ou E) » |
| Reprises, voltas, « la 2è x », coda, « pour finir » | Dessinés comme flèches et symboles |
| Intro | Dessinée en rouge |
| Texte libre | « ralentir », « decrescendo » |
| Métadonnées | Titre, compositeur ou origine, tonalité, n° de catalogue, adaptateur et date |

Les paroles sont inutiles.

## Tableau comparatif

Légende : ✔ natif, ~ possible avec une convention ou de façon partielle,
✘ absent.

| Format | Mélodie, durées, liaisons | Accords | Reprises, voltas, coda | Changement de mesure | Saisie à la main | MuseScore l'exporte | Corpus | Lecture en OCaml | Statut |
|---|---|---|---|---|---|---|---|---|---|
| **ABC 2.1** | ✔ | ✔ `"Am"` | ✔ `\|: :\| [1 [2 !coda! !D.C.!` | ✔ `[M:2/4]` | **Facile** (texte compact) | ✘ (via `xml2abc`) | **Très grand** (folk) | Aucun paquet ; parseur d'environ 800 à 1 200 lignes | 2.1 (déc. 2011) ; 2.2 en brouillon |
| **MusicXML 4.0** | ✔ | ✔ `<harmony>` | ✔ `<repeat>`, `<ending>`, `<sound coda=…>` | ✔ | Non (XML verbeux) ; GUI | **✔** | Moyen (lead sheets OpenEWLD) | xmlm, plus 600 à 1 000 lignes | Final 2021-06 ; 4.1 en brouillon |
| **MNX** | ✔ | **✘** (aucun objet) | ✔ | ✔ | Non (JSON) | ✘ | Aucun | Paquet JSON, plus beaucoup de code | Brouillon « MNX 1.0 » |
| **MEI 5.1** | ✔ | ✔ `<harm>` | ✔ | ✔ | Non (XML) ; mei-friend | ✔ (depuis 4.2) | Académique | xmlm, plus 800 lignes ou davantage (encodages multiples) | 5.1 (2025-01-23) |
| **LilyPond** | ✔ | ✔ (`\chordmode`, contexte séparé) | ✔ | ✔ | Moyenne (texte) ; Frescobaldi | ✘ | Mutopia (classique) | Très coûteux : Scheme, `\relative`, fonctions | 2.26.0 (2026-04) |
| **MIDI (SMF)** | ~ (durées quantifiées, liaisons fondues) | ✘ (au mieux du texte) | ✘ (dépliées) | ✔ | Non | ✔ | Énorme, mais sans accords | `llama_midi` 0.1.0 | SMF 1.0 figé ; MIDI 2.0 |
| **MuseScore .mscz/.mscx** | ✔ | ✔ | ✔ | ✔ | GUI seulement | (natif) | musescore.com (droits) | Format interne non documenté : passer par MusicXML | Change à chaque version majeure |
| **Humdrum `**kern`** | ✔ | ~ (`**mxhm`, `**harm`) | ~ (étiquettes de section, listes d'expansion) | ✔ `*M2/4` | Difficile (colonnes) | ✘ | KernScores (108 703 fichiers, dont Essen) | Parseur simple, mais modèle à colonnes | Pas de version ; humlib maintenu |
| **ChordPro 6** | **✘** (pas de mélodie) | ✔ | ~ (texte) | ✘ | Facile | ✘ | Grand (chansons à accords) | Simple, mais inutile seul | 6.110.0 (2026-12-06) |
| **DSL maison** | ✔ (à concevoir) | ✔ | ✔ | ✔ | Facile si bien conçu | ✘ | Aucun | 300 à 500 lignes | À nous |

## ABC

### Statut

- **Version courante : abc 2.1, décembre 2011.** La page du standard la
  donne comme « current version » et liste une « draft version » 2.2, sans
  date. La feuille de route prévoit pour la 2.2 la transposition et les clés.
  Il n'y a pas de date de sortie (UNVERIFIED : contenu exact du brouillon).
- Le standard est un document communautaire sur abcnotation.com, sans
  organisme formel. Les implémentations le suivent à peu près, avec des
  extensions : abcm2ps et abc2svg de Jef Moine (« ABC Plus »), abcjs.
- Licence du texte du standard : non précisée (UNVERIFIED). Le format
  lui-même est libre d'usage.

### Expressivité

Tous nos besoins sont couverts par ABC 2.1 (exemple inventé) :

```abc
X:106
T:Air d'exemple
C:Trad.
Z:Adaptation T.B., 12/2026
M:3/4
L:1/4
Q:1/4=60
K:Am
P:Intro
"Am"A2 E | "E"^G3 |
P:A
|: "Am"A B c | "Dm"d3- | "E"d2 z | [1 "Am"c B A :| [2 "Am"A3 |
[M:2/4] "F"F G | "^ralentir""E"E2 !coda! ||
```

| Besoin | ABC 2.1 |
|---|---|
| Hauteur, octave | `C D E` … `c d e`, `c'`, `C,` ; altérations `^ _ =` |
| Durées, pointées | Multiples de `L:` (`d3` = blanche pointée si `L:1/4`) ; rythme pointé `A>B` |
| Liaison | `d3- \| d2` |
| Silence | `z`, `z2` |
| Mesure, changement en cours | `M:3/4` en en-tête, `[M:2/4]` en ligne |
| Tempo | `Q:1/4=60`, et `[Q:…]` en ligne |
| Accord sur une note | `"Am"A` ; accord qui change sur une note liée : `"Dm"d3- \| "E"d2` (le cas de Moon River décrit dans `notation-cithare.md`) |
| Reprises, voltas | `\|: … :\|`, `[1 … :\| [2 …` (ou `\|1`, `:\|2`) |
| Coda, segno, sauts | Décorations `!coda!`, `!segno!`, `!D.C.!`, `!D.S.!`, `!dacoda!`, `!fine!` |
| « la 2è x », « pour finir » | Annotation `"^la 2è x"` sur la note de départ du saut : **convention à fixer** |
| Intro | `P:Intro` puis `P:A` dans le corps |
| Texte libre | Annotations `"^ralentir"`, `"_decrescendo"` |
| Notes jouées ensemble (« en remplacement de l'accord ») | Accord de notes `[CE]`, plus une annotation |
| Métadonnées | `T:` titre, `C:` compositeur, `O:` origine, `K:` tonalité, `Z:` transcription (adaptateur et date), `X:` numéro (le n° de catalogue s'y loge si un fichier = un morceau) |

Ce qui demande une **convention Cithare** :

- **Corde la plus à gauche** : elle ne fait **pas** partie du format
  d'entrée (décision de l'utilisateur, 2026-12-09). Cithare la calcule
  d'après l'ambitus de la mélodie, ou la reçoit en paramètre de la ligne de
  commande. C'est un réglage de rendu, pas une propriété du morceau.
- Pour les réglages qui seraient vraiment propres au morceau, les lignes
  `%%cithare-…` restent possibles : ce sont des directives que les autres
  programmes ignorent.
- **Variantes d'accord** « Am (ou E) » : soit deux chaînes `"Am""^(ou E)"`,
  soit une chaîne libre `"Am (ou E)"` que Cithare découpe. En 2.1, un texte
  entre guillemets qui ne suit pas la syntaxe d'accord est toléré par les
  outils, mais pas normalisé (UNVERIFIED : rendu exact dans abcjs).
- **Sauts « la 2è x aller à ⊕ »** : par usage courant, le premier `!coda!`
  est le départ (« To Coda ») et le second l'arrivée. L'annotation porte le
  texte de la flèche.
- **Intro en rouge** : la partie nommée `Intro` est dessinée en rouge. Cette
  règle vit dans Cithare, pas dans le fichier.

### Saisie et éditeurs

- **EasyABC** : éditeur de bureau gratuit avec aperçu en direct, lecture
  MIDI, import MusicXML (via `xml2abc` intégré) et export. Dernière version
  sur SourceForge : 1.3.8.7 (2024). Des builds plus récents sont sur GitHub
  (`jwdj/EasyABC`). Signalé fragile sur macOS 26 et Python 3.11 d'après le
  fil d'activité SourceForge.
- **abcjs** 6.7.3 (2026-11-18, MIT) : bibliothèque JS qui affiche l'ABC et
  le joue. Elle fournit `ABCEditor`, une zone de texte avec rendu en direct.
  Beaucoup d'éditeurs web en sont bâtis (éditeur de la doc abcjs, « ABC
  Transcription Tools » de Michael Eskin…). On pourrait aussi l'embarquer
  dans une future interface web de Cithare.
- **abcm2ps / abc2svg** : rendu de référence en ligne de commande ou en
  navigateur.
- **MuseScore** : pas d'ABC natif dans la version 4.
  - L'extension « ABC Import » envoie le fichier à un service en ligne. Son
    port MuseScore 4 est signalé peu fiable.
  - L'export passe par MusicXML puis `xml2abc`.
- Courbe d'apprentissage : un musicien lit l'ABC en une heure. Les pièges
  connus :
  - la valeur par défaut de `L:` dépend de `M:` si on l'omet ;
  - les altérations valent jusqu'à la barre ;
  - `K:G` implique Fa#.

  Cithare devra appliquer ces règles et **exiger un `L:` explicite**.

### Corpus

- **abcnotation.com** : environ **800 000 airs dans 390 000 fichiers**
  indexés (chiffre de la page de recherche, non daté). C'est surtout du folk
  irlandais, écossais, anglais et de la danse.
- **The Session** : export CSV et JSON hebdomadaire sur GitHub
  (`adactio/TheSession-data`). Il contient les airs en ABC (UNVERIFIED :
  présence du champ ABC dans l'export), en général sans accords.
- **Nottingham Music Database** : environ 1 000 airs folk anglais et
  américains, **avec accords** (UNVERIFIED : effectif exact, licence).
- Le répertoire de chansons des exemples (Beatles, Piaf, Mancini…) est sous
  droits. Il n'existe pas en corpus libre : l'utilisateur le saisira.

### Coût en OCaml

- **Aucun paquet opam** (recherche `abc`, `music`, `midi` dans l'index).
  Aucune bibliothèque OCaml sur GitHub non plus : il en existe en Rust
  (`abc-parser`), en Python (`pyabc2` 0.1.6, 2026-12-03), en Elm et en JS.
- **Taille estimée pour notre sous-ensemble** :
  - lexique et syntaxe : environ 400 à 600 lignes, écrits à la main ou avec
    sedlex 3.7 et menhir 20260209 ;
  - passe sémantique : environ 300 à 500 lignes. Elle couvre `L:`, les
    altérations de tonalité et de mesure, le rythme pointé `>`/`<`, les
    triolets, les liaisons, la résolution des reprises et la validation.

  Il faut compter **2 à 4 jours** avec tests. On refuse proprement le reste
  (voix multiples `V:`, paroles `w:`, ornements) avec un message clair.
- Pas de XML, pas de dépendance nouvelle.
- **Contrôle externe** possible : `abc2xml` puis comparaison, ou rendu abcjs
  pour vérifier à l'œil ce que l'utilisateur a tapé.

## MusicXML (4.0) et MNX

### Statut

- **MusicXML 4.0** : rapport final du W3C Music Notation Community Group,
  **1er juin 2021**, sous le W3C Community Final Specification Agreement.
- **MusicXML 4.1** : brouillon de spécification de groupe communautaire, daté
  du 3 avril 2025. Le point d'avancement du 11 août 2026 annonce
  l'outillage (site, tests) en place. Il n'y a pas de date de sortie. Le
  dépôt a déménagé vers `w3c-cg/musicxml` (activité au 2026-12-08).
- **MNX** : successeur proposé par le même groupe, sérialisé en **JSON**.
  - La doc s'intitule « MNX 1.0 draft specification » et précise : « still a
    work in progress without a stable standard for implementation ».
  - La spec a déménagé sur `mnx.formats.music` (réunion du 25 août 2026).
  - Elle a des objets `jump`, `segno`, `coda`, `fine`, `ending`,
    `repeat start/end`, `tie`, `tempo` et `time signature`.
  - **Mais elle n'a aucun objet pour les symboles d'accords** (liste des
    objets consultée le 2026-12-09). Elle est donc éliminée pour l'instant.
    Aucune implémentation n'est listée.

### Expressivité

Tout est natif :

- `<harmony>` avec `<root>` et `<kind>`, et un attribut `text="m"` pour
  l'affichage ;
- `<tie>` et `<tied>` ;
- `<barline><repeat direction="backward"/>` et `<ending number="1">` ;
- `<sound segno=… coda=… tocoda=… dacapo="yes" fine=…>` ;
- `<time>` dans n'importe quel `<attributes>` ;
- `<metronome>` et `<sound tempo>` ;
- `<direction><words>ralentir</words>` ;
- `<work-title>`, `<creator type="composer">`, `<key><fifths>`.

Le n° de catalogue se range dans `<work-number>` ou
`<identification><miscellaneous>`.

Points d'attention pour Cithare :

- `<harmony>` précède la note à laquelle il s'applique. Il faut le
  rattacher via la position (`<offset>` éventuel).
- `<kind>` a une trentaine de valeurs (`major`, `minor`, `dominant`…) à
  remettre en « Am », « E7 ». Un même accord peut être encodé de plusieurs
  façons selon l'éditeur.
- Le temps se compte en `<divisions>`, avec `<backup>`/`<forward>` dès
  qu'il y a plusieurs voix. Il faut choisir la bonne partie et la bonne voix.
- La sémantique des sauts est donnée deux fois, en texte (`<words>`) et en
  `<sound>`. La qualité dépend de l'exportateur.

### Saisie et éditeurs

- Personne n'écrit de MusicXML à la main. On passe par un éditeur graphique :
  - **MuseScore Studio** (gratuit, GPL), dernière version **4.7.8**
    (2026-12-03), avec la 5.0 annoncée pour début 2027 ;
  - Flat.io ou Noteflight en ligne (offres gratuites limitées) ;
  - Dorico, Finale ou Sibelius (commerciaux).
- MuseScore exporte MusicXML (`.musicxml` et `.mxl` compressé) en interface
  et en ligne de commande (`mscore score.mscz -o score.musicxml`, ou `-j`
  avec un fichier de tâches JSON pour le traitement par lots).
- Entrer une mélodie avec accords dans MuseScore est confortable : clavier,
  et `Ctrl+K` pour les accords. Mais c'est plus lent qu'en ABC pour qui
  connaît l'ABC.

### Corpus

- **OpenEWLD** : sous-ensemble du domaine public de l'Enhanced Wikifonia
  Leadsheet Dataset. Ce sont des **lead sheets MusicXML où les accords sont
  toujours présents**. L'EWLD complet (plus de 5 000 partitions) est sur
  Zenodo, en accès restreint.
- OpenScore (partitions MuseScore du domaine public) : surtout du classique
  et des lieder (UNVERIFIED : licence et taille actuelles).
- musescore.com : très grand, mais téléchargement soumis à compte ou
  abonnement, et droits d'auteur.

### Coût en OCaml

- Bibliothèques XML (opam) :

  | Paquet | Version | Publié | Licence | Remarque |
  |---|---|---|---|---|
  | `xmlm` | 1.4.0 | 2022-02-09 | ISC | Flux, sans dépendance, stable (Bünzli) |
  | `ezxmlm` | 1.1.0 | 2019-02-02 | ISC | Arbre et combinateurs au-dessus de xmlm |
  | `markup` | 1.0.3 | 2022-03-14 | MIT | Tolérant aux erreurs, HTML5 et XML |
  | `xml-light` | 2.5 | 2023-02-22 | LGPL-2.1 avec exception | Minimal, arbre en mémoire |

- Pour `.mxl` (ZIP) : `zipc` 0.2.0 (2024-01-24, ISC), `camlzip` 1.14
  (2026-02-09), `decompress` 1.6.0 (2026-10-01). Sinon, on exige
  `.musicxml`, ou on décompresse avec `unzip`.
- **Taille estimée** : environ 600 à 1 000 lignes avec `xmlm`, pour une partie
  et une voix, `<harmony>`, les liaisons, les reprises, les sauts et les
  `<words>`. Il faut **3 à 5 jours**, surtout pour tester avec des exports
  de plusieurs éditeurs.
- **Alternative externe** : `xml2abc` (voir plus bas), puis le parseur ABC.
  Zéro ligne OCaml de plus.

## MEI

- **Statut** : MEI 5.1, publiée le **2025-01-23**, surtout de la
  maintenance. La 5.0 date de septembre 2023. Schéma ODD/RelaxNG, licence
  ECL-2.0 (UNVERIFIED).
- **Expressivité** : complète.
  - `<harm>` pour les accords, `<tie>` ;
  - `@left`/`@right="rptstart|rptend"` sur `<measure>`, et `<ending n="1">` ;
  - `<repeatMark func="coda|segno|fine">`, `<dir>` pour le texte ;
  - `<scoreDef meter.count=…>` pour changer de mesure ;
  - `<expansion>` pour l'ordre de lecture.
- **Saisie** : pas à la main. L'éditeur web mei-friend permet de retoucher.
  **MuseScore exporte et importe le MEI depuis la 4.2.** **Verovio** 6.4.1
  (2026-11-03, LGPL) affiche le MEI et convertit vers lui depuis
  MusicXML, Humdrum, ABC et PAE (UNVERIFIED : qualité de chaque import).
- **Corpus** : éditions savantes (Beethoven, Mozart, musique ancienne).
  Presque rien en chansons avec accords.
- **Coût OCaml** : même socle XML que MusicXML. Mais MEI permet plusieurs
  encodages équivalents (attributs ou éléments, `@tstamp` ou `@startid`), ce
  qui grossit le sous-ensemble à couvrir. Il faut **plus** de code que pour
  MusicXML, pour aucun gain ici.

## LilyPond

- **Statut** : **2.26.0**, stable, publiée le 2026-04-21 (le 19 selon
  Wikipédia). La série de développement en est à 2.27.5 (2026-11-15).
  Licence GPL. Projet actif.
- **Expressivité** : complète.
  - Accords dans `\chordmode { a:m d:m e }` ou `\chords`.
  - `~` pour la liaison.
  - `\repeat volta 2 { … } \alternative { … }`.
  - `\repeat segno` et coda (depuis 2.24, UNVERIFIED).
  - `\time 2/4` n'importe où, `\tempo 4 = 60`, `^"ralentir"`.

  Mais les accords vivent dans un **contexte séparé**, synchronisé par le
  temps. Il faut les réaligner sur les notes.
- **Saisie** : texte, assez agréable (`\relative`, durées héritées).
  **Frescobaldi** 4.0.7 (2026-05-30, GPL) est un bon éditeur gratuit avec
  aperçu. MuseScore 4 n'exporte pas LilyPond. `musicxml2ly` (fourni avec
  LilyPond) convertit depuis MusicXML. `python-ly` 0.9.10 (2026-04-04)
  exporte vers MusicXML, partiellement.
- **Corpus** : Mutopia (classique, domaine public ; UNVERIFIED : taille).
- **Coût OCaml** : **le plus élevé**. La syntaxe est extensible :
  - Scheme embarqué `#(…)` ;
  - fonctions musicales et variables ;
  - mode `\relative` ;
  - `\transpose`.

  Un vrai fichier sort vite de tout sous-ensemble. La seule lecture fiable
  passe par LilyPond lui-même, avec un graveur Scheme qui sort les
  événements. C'est une dépendance lourde. À écarter comme format d'entrée.

## MIDI

- **Statut** : Standard MIDI File 1.0, figé depuis des décennies. MIDI 2.0
  et ses « MIDI Clip Files » existent, mais ne changent rien ici. La
  spécification se télécharge sur midi.org avec un compte gratuit
  (UNVERIFIED : conditions actuelles).
- **Expressivité** : faible pour nous.
  - Les hauteurs sont exactes. L'orthographe est perdue, sans conséquence
    pour des cordes chromatiques.
  - Les durées sont en ticks : il faut quantifier si le fichier vient d'un
    jeu réel.
  - Une liaison donne une seule note longue. On perd donc la liaison à
    travers un changement d'accord.
  - **Pas d'accords nommés**, au mieux des méta-événements texte selon
    l'exportateur.
  - **Les reprises sont dépliées**, sans coda.
  - Mesure et tempo sont présents (méta-événements).
- **Saisie** : non. Exporté par tous les logiciels, MuseScore compris.
- **Corpus** : immense (karaoké, jeux), mais sans accords ni structure.
- **Coût OCaml** : `llama_midi` 0.1.0 (2023-08-09, MIT) lit les SMF. `mm`
  0.8.6 (savonet) a aussi un module MIDI (UNVERIFIED : lecture de fichiers).
  Un lecteur SMF fait de 200 à 300 lignes : c'est le format le plus simple à
  lire.
- **Usage** : au mieux, un import de secours pour la mélodie seule. Les
  accords sont ensuite ajoutés à la main en ABC.

## Fichiers MuseScore (.mscz / .mscx)

- `.mscz` est un ZIP qui contient un `.mscx` (XML).
- **Format interne non documenté**, qui change entre versions majeures
  (3 → 4, et la 5.0 arrive début 2027).
- Expressivité complète, puisque c'est le format natif.
- **Ne pas le lire directement.** On le convertit avec la ligne de commande :
  `mscore in.mscz -o out.musicxml`. Sur macOS, le binaire est dans
  `MuseScore 4.app/Contents/MacOS/`. Le CLI demande une installation de
  MuseScore et lance une partie de l'application. Des exports par lots en
  échec ont été signalés sur le forum : à tester.
- Formats exportés par MuseScore 4 : PDF, SVG, PNG, audio, MIDI,
  **MusicXML**, **MEI** (depuis 4.2), Braille. **Ni ABC ni LilyPond.**
- **MuseScore 4.7.6** (fin octobre ou début novembre 2026) ajoute
  « Convert » : PDF, scan, photo, audio (bêta) ou lien YouTube vers une
  partition. Le traitement se fait **en ligne**. Un utilisateur du forum
  pense qu'Audiveris tourne derrière (non confirmé).

## Humdrum `**kern`

- **Statut** : format de recherche (David Huron, années 1990), sans version
  numérotée. Maintenu de fait par Craig Sapp : bibliothèque C++ `humlib`,
  import dans Verovio, Verovio Humdrum Viewer en ligne.
- **Expressivité** :
  - mélodie, durées (`4.` pour une noire pointée), liaisons `[ _ ]`,
    silences `r`, mesure `*M3/4` changeable n'importe où, tempo `*MM60` ;
  - accords dans une colonne séparée : `**mxhm` (issu de MusicXML) ou
    `**harm` (degrés romains) ;
  - reprises par étiquettes de section `*>A` et listes d'expansion
    `*>[A,A,B]` ;
  - coda et sauts : seulement par paramètres de mise en page ou texte
    (`!LO:TX:t=…`), sans sémantique standard (UNVERIFIED pour les dernières
    versions).
- **Saisie** : difficile. Le format est tabulaire, une colonne par voix,
  une ligne par instant. Il est fait pour l'analyse, pas pour la saisie.
- **Corpus** : **KernScores**, 108 703 fichiers, dont la **collection Essen**
  (8 473 chants populaires monodiques, surtout allemands et chinois, sans
  accords). Il y a aussi `humdrum-tools/humdrum-data` sur GitHub.
- **Coût OCaml** : le lexique est trivial (tabulations). Mais le modèle à
  colonnes et la sémantique des sections demandent un travail propre.
  Il n'apporte rien par rapport à ABC pour la saisie.

## ChordPro

- **Statut** : ChordPro 6, avec l'implémentation de référence en Perl
  **6.110.0** (2026-12-06). Projet très actif. Licence Artistic 2.0
  (UNVERIFIED).
- **Expressivité** : paroles avec accords entre crochets (`[Am]mot`),
  directives `{title:}`, `{key:}`, `{tempo:}`, `{time:}`. **Pas de mélodie** :
  ni hauteurs ni durées. Inutilisable seul pour Cithare.
- Détail intéressant : ChordPro accepte un bloc **`{start_of_abc}` …
  `{end_of_abc}`**, rendu par un outil externe (abc2svg). Cela confirme ABC
  comme langage d'échange pour la mélodie dans ce monde-là.
- **Corpus** : immense (sites de tablatures et d'accords), mais sans
  mélodie.
- **Usage possible** : importer la **grille d'accords** d'une chanson pour
  préremplir l'ABC. C'est marginal.

## Autres formats rencontrés

- **PAE (Plaine & Easie)** : incipits RISM, monodique, compact, sans accords.
  Lu par Verovio. Pas pour nous.
- **alphaTex** (alphaTab) : texte orienté guitare et tablature. Hors sujet.
- **iReal Pro, Band-in-a-Box** : grilles d'accords sans mélodie.
- **Formats internes d'apprentissage automatique** (REMI, ABC tokenisé de
  NotaGen ou CLaMP) : ils confirment qu'ABC est devenu le format texte
  dominant pour la mélodie symbolique, mais n'apportent rien à la saisie.

## DSL maison : le compromis

Un DSL conçu pour la cithare pourrait ressembler à ceci (esquisse) :

```
titre "Air d'exemple" ; numero 106 ; tonalite Am ; mesure 3/4 ; tempo 60
intro { Am:La2 Mi | E:Sol#3 }
reprise {
  Am:La Si Do | Dm:Re3~ | E:Re2 . | volta1 { Am:Do Si La } volta2 { Am:La3 }
}
mesure 2/4 F:Fa Sol | "ralentir" E:Mi2 coda
```

**Pour** :

- les noms de notes en français, ce que le musicien voit sur le bandeau ;
- un vocabulaire calqué sur les partitions : « la 2è x », « pour finir »,
  intro, variantes d'accord ;
- pas de règle implicite piégeuse (`L:` par défaut, altérations de
  tonalité) ;
- un parseur plus petit, environ 300 à 500 lignes, et des messages
  d'erreur pensés pour nous.

**Contre** :

- **aucun aperçu** pendant la saisie. Avec ABC, abcjs ou EasyABC montrent la
  portée et jouent la mélodie : c'est le meilleur moyen de repérer une
  fausse note. Recréer cela, c'est écrire un second moteur de rendu ;
- **aucun import** : il faudrait un convertisseur depuis MusicXML ou ABC
  vers notre DSL. C'est de toute façon le coût d'un parseur ABC ou MusicXML ;
- **aucun corpus**, et des morceaux saisis enfermés dans un format que
  personne d'autre ne lit ;
- la conception du langage elle-même : octaves, durées, ambiguïtés. ABC a
  trente ans de retours d'usage sur ces questions.

**Conclusion** : la bonne place pour le « DSL maison », ce sont **les
quelques directives `%%cithare-…` et conventions d'annotation au-dessus
d'ABC**. On garde l'aperçu, les outils et le corpus, et on n'invente que ce
qui est vraiment propre à la cithare. Si plus tard une syntaxe française
semble utile, elle pourra être une simple variante lexicale du même arbre.

## Convertisseurs externes

| Outil | Version | Rôle pour nous | Remarque |
|---|---|---|---|
| `xml2abc` / `abc2xml` (W. Vree) | 145 / 245 dans des copies tierces ; archive Windows `abc2xml.exe-271.zip` sur le site (UNVERIFIED : version courante) | **MusicXML → ABC**, et ABC → MusicXML pour vérifier | Python ; accords reconnus, les inconnus deviennent annotations ; intégré à EasyABC ; licence LGPL selon le paquet PyPI `abc-xml-converter` (UNVERIFIED pour l'original) |
| music21 | **10.5.2** (2026-10-28) | Lit ABC, MusicXML, MEI, Humdrum, MIDI ; écrit MusicXML | Lourd mais robuste ; utile pour un script `uv run` d'import multi-format (UNVERIFIED : fidélité des reprises et de la coda en lecture ABC) |
| Verovio (Python) | **6.4.1** (2026-11-03) | ABC, MusicXML ou Humdrum → MEI ou SVG | Plutôt pour l'aperçu |
| partitura | 1.9.1 (2026-12-07) | MusicXML, MEI, kern, MIDI | Orienté analyse |
| MuseScore CLI | 4.7.8 | `.mscz` → MusicXML, MIDI ou MEI | Demande MuseScore installé |
| `musicxml2ly` | fourni avec LilyPond 2.26 | MusicXML → LilyPond | Sans objet si on écarte LilyPond |

Appeler `xml2abc` via `uv` est **pratique**. Le dépôt lance déjà un script
Python ponctuel de la même façon (`scripts/extract_glyphs.py`). L'import
reste un outil optionnel, hors du binaire OCaml.

## Partitions existantes : OMR

- **Partitions de cithare (comme `exemples/`)** : **pas réaliste** avec
  l'OMR.
  - Elles n'ont pas de portée : la hauteur est donnée par la position
    horizontale sous une corde.
  - Les notes sont reliées par un chemin, avec des symboles tournés.
  - Aucun moteur OMR ne connaît cette notation.

  Une extraction ad hoc depuis les tracés vectoriels des PDF serait
  techniquement possible : `notation-cithare.md` montre que les positions
  se mesurent avec pypdf. Mais ce serait du travail jetable, sur des œuvres
  sous droits. Ce n'est pas recommandé.
- **Partitions classiques (portée, lead sheet)** : **réaliste avec
  relecture**.
  - **Audiveris** 5.11.0 (2026-07-11, AGPL-3.0) : export MusicXML 4.0,
    meilleur sur des PDF vectoriels ou des scans propres. Reconnaissance des
    noms d'accords : UNVERIFIED.
  - **MuseScore 4.7.6 et suivantes**, avec « Convert » : PDF, scan ou photo,
    traités par un service en ligne. Les retours du forum sont bons sur des
    PDF propres et médiocres sur des scans d'IMSLP.
  - Autres : oemer et homr (open source, réseaux de neurones ; UNVERIFIED :
    état), PhotoScore et SmartScore (commerciaux).
- Dans tous les cas, on **corrige dans MuseScore** avant d'exporter en
  MusicXML. Les accords, liaisons et reprises sont les points faibles
  habituels de l'OMR.

## Recommandation et étapes

1. **Définir le sous-ensemble ABC de Cithare** dans un court document :
   - champs `X T C O Z M L Q K P` ;
   - notes, altérations, octaves, durées, `>`/`<`, triolets, liaisons,
     silences ;
   - barres et reprises, voltas, `[M:]` et `[Q:]` en ligne ;
   - accords entre guillemets, annotations ;
   - décorations `!coda! !segno! !D.C.! !D.S.! !fine!` ;
   - directives `%%cithare-…`.

   Tout le reste est une erreur explicite.
2. **Écrire le parseur ABC en OCaml**, sans nouvelle dépendance, ou avec
   sedlex et menhir. Il produit le modèle d'événements décrit dans
   `notation-cithare.md` (« Conséquences pour le logiciel », point 1).
3. **Import** : un script `scripts/import_musicxml.py`, lancé par `uv`, qui
   appelle `xml2abc`. On retouche ensuite l'ABC à la main. Le même chemin
   sert à MuseScore (export MusicXML), à l'OMR et à music21 pour les autres
   formats.
4. **Plus tard, si l'import devient fréquent** : un lecteur MusicXML natif
   avec `xmlm`, qui produit le même modèle d'événements.

## Sources

ABC :

- Standard ABC, version courante et brouillon :
  https://abcnotation.com/wiki/abc:standard
- Feuille de route : https://abcnotation.com/wiki/abc:standard:route-map
- ABC 2.1 : https://abcnotation.com/wiki/abc:standard:v2.1
- Recherche abcnotation.com (≈ 800 000 airs) : https://abcnotation.com/search
- Données The Session : https://github.com/adactio/TheSession-data
- abcjs : https://github.com/paulrosen/abcjs/releases ,
  https://docs.abcjs.net/
- EasyABC : https://sourceforge.net/projects/easyabc/files/EasyABC/1.3.8.7 ,
  https://github.com/jwdj/EasyABC
- abc2xml et xml2abc : https://wim.vree.org/svgParse/abc2xml.html ,
  https://wim.vree.org/svgParse/xml2abc.html ,
  https://pypi.org/project/abc-xml-converter
- Extension ABC Import de MuseScore : https://musescore.org/project/abc-import ,
  https://musescore.org/en/node/339858
- pyabc2 : https://pypi.org/project/pyabc2/
- Parseur Rust : https://docs.rs/crate/abc-parser/latest

MusicXML et MNX :

- Annonce de MusicXML 4.0 :
  https://www.w3.org/community/music-notation/2021/06/04/musicxml-4-0-report-published
- Historique des versions : https://www.w3.org/2021/06/musicxml40/version-history/40
- Brouillon 4.1 : https://w3c.github.io/musicxml
- Avancement d'août 2026 :
  https://www.w3.org/community/music-notation/2026/08/11/musicxml-progress-update-august-11-2026/
- MNX : https://mnx.formats.music/docs/ ,
  https://mnx.formats.music/docs/mnx-reference/objects/
- Réunion MNX du 25 août 2026 :
  https://www.w3.org/community/music-notation/2026/08/25/mnx-specification-working-group-meeting-august-25-2026/
- OpenEWLD : https://github.com/00sapo/OpenEWLD ; EWLD :
  https://zenodo.org/record/1476555

MEI et Verovio :

- MEI 5.1 : https://music-encoding.org/update/2025/01/23/MEI-51-released.html
- Guidelines : https://music-encoding.org/guidelines/v5/content/
- Verovio : https://github.com/rism-digital/verovio/releases ,
  https://pypi.org/project/verovio/
- Expansions dans Verovio : https://book.verovio.org/advanced-topics/expansions.html

LilyPond :

- Nouvelles : https://lilypond.org/news.html
- Frescobaldi : https://github.com/frescobaldi/frescobaldi/releases
- python-ly : https://pypi.org/project/python-ly/

MuseScore :

- Releases : https://github.com/musescore/MuseScore/releases
- Formats d'export : https://handbook.musescore.org/file-management/file-export
- Ligne de commande : https://handbook.musescore.org/appendix/command-line-usage
- Calendrier 4.7.6 et 5.0 : https://musescore.org/en/comment/1339327

Humdrum :

- KernScores : https://kernscores.stanford.edu ,
  https://kernscores.stanford.edu/help/data
- humlib : https://github.com/craigsapp/humlib
- humdrum-data : https://github.com/humdrum-tools/humdrum-data
- Discussion sur les reprises :
  https://lists.uni-paderborn.de/pipermail/mei-l/2016/001829.html

ChordPro :

- Site : https://www.chordpro.org/
- Releases : https://github.com/ChordPro/chordpro/releases
- Bloc ABC : https://www.chordpro.org/chordpro/directives-env_abc/

OMR :

- Audiveris : https://github.com/Audiveris/audiveris/releases
- Mises à jour d'Audiveris :
  https://audiveris.github.io/audiveris/_pages/reference/updates

Python :

- music21 : https://pypi.org/project/music21/
- partitura : https://pypi.org/project/partitura/

opam :

- XML : https://opam.ocaml.org/packages/xmlm/ ,
  https://opam.ocaml.org/packages/ezxmlm/ ,
  https://opam.ocaml.org/packages/markup/ ,
  https://opam.ocaml.org/packages/xml-light/
- MIDI : https://opam.ocaml.org/packages/llama_midi/ ,
  https://github.com/gridbugs/llama
- ZIP : https://opam.ocaml.org/packages/zipc/ ,
  https://opam.ocaml.org/packages/camlzip/ ,
  https://opam.ocaml.org/packages/decompress/
- Parseurs : https://opam.ocaml.org/packages/menhir/ ,
  https://opam.ocaml.org/packages/sedlex/
