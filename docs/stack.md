# Pile technique

Date : 2026-12-09

## Décision : Python plutôt qu'OCaml

Le squelette initial était en OCaml (dune, cairo2). Le projet est passé à
Python pour les raisons suivantes :

- **Lecture des formats musicaux.** Aucun paquet opam ne lit ABC, MusicXML,
  MEI ou kern (voir `exploratory_research/input-formats.md`). En OCaml, il
  aurait fallu écrire un parseur ou un binding vers une bibliothèque C++, ou
  bien importer via un script Python. En Python, music21 lit tous ces
  formats.
- **Texte.** Pango s'utilise directement via PyGObject. En OCaml,
  `cairo2-pango` dépend de GTK2, ce qui aurait obligé à écrire nos propres
  stubs.
- **Typage.** OCaml garde un avantage : l'exhaustivité des `match` est
  vérifiée sans effort. En Python, on obtient l'essentiel avec ty, des
  dataclasses figées, `match` plus `assert_never` sur les unions et Pint
  pour les unités.

## Outils

| Rôle | Outil |
|---|---|
| Environnement, dépendances, lancement | uv (`uv sync`, `uv run`) |
| Typage statique | ty |
| Lint et formatage | ruff (`ruff check`, `ruff format`) |
| Tests | pytest |
| Rendu PDF | pycairo (Cairo système, via Homebrew) |
| Texte (plus tard) | Pango via PyGObject |
| Unités physiques | Pint (`cithare.layout.units`) |
| Import de formats musicaux | music21 (`cithare.input`) |
| Configuration (géométrie de l'instrument, page) | YAML (PyYAML, `safe_load`), `~/.config/cithare/config.yaml` ; unités écrites en clair (`9 mm`) et lues par Pint |
| Interface en ligne de commande | argparse ; interface graphique probablement avec Gooey, qui la génère depuis argparse |

## Packages

| Package | Contenu | Dépend de |
|---|---|---|
| `cithare.glyphs` | Contours SMuFL (`glyphs.json`, OFL, chargés par `smufl.py`), symboles composés (`symbols.py`) : définition, boîte englobante, dessin Cairo | rien dans le projet |
| `cithare.music` | Hauteurs, événements, accords, partition (`score.py`), durées (`durations.py`). La table « valeur de note → symbole » est ici : le choix du glyphe appartient à l'événement | `glyphs` |
| `cithare.input` | Lecture des partitions avec music21 (`reader.py`) : mélodie d'une partie, symboles d'accords. MusicXML et ABC testés | `music` |
| `cithare.layout` | Instrument, page et feuille (`instrument.py`), unités Pint (`units.py`), placement par compaction (`compact.py`, `geometry.py`, `text.py`), marques posées après coup (`marks.py` : barres de mesure, reprises, numéros de fin, segno, coda et sauts), résultat (`placed.py`), PDF (`render.py`) | `music`, `glyphs` |
| `cithare` (racine) | CLI et `config.py` | tout |

Les `__init__.py` restent vides, sauf celui de la racine (CLI).

Les dépendances vont dans un seul sens. `glyphs` ne doit jamais importer
`music` : ça créerait un import circulaire, puisque `music` importe les
symboles.

## Conventions

- **Modèle d'événements** (`cithare.music.score`) : `Event` est un `Protocol`
  (pas d'ABC). `Note` et `Rest` sont des dataclasses figées marquées
  `@isevent`, sans héritage. ty vérifie au décorateur qu'elles satisfont le
  protocole, et le décorateur les enregistre dans `EVENT_TYPES`.
  - Chaque événement fournit `glyph_options()`, la liste des symboles
    acceptables, du préféré au moins préféré (le soupir : droit, puis
    couché). Il fournit aussi `constraint()` : `OnString(pitch)` pour une
    note, `Free()` pour un silence.
  - Les symboles sont opaques pour le modèle. Ils sont définis, mesurés
    (`bbox`) et dessinés dans `cithare.glyphs.symbols`, ce qui permettra d'ajouter
    des variantes compactes (hampes plus courtes, etc.).
  - La mise en page prend les événements et renvoie des `Placed` (dans
    `cithare.layout.placed`) : l'événement, le symbole retenu et la position.
  - Pourquoi pas d'héritage explicite : le `Protocol` serait dans le MRO,
    et sa `property` `duration` (lecture seule) intercepterait l'affectation
    faite par le `__init__` de la dataclass. Avec héritage, une méthode
    oubliée renverrait aussi `None` en silence ; sans héritage, elle lève
    `AttributeError`.
- **Durées** : `fractions.Fraction` en noires (le « quarter length » de
  music21).
- **Longueurs** :
  - aux frontières de l'API (paramètres d'instrument, résultats de mise en
    page), ce sont des quantités Pint ;
  - le code de dessin les convertit en points PDF avec `to_pt`, juste avant
    l'appel à Cairo ;
  - les boucles intensives (tests de collision) pourront travailler sur des
    `float` en millimètres, convertis à l'entrée.
- **Repères** : Pint distingue les unités, pas les repères. Une coordonnée
  page et une coordonnée instrument sont toutes deux des `mm`. Les
  changements de repère passent donc par des fonctions explicites et
  testées.
