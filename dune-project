(lang dune 3.24)

(name cithare)
(generate_opam_files true)
(formatting (enabled_for ocaml))

(license CECILL-B)
(authors "Tristan Brugère")
(maintainers "Tristan Brugère")

(package
 (name cithare)
 (synopsis "Chord zither score generator (PDF via Cairo)")
 (description
  "Cithare draws scores for the chord zither: a sheet slid under the
strings, where each melody note sits under the string to pluck and the
notes are linked in reading order.")
 (depends
  (ocaml (>= 5.3))
  (dune (>= 3.24))
  (cairo2 (>= 0.6.5))
  (alcotest :with-test)
  (ocamlformat (and :with-dev-setup (= 0.29.0)))))
