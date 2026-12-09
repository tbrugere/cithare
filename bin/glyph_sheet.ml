(* Draws every glyph of [Cithare.Glyphs] on an A4 PDF, for a visual check:
   bounding box in blue, origin as a red cross, a rotated quarter rest and a
   few glyphs assembled through their anchors. *)

open Cithare

let mm_to_pt = 72. /. 25.4
let space = 4. (* staff space, mm *)
let columns = 4
let cell_w = 45.
let cell_h = 40.

let cross cr x y =
  Cairo.set_source_rgb cr 0.9 0.1 0.1;
  Cairo.set_line_width cr 0.15;
  Cairo.move_to cr (x -. 1.5) y;
  Cairo.line_to cr (x +. 1.5) y;
  Cairo.move_to cr x (y -. 1.5);
  Cairo.line_to cr x (y +. 1.5);
  Cairo.stroke cr

let bbox cr (g : Glyphs.glyph) x y =
  let b = g.bbox in
  Cairo.set_source_rgb cr 0.3 0.5 0.9;
  Cairo.set_line_width cr 0.1;
  Cairo.rectangle cr
    (x +. (b.left *. space))
    (y +. (b.top *. space))
    ~w:((b.right -. b.left) *. space)
    ~h:((b.bottom -. b.top) *. space);
  Cairo.stroke cr

let label cr text x y =
  Cairo.set_source_rgb cr 0.3 0.3 0.3;
  Cairo.select_font_face cr "Helvetica";
  Cairo.set_font_size cr 3.;
  Cairo.move_to cr x y;
  Cairo.show_text cr text

let glyph_cell cr i (g : Glyphs.glyph) =
  let x0 = 10. +. (float (i mod columns) *. cell_w) in
  let y0 = 10. +. (float (i / columns) *. cell_h) in
  let x = x0 +. 15. and y = y0 +. 20. in
  bbox cr g x y;
  Cairo.set_source_rgb cr 0. 0. 0.;
  Glyph_draw.draw cr g ~x ~y ~size:space ();
  cross cr x y;
  label cr g.name x0 (y0 +. cell_h -. 4.)

(* A note with an up stem and an 8th flag, placed through the anchors, next
   to the same with a down stem. *)
let eighth_notes cr x y =
  let head = Glyphs.notehead_black in
  let stem_length = 3.5 in
  let stem (a : Glyphs.point) dir =
    let sx = x +. (a.x *. space) and sy = y +. (a.y *. space) in
    let ey = sy +. (dir *. stem_length *. space) in
    Cairo.set_source_rgb cr 0. 0. 0.;
    Cairo.set_line_width cr (0.12 *. space);
    Cairo.move_to cr sx sy;
    Cairo.line_to cr sx ey;
    Cairo.stroke cr;
    (sx, ey)
  in
  Cairo.set_source_rgb cr 0. 0. 0.;
  Glyph_draw.draw cr head ~x ~y ~size:space ();
  (match Glyph_draw.anchor head "stemUpSE" with
  | Some a ->
      let sx, ey = stem a (-1.) in
      Glyph_draw.draw cr Glyphs.flag_8th_up
        ~x:(sx -. (0.06 *. space))
        ~y:ey ~size:space ()
  | None -> ());
  let x2 = x +. 15. in
  Glyph_draw.draw cr head ~x:x2 ~y ~size:space ();
  match Glyph_draw.anchor head "stemDownNW" with
  | Some a ->
      let sx = x2 +. (a.x *. space) and sy = y +. (a.y *. space) in
      let ey = sy +. (stem_length *. space) in
      Cairo.set_line_width cr (0.12 *. space);
      Cairo.move_to cr (sx +. (0.06 *. space)) sy;
      Cairo.line_to cr (sx +. (0.06 *. space)) ey;
      Cairo.stroke cr;
      Glyph_draw.draw cr Glyphs.flag_16th_down ~x:sx ~y:ey ~size:space ()
  | None -> ()

let rotated_rests cr x y =
  let draw angle dx =
    let cx = x +. dx in
    Cairo.set_source_rgb cr 0. 0. 0.;
    Glyph_draw.draw cr Glyphs.rest_quarter ~x:cx ~y ~size:space ~place:Center
      ~angle ();
    cross cr cx y;
    label cr (Printf.sprintf "restQuarter %g deg" angle) (cx -. 10.) (y +. 12.)
  in
  draw 0. 0.;
  draw 90. 40.;
  draw (-30.) 80.

let () =
  match Sys.argv with
  | [|_; out|] ->
      let surface =
        Cairo.PDF.create out ~w:(210. *. mm_to_pt) ~h:(297. *. mm_to_pt)
      in
      let cr = Cairo.create surface in
      Cairo.scale cr mm_to_pt mm_to_pt;
      List.iteri (glyph_cell cr) Glyphs.all;
      let rows = (List.length Glyphs.all + columns - 1) / columns in
      let y = 10. +. (float rows *. cell_h) +. 15. in
      rotated_rests cr 30. y;
      eighth_notes cr 150. y;
      Cairo.Surface.finish surface
  | _ ->
      prerr_endline "usage: glyph_sheet OUT.pdf";
      exit 2
