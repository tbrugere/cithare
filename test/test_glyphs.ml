open Cithare

let names = List.map (fun (g : Glyphs.glyph) -> g.name) Glyphs.all
let for_each_glyph check () = List.iter check Glyphs.all

let non_empty_outline (g : Glyphs.glyph) =
  Alcotest.(check bool) (g.name ^ " has commands") true (g.outline <> []);
  Alcotest.(check bool)
    (g.name ^ " starts with a move")
    true
    (match g.outline with Glyphs.Move_to _ :: _ -> true | _ -> false);
  Alcotest.(check bool)
    (g.name ^ " ends closed") true
    (match List.rev g.outline with
    | Glyphs.Close_path :: _ -> true
    | _ -> false)

(* End points of segments lie on the outline, hence inside a tight bounding
   box; control points may not. *)
let end_points (outline : Glyphs.command list) =
  List.filter_map
    (function
      | Glyphs.Move_to p | Line_to p | Curve_to (_, _, p) -> Some p
      | Close_path -> None)
    outline

let sane_bbox (g : Glyphs.glyph) =
  let {Glyphs.left; top; right; bottom} = g.bbox in
  let eps = 1e-3 in
  Alcotest.(check bool) (g.name ^ " has width") true (right > left);
  Alcotest.(check bool) (g.name ^ " has height, y down") true (bottom > top);
  Alcotest.(check bool)
    (g.name ^ " fits in 5 staff spaces")
    true
    (right -. left < 5. && bottom -. top < 5.);
  Alcotest.(check bool)
    (g.name ^ " near its origin")
    true
    (left > -1. && left < 1. && top > -5. && bottom < 5.);
  end_points g.outline
  |> List.iter (fun ({x; y} : Glyphs.point) ->
      Alcotest.(check bool)
        (Printf.sprintf "%s point (%g, %g) in bbox" g.name x y)
        true
        (x >= left -. eps
        && x <= right +. eps
        && y >= top -. eps
        && y <= bottom +. eps))

let unique_names () =
  Alcotest.(check int)
    "no duplicate" (List.length names)
    (List.length (List.sort_uniq String.compare names))

let expected_glyphs () =
  [
    "noteheadBlack";
    "noteheadHalf";
    "noteheadWhole";
    "flag8thUp";
    "flag8thDown";
    "flag16thUp";
    "flag16thDown";
    "restWhole";
    "restHalf";
    "restQuarter";
    "rest8th";
    "rest16th";
    "augmentationDot";
    "repeatDots";
    "segno";
    "coda";
  ]
  |> List.iter (fun n ->
      Alcotest.(check bool) (n ^ " present") true (List.mem n names))

let close = Alcotest.float 1e-6

let black_head_stem_anchors () =
  let g = Glyphs.notehead_black in
  match (Glyph_draw.anchor g "stemUpSE", Glyph_draw.anchor g "stemDownNW") with
  | Some up, Some down ->
      Alcotest.check close "up stem on the right edge" g.bbox.right up.x;
      Alcotest.(check bool) "up stem above the middle (y down)" true (up.y < 0.);
      Alcotest.check close "down stem on the left edge" g.bbox.left down.x;
      Alcotest.(check bool)
        "down stem below the middle (y down)" true (down.y > 0.)
  | _ -> Alcotest.fail "noteheadBlack lacks stem anchors"

let black_head_one_staff_space () =
  let b = Glyphs.notehead_black.bbox in
  Alcotest.check close "height" 1. (b.bottom -. b.top)

let flags_point_the_right_way () =
  Alcotest.(check bool)
    "8th up flag hangs below the stem end" true
    (Glyphs.flag_8th_up.bbox.bottom > 1.);
  Alcotest.(check bool)
    "8th down flag rises above the stem end" true
    (Glyphs.flag_8th_down.bbox.top < -1.)

let tests =
  ( "glyphs",
    [
      Alcotest.test_case "non-empty outlines" `Quick
        (for_each_glyph non_empty_outline);
      Alcotest.test_case "sane bounding boxes" `Quick (for_each_glyph sane_bbox);
      Alcotest.test_case "unique names" `Quick unique_names;
      Alcotest.test_case "expected glyphs" `Quick expected_glyphs;
      Alcotest.test_case "noteheadBlack stem anchors" `Quick
        black_head_stem_anchors;
      Alcotest.test_case "noteheadBlack is one staff space" `Quick
        black_head_one_staff_space;
      Alcotest.test_case "flag directions" `Quick flags_point_the_right_way;
    ] )
