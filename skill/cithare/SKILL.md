---
name: cithare
description: Make a chord zither sheet ("partition de cithare", the PDF slid under the strings) from a song, with the cithare command line. Use when the user wants to play a song on a chord zither, or asks for a zither score or sheet.
---

# Cithare

`cithare` reads a melody with chord symbols (MusicXML or ABC) and writes the
PDF sheet; it picks the key with the most playable chords and simplifies the
rhythm. Run it with `uvx cithare` (or `pip install cithare`). Pycairo builds
from source: it needs cairo and pkg-config, already there in Claude's
sandbox.

In Claude's sandbox: write the PDF to `/mnt/user-data/outputs/`, never
`--open`. Locally: `--open` shows it.

## Instrument

Default model: lowest note C4, strings 9 mm apart, chord groups C G D A E F
(minors by lowering the third), A4 page. If the user's zither differs, ask for
its figures and set them once with `cithare config --lowest-note …
--string-spacing … --chords …` (`cithare config` prints the current ones,
`--help` lists them). In the sandbox, nothing persists between conversations.

## Finding the song

Best: a file the user has, or a lead sheet (melody + chord symbols). Sources:

- musescore.com: the user downloads it themselves, as MusicXML (it needs an
  account; never scrape or bypass it). A `.mscz` must be exported to MusicXML
  from MuseScore.
- abcnotation.com, thesession.org (folk, ABC); Mutopia, IMSLP (public domain).

Many songs are under copyright: the sheet is for the user's own use. Without
chord symbols, the sheet has no chords; with several parts, `--part N` picks
the melody.

## Running and improving

Run with `--stats`: a YAML report on stdout (logs on stderr). Read it rather
than the PDF:

- `key.candidates`: why this key; `chords[].play`: what each chord asks
  (lowered string, melody strings, not on the instrument);
- `rhythm`: values left; `hints`: options worth trying.

Then iterate: `--transpose N`, `--measures A-B` (a sheet too long for one
page: split it, the failure report proposes a split), `--halve-durations`
(half-note beat), `--no-measures` (ties across bar lines), `--double-dots`,
`--keep-ties`, `--keep-rests`, `--keep-sevenths`, `--leftmost PITCH`. Show the
PDF and say what the player must do (retuning, chords on the melody strings,
missing chords).

## Asking

Only what changes the result: their instrument if not the default; the whole
song or a part; whether to keep the original key (default: the best one for
the chords).
