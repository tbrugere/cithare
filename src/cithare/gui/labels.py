"""French labels and help of the window's fields, by argument
destination. Gooey shows an argument's metavar as its label and its help
under it; the command line keeps its own (English) ones."""

from collections.abc import Iterable
from typing import Any

from cithare import config
from cithare.system import default_output

SCORE: dict[str, tuple[str, str]] = {
    "score": (
        "Partition",
        "Fichier à lire : MusicXML ou ABC",
    ),
    "output": ("PDF", f"Fichier PDF à écrire (par défaut : {default_output()})"),
    "config": (
        "Configuration",
        f"Instrument et page (par défaut : {config.default_path()} s'il "
        "existe, sinon les valeurs intégrées)",
    ),
    "leftmost": (
        "Corde de gauche",
        "Note de la corde la plus à gauche de la feuille, ex. D4 (par "
        "défaut : aussi grave que la note la plus aiguë le permet)",
    ),
    "part": ("Partie", "Partie qui porte la mélodie, à partir de 0"),
    "measures": (
        "Mesures",
        "Mesures à garder, ex. 9-16, 9- ou -16, numérotées comme dans le "
        "fichier (l'anacrouse est la 0) ; par défaut : toutes",
    ),
    "transpose": (
        "Transposition",
        "En demi-tons, ex. -2 (par défaut : la tonalité où le plus "
        "d'accords sont jouables)",
    ),
    "keep_sevenths": (
        "Garder les septièmes",
        "Sinon, un accord de septième est joué comme l'accord simple",
    ),
    "keep_ties": (
        "Garder les liaisons",
        "Sinon, deux notes liées dans une mesure deviennent une seule note, "
        "si une figure l'écrit",
    ),
    "keep_rests": (
        "Garder les silences courts",
        "Sinon, un silence d'au plus la moitié de la note d'avant est absorbé "
        "par elle, et les silences du début sont enlevés",
    ),
    "no_simplify_rhythm": (
        "Rythme tel qu'écrit",
        "Garder les liaisons et les silences courts",
    ),
    "halve_durations": (
        "Diviser les durées par deux",
        "Pour une partition écrite à la blanche : lue à la noire, les "
        "mesures regroupées par deux",
    ),
    "no_measures": (
        "Sans barres de mesure",
        "Les reprises restent ; liaisons et silences fusionnés par-dessus les barres",
    ),
    "double_dots": (
        "Doubles points",
        "Les fusions peuvent donner une figure doublement pointée (par "
        "défaut : un point au plus)",
    ),
    "open": ("Ouvrir le PDF", "Ouvrir le PDF une fois écrit"),
    "stats": (
        "Statistiques",
        "Afficher le bilan : tonalité, accords et ce qu'ils demandent, valeurs "
        "de notes, encart des accords, options à essayer",
    ),
}

CONFIG: dict[str, tuple[str, str]] = {
    "config": (
        "Fichier",
        f"Fichier à modifier (par défaut : {config.default_path()})",
    ),
    "instrument__lowest_note": (
        "Note la plus grave",
        "Note de la corde la plus à gauche de l'instrument, ex. C4",
    ),
    "instrument__string_spacing": (
        "Espacement des cordes",
        "Entre deux cordes voisines, ex. 9 mm",
    ),
    "instrument__strings": (
        "Nombre de cordes",
        "Cordes mélodiques, chromatiques depuis la plus grave, ex. 25",
    ),
    "instrument__frame_height": (
        "Hauteur du cadre",
        "Du pied des cordes à la partie horizontale du cadre : la longueur "
        "des cordes les plus longues, ex. 477 mm",
    ),
    "instrument__slope_start": (
        "Début de la pente",
        "De la corde la plus grave à l'endroit où le cadre commence à "
        "descendre, en travers des cordes, ex. 0 mm",
    ),
    "instrument__wall_angle": (
        "Pente du cadre",
        "Angle avec l'horizontale de la partie en pente, ex. 57 degree",
    ),
    "instrument__chords": (
        "Groupes d'accords",
        "Fondamentales des groupes d'accords majeurs, ex. C G D A E F",
    ),
    "page__width": ("Largeur de la page", "ex. 210 mm"),
    "page__height": ("Hauteur de la page", "ex. 297 mm"),
    "page__first_string_x": (
        "Marge de gauche",
        "Du bord gauche de la page à la corde la plus à gauche, ex. 11.5 mm",
    ),
}


GROUPS = {
    "score": "Partition",
    "simplifications": "Simplifications",
    "advanced": "Avancé",
    "instrument": "Instrument",
    "page": "Page",
}
"""Titles of the argument groups, shown as tabs."""


def translate_groups(groups: Iterable[Any]) -> None:
    """French titles for the argument groups found in `GROUPS`."""
    for group in groups:
        group.title = GROUPS.get(group.title, group.title)


def translate(actions: Iterable[Any], labels: dict[str, tuple[str, str]]) -> None:
    """Set the label (metavar) and help of the `actions` found in
    `labels`."""
    for action in actions:
        if action.dest in labels:
            action.metavar, action.help = labels[action.dest]
