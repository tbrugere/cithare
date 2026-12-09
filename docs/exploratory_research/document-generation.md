# Génération de documents depuis OCaml (HTML, PDF)

Date : 2026-12-09

Ce document résume une discussion exploratoire. La plupart des points viennent
de connaissances générales et n'ont **pas été revérifiés** sur les sites des
projets ; ils sont marqués UNVERIFIED quand une version ou un comportement
précis compte. Seuls les paquets opam ont été vérifiés, dans l'index local
(opam 2.5.2).

## Décision

**Rendu direct avec Cairo et Pango.** Une partition pour cithare est un
dessin à coordonnées absolues (positions de cordes au millimètre, segments,
têtes de note), pas du texte qui coule. Un moteur de mise en page (HTML/CSS,
Typst, LaTeX) n'apporte presque rien et ajoute une dépendance externe.

- Cairo produit le PDF (et le SVG ou le PNG pour un aperçu) avec un contrôle
  exact de l'échelle.
- Pango s'occupe du texte : titres, libellés d'accords, polices, mesure du
  texte pour éviter les chevauchements.

### Bindings OCaml (index opam local, 2026-12-09)

| Paquet | Version | Remarque |
|---|---|---|
| `cairo2` | 0.6.5 | Binding Cairo, avec les surfaces PDF, SVG et PNG |
| `cairo2-pango` | 0.6.5 | « for Gtk2 » : dépend de `lablgtk` (GTK2), une dépendance lourde et ancienne |
| `lablgtk3` | 3.1.5-1 | Contient des bindings Pango ; leur interopérabilité avec un contexte `cairo2` reste à vérifier (UNVERIFIED) |

Piste à explorer : écrire nous-mêmes quelques stubs C ou `ctypes` pour
PangoCairo (`pango_cairo_create_layout`, `pango_layout_set_text`,
`pango_layout_get_extents`, `pango_cairo_show_layout`). Une poignée de
fonctions suffit, sans tirer GTK.

## Options écartées et pourquoi

### Génération de HTML (templating)

| Approche | Bibliothèques | Commentaire |
|---|---|---|
| DSL typé | TyXML (+ `tyxml-ppx`) | Validité du HTML vérifiée à la compilation ; erreurs de type parfois obscures |
| DSL léger | dream-html / pure-html | Simple, pensé pour Dream et htmx |
| Template compilé | Dream EML (`.eml.html`) | HTML avec de l'OCaml embarqué |
| Templates à l'exécution | Jingoo (syntaxe Jinja2), ocaml-mustache | Rien n'est vérifié à la compilation |
| Côté client | Melange + ReasonReact, js_of_ocaml + Tyxml_js, Brr | Pour une UI web |

Ce sera utile si Cithare a un jour une interface web, mais pas pour produire
le PDF.

### HTML vers PDF

Aucun moteur de mise en page CSS n'est écrit en OCaml. Il faudrait appeler un
outil externe :

- **WeasyPrint** (CLI, dépendance Python) : bon support de CSS Paged Media.
- **Chromium headless** (`--print-to-pdf`) : très bon CSS d'écran, Paged Media
  limité sauf avec Paged.js.
- **Firefox** : pas de CLI print-to-PDF fiable. Il faut passer par WebDriver
  (commande W3C *Print*, avec geckodriver) ou par Puppeteer avec WebDriver
  BiDi. Playwright ne sait faire `page.pdf()` qu'avec Chromium. Les boîtes de
  marge `@page` ne sont pas gérées (UNVERIFIED).
- **Gotenberg** (API HTTP, Docker), **Prince** (commercial), **Vivliostyle**.
- wkhtmltopdf : abandonné.

Ces outils n'ont pas été retenus : les positions absolues au millimètre sont
possibles en CSS, mais on y gagnerait une dépendance lourde sans aucun
bénéfice.

### Typst

Système de composition moderne (Rust, Apache 2.0, 2023), en un seul binaire,
qui sert d'alternative à LaTeX. Il a un langage de script intégré, lit le
JSON (`json("data.json")`) et accepte des paramètres CLI (`--input`, lus via
`sys.inputs`).

- **Intégration typique** : OCaml produit un JSON, un template `.typ` fixe le
  lit, puis on lance `typst compile`.
- **Interopérabilité avec LaTeX** : Pandoc convertit le contenu dans les deux
  sens ; le package MiTeX accepte la syntaxe mathématique LaTeX ; les
  templates se réécrivent à la main.
- **Conférences** : templates communautaires sur Typst Universe (NeurIPS,
  ICML, ICLR, IEEE via `charged-ieee`), non officiels.
- **arXiv** : ne compile pas Typst (UNVERIFIED, à revérifier) ; on soumet le
  PDF.

Typst n'a pas été retenu : il serait excellent pour du texte paginé, mais il
est superflu pour un dessin à coordonnées fixes.

### Génération directe sans Pango

- **CamlPDF / cpdf** : manipulation de PDF existants, pas de mise en page.
- **Vg** (Bünzli), avec son rendu PDF `Vgr_pdf` : images vectorielles
  déclaratives. C'est une alternative crédible à Cairo pour le dessin, mais le
  texte y est rudimentaire (pas de mise en forme comme Pango).
- **SATySFi** : système de composition écrit en OCaml, hors sujet ici.
