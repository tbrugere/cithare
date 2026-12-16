# Cithare

Chord zither score generator: Python, PDF drawn with Cairo (pycairo; Pango
for text, later). Stack and conventions: `docs/stack.md`.

## Build

uv + ty + ruff + pytest. System dep: `cairo` (Homebrew; `pkgconf` too if
pycairo has to build from source).

    uv sync
    uv run pytest
    uv run ty check
    uv run ruff check . && uv run ruff format .
    uv run cithare tests/data/tune.abc out.pdf     # ABC, MusicXML, ...
    uv run cithare tests/data/tune.abc             # writes /tmp/partition.pdf
    uv run cithare score.musicxml out.pdf --leftmost D4 --config my.yaml --part 1
    uv run cithare song.abc verse.pdf --measures 9-16   # one verse (also 9-, -16)
    uv run cithare song.abc out.pdf --transpose -2      # default: best key for the chords
    uv run cithare song.abc out.pdf --keep-ties         # default: merge ties inside a measure
    uv run cithare song.abc out.pdf --keep-rests        # default: hold short rests into notes
    uv run cithare song.abc out.pdf --no-simplify-rhythm  # both of the above
    uv run cithare song.abc out.pdf --halve-durations   # half-note beat read as quarter
    uv run cithare song.abc out.pdf --no-measures       # no bar lines, merge across them
    uv run cithare song.abc out.pdf --double-dots       # merges may give double dots
    uv run cithare song.abc out.pdf --open              # open the PDF once written
    uv run cithare song.abc out.pdf --stats             # YAML on stdout: key, chords, values, hints
    uv run cithare config --string-spacing "9.2 mm"     # edit config.yaml; no option: print it
    uv sync --extra gui && uv run cithare-gui           # Gooey window: score and config tabs
    uv run python scripts/build_windows.py              # dist/Cithare-windows-x64.zip, from any OS
    git tag v0.1.0 && git push origin v0.1.0            # publish to PyPI (.github/workflows/publish.yml)
    cd skill && zip -r cithare.zip cithare              # Claude skill (skill/cithare/SKILL.md), for claude.ai

Instrument geometry (lowest note, string spacing, wall angle, lowest string
length, chord groups) and page settings live in
`$XDG_CONFIG_HOME/cithare/config.yaml` (default `~/.config/...`, macOS too);
format in `src/cithare/config.py`, edited by `cithare config`.

`src/cithare/glyphs/glyphs.json` is generated from the Bravura SMuFL font (OFL,
see `src/cithare/glyphs/glyphs.json.LICENSE`) by `scripts/extract_glyphs.py`; the
regeneration command is in its docstring. `uv run python
scripts/glyph_sheet.py out.pdf` draws every glyph for a visual check.

## Docs

- `docs/stack.md` — why Python, tools, code conventions (units, events).
- `docs/exploratory_research/notation-cithare.md` — the score format, from
  the example sheets; default instrument parameters.
- `docs/layout.md` — melody layout problem and decisions.
- `docs/reharmonization.md` — replacing unplayable chords (idea, not
  implemented; off by default if it ever is).
- `docs/exploratory_research/document-generation.md` — why Cairo + Pango.
- `docs/exploratory_research/input-formats.md` — input formats survey.

## Rules

- `exemples/` holds copyrighted scores: never commit, copy or quote them.

## License

CeCILL-B (`LICENSE` in French, `LICENSE.en` in English), except
`src/cithare/glyphs/glyphs.json`, which derives from the Bravura font and
stays under the SIL OFL 1.1 (`src/cithare/glyphs/glyphs.json.LICENSE`); the
rest of `src/cithare/glyphs/` is our code, under CeCILL-B. The OFL does not apply
to the PDFs Cithare produces.
