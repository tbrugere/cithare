type placement = Origin | Center

let path cr (outline : Glyphs.command list) =
  List.iter
    (function
      | Glyphs.Move_to {x; y} -> Cairo.move_to cr x y
      | Line_to {x; y} -> Cairo.line_to cr x y
      | Curve_to (p1, p2, p3) -> Cairo.curve_to cr p1.x p1.y p2.x p2.y p3.x p3.y
      | Close_path -> Cairo.Path.close cr)
    outline

let reference (g : Glyphs.glyph) = function
  | Origin -> (0., 0.)
  | Center ->
      ((g.bbox.left +. g.bbox.right) /. 2., (g.bbox.top +. g.bbox.bottom) /. 2.)

let draw cr (g : Glyphs.glyph) ~x ~y ~size ?(place = Origin) ?(angle = 0.) () =
  let rx, ry = reference g place in
  Cairo.save cr;
  Cairo.translate cr x y;
  Cairo.rotate cr (angle *. Float.pi /. 180.);
  Cairo.scale cr size size;
  Cairo.translate cr (-.rx) (-.ry);
  Cairo.Path.clear cr;
  path cr g.outline;
  Cairo.set_fill_rule cr Cairo.WINDING;
  Cairo.fill cr;
  Cairo.restore cr

let anchor (g : Glyphs.glyph) name = List.assoc_opt name g.anchors
