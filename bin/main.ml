(* Draws an empty sheet (strings, thick first string, cut line) to the PDF
   named on the command line. A smoke test of the Cairo toolchain until the
   real renderer exists. *)

let mm_to_pt = 72. /. 25.4

let draw_sheet cr (t : Cithare.Instrument.t) =
  Cairo.scale cr mm_to_pt mm_to_pt;
  Cairo.set_source_rgb cr 0.8 0.8 0.8;
  Cairo.set_line_width cr 0.2;
  List.init (Cithare.Instrument.string_count t) Fun.id
  |> List.iter (fun i ->
      let x = Cithare.Instrument.string_x t i in
      Cairo.move_to cr x 0.;
      Cairo.line_to cr x t.page_height;
      Cairo.stroke cr);
  Cairo.set_source_rgb cr 0.2 0.2 0.2;
  Cairo.set_line_width cr 0.8;
  Cairo.move_to cr (Cithare.Instrument.string_x t 0) 0.;
  Cairo.line_to cr (Cithare.Instrument.string_x t 0) t.page_height;
  Cairo.stroke cr;
  let (x0, y0), (x1, y1) = Cithare.Instrument.cut_line t ~shift:0 in
  Cairo.set_dash cr [|2.; 1.|];
  Cairo.set_line_width cr 0.3;
  Cairo.move_to cr x0 y0;
  Cairo.line_to cr x1 y1;
  Cairo.stroke cr

let () =
  match Sys.argv with
  | [|_; out|] ->
      let t = Cithare.Instrument.default in
      let surface =
        Cairo.PDF.create out ~w:(t.page_width *. mm_to_pt)
          ~h:(t.page_height *. mm_to_pt)
      in
      let cr = Cairo.create surface in
      draw_sheet cr t;
      Cairo.Surface.finish surface
  | _ ->
      prerr_endline "usage: cithare OUT.pdf";
      exit 2
