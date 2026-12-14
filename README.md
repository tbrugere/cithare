# Cithare

Chord zither score generator: reads a song (MusicXML or ABC) and draws the
sheet that slides under the strings of a chord zither, as a PDF to print.

- picks the key with the most playable chords for the instrument;
- simplifies the rhythm (ties, short rests, half-note beats) so the sheet
  stays readable;
- lists the song's chords, and how to retune the zither for the missing ones.

## Use

    uvx cithare song.musicxml                  # writes /tmp/partition.pdf
    uvx cithare song.abc out.pdf --open
    uvx cithare song.abc verse.pdf --measures 9-16 --transpose -2
    uvx cithare song.abc out.pdf --stats       # what came out, and options to try
    uvx cithare --help

The instrument (lowest note, string spacing, chord groups...) and the page
are set once:

    uvx cithare config                         # print the configuration
    uvx cithare config --string-spacing "9.2 mm"

A window (in French) is also available:

    uvx --from "cithare[gui]" cithare-gui

Pycairo is built from source on Linux and macOS: it needs cairo and
pkg-config (`apt install libcairo2-dev pkg-config`, `brew install cairo
pkgconf`).

## License

CeCILL-B (`LICENSE`, `LICENSE.en`), except `src/cithare/glyphs/glyphs.json`,
derived from the Bravura font, under the SIL OFL 1.1.
