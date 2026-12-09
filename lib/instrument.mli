(** Geometry of a chord zither and of the sheet slid under its strings.

    All lengths are in millimetres, in page coordinates: origin at the top left
    corner of the page, x to the right, y downwards. Defaults come from the
    example sheets (see [docs/exploratory_research/notation-cithare.md]); they
    are not measurements of a real instrument. *)

type t = {
  page_width : float;
  page_height : float;
  string_spacing : float;  (** Distance between two adjacent strings. *)
  first_string_x : float;
      (** x of the leftmost string drawn on the sheet (the thick line). *)
  cut_angle : float;
      (** Angle of the cut line from the vertical, in degrees. The line goes
          down to the right. *)
  cut_top_offset : float;
      (** Where the cut line crosses the top of the page, measured from the
          instrument's lowest string. *)
}

val default : t

val string_x : t -> int -> float
(** [string_x t i] is the x of the [i]-th string drawn on the sheet, [0] being
    the leftmost. *)

val string_count : t -> int
(** Number of strings that fit on the page width. *)

val cut_line : t -> shift:int -> (float * float) * (float * float)
(** End points of the cut line, from the top edge of the page to the point where
    it leaves the page. [shift] is how many strings above the instrument's
    lowest string the sheet starts: the cut moves left by [shift] string
    spacings so that notes stay under their strings once the sheet is cut and
    set on the instrument. *)
