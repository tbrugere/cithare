# Cithare

Chord zither score generator: OCaml, PDF drawn with Cairo (and Pango for
text, later).

## Build

dune 3.24 package management, same toolchain as Herbier: the `dune` and
`ocamlformat` binaries come from the `herbier` opam switch, the compiler and
libraries from `dune.lock/` (solved against the opam-repository commit
pinned in `dune-workspace`). System deps: `cairo` and `pkgconf` (Homebrew).

    export PATH=$HOME/.opam/herbier/bin:$PATH
    dune build && dune test
    dune exec cithare -- out.pdf   # empty sheet, Cairo smoke test
    dune fmt

## Docs

- `docs/exploratory_research/notation-cithare.md` — the score format, from
  the example sheets; default instrument parameters.
- `docs/layout.md` — melody layout problem and decisions.
- `docs/exploratory_research/document-generation.md` — why Cairo + Pango.

## Rules

- `exemples/` holds copyrighted scores: never commit, copy or quote them.
