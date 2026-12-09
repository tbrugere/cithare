type t = {
  page_width : float;
  page_height : float;
  string_spacing : float;
  first_string_x : float;
  cut_angle : float;
  cut_top_offset : float;
}

let default =
  {
    page_width = 210.;
    page_height = 297.;
    string_spacing = 9.;
    first_string_x = 11.5;
    cut_angle = 33.;
    cut_top_offset = 117.;
  }

let string_x t i = t.first_string_x +. (float_of_int i *. t.string_spacing)

let string_count t =
  int_of_float ((t.page_width -. t.first_string_x) /. t.string_spacing) + 1

let cut_line t ~shift =
  let x0 =
    t.first_string_x
    +. t.cut_top_offset
    -. (float_of_int shift *. t.string_spacing)
  in
  let slope = Float.tan (t.cut_angle *. Float.pi /. 180.) in
  (* Leave the page by its right edge or its bottom edge, whichever comes
     first. *)
  let y_right = (t.page_width -. x0) /. slope in
  let bottom =
    match y_right <= t.page_height with
    | true -> (t.page_width, y_right)
    | false -> (x0 +. (t.page_height *. slope), t.page_height)
  in
  ((x0, 0.), bottom)
