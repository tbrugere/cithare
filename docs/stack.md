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
| Unités physiques | Pint (`cithare.units`) |
| Import de formats musicaux (plus tard) | music21 |
| Configuration (géométrie de l'instrument, page) | YAML (PyYAML, `safe_load`), `~/.config/cithare/config.yaml` ; unités écrites en clair (`9 mm`) et lues par Pint |
| Interface en ligne de commande | argparse ; interface graphique probablement avec Gooey, qui la génère depuis argparse |

## Conventions

- **Modèle d'événements à base de classes** (`cithare.model`) : `Event` et
  ses sous-classes `Note` et `Rest`, avec des dataclasses figées. L'alias
  `MelodyEvent = Note | Rest` permet des `match` exhaustifs vérifiés par
  `assert_never`.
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
