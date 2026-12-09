(** Drawing {!Glyphs} outlines on a Cairo context in page coordinates
    (millimetres, y down). *)

(** Which point of the glyph goes at the given position. The glyph is rotated
    around that point. *)
type placement =
  | Origin  (** The glyph origin (see {!Glyphs}). *)
  | Center  (** The centre of the glyph's bounding box. *)

val draw :
  Cairo.context ->
  Glyphs.glyph ->
  x:float ->
  y:float ->
  size:float ->
  ?place:placement ->
  ?angle:float ->
  unit ->
  unit
(** [draw cr g ~x ~y ~size ()] fills glyph [g] with the current source, its
    origin (or centre, with [~place:Center]) at [(x, y)]. [size] is the length
    of a staff space, in the units of [cr]. [angle] is in degrees, clockwise on
    the page (default [0.]). The current path is replaced; the transformation
    matrix is left unchanged. *)

val anchor : Glyphs.glyph -> string -> Glyphs.point option
(** [anchor g name] is the SMuFL anchor [name] of [g], in staff spaces relative
    to the glyph origin, y down. *)
