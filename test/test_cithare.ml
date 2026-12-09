open Cithare

let close = Alcotest.float 1e-6
let t = Instrument.default

let string_x () =
  Alcotest.check close "first string" 11.5 (Instrument.string_x t 0);
  Alcotest.check close "third string" 29.5 (Instrument.string_x t 2)

let string_count () =
  Alcotest.(check int) "strings on A4" 23 (Instrument.string_count t)

let cut_starts_at_offset () =
  let (x, y), _ = Instrument.cut_line t ~shift:0 in
  Alcotest.check close "top x" 128.5 x;
  Alcotest.check close "top y" 0. y

let cut_moves_left_with_shift () =
  let (x0, _), _ = Instrument.cut_line t ~shift:0 in
  let (x3, _), _ = Instrument.cut_line t ~shift:3 in
  Alcotest.check close "three strings left" 27. (x0 -. x3)

let cut_leaves_by_right_edge () =
  let _, (x, y) = Instrument.cut_line t ~shift:0 in
  Alcotest.check close "right edge" 210. x;
  Alcotest.(check bool) "inside the page" true (y > 0. && y < 297.)

let () =
  Alcotest.run "cithare"
    [
      ( "instrument",
        [
          Alcotest.test_case "string_x" `Quick string_x;
          Alcotest.test_case "string_count" `Quick string_count;
          Alcotest.test_case "cut starts at offset" `Quick cut_starts_at_offset;
          Alcotest.test_case "cut moves left with shift" `Quick
            cut_moves_left_with_shift;
          Alcotest.test_case "cut leaves by right edge" `Quick
            cut_leaves_by_right_edge;
        ] );
      Test_glyphs.tests;
    ]
