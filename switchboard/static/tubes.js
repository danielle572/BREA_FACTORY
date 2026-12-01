/* The glass tubes, measured in each picture's own 1376x768 pixels (re-traced 2026-12-01 from 4x zooms).
   kind "run":  a straight tube from [x1,y1] to [x2,y2], always left to right, so the code reads along it the right way up.
                win = the stretches of real glass along it (distance from the start); code shows only there.
   kind "drop": an upright tube at x, from y1 down to y2. Letters stand upright, one under the other.
   w = the inside width of the glass. At most 6 moving lines per room. */
window.TUBES = /*TUBES_JSON*/{
 "floor": {"tone": "deep", "font": 13, "lines": [
   {"kind": "run", "p": [246, 240.5, 1130, 240.5], "w": 17, "win": [[2, 124], [186, 314], [377, 506], [567, 694], [757, 884]], "dur": 30},
   {"kind": "run", "p": [269, 284.5, 1107, 284.5], "w": 16, "win": [[2, 119], [182, 299], [360, 476], [536, 656], [718, 836]], "dur": 34},
   {"kind": "drop", "x": 405.5, "y1": 264, "y2": 311, "w": 19, "dur": 6},
   {"kind": "drop", "x": 596.5, "y1": 264, "y2": 311, "w": 19, "dur": 7},
   {"kind": "drop", "x": 779.5, "y1": 264, "y2": 311, "w": 19, "dur": 6.5},
   {"kind": "drop", "x": 969.5, "y1": 264, "y2": 311, "w": 19, "dur": 7.5}]},
 "night": {"tone": "bright", "font": 13, "lines": [
   {"kind": "run", "p": [246, 241, 1130, 241], "w": 17, "win": [[2, 124], [186, 314], [377, 506], [567, 694], [757, 884]], "dur": 34},
   {"kind": "run", "p": [269, 285, 1107, 285], "w": 16, "win": [[2, 119], [182, 299], [360, 476], [536, 656], [718, 836]], "dur": 38},
   {"kind": "drop", "x": 215, "y1": 264, "y2": 310, "w": 22, "dur": 7},
   {"kind": "drop", "x": 405.5, "y1": 264, "y2": 310, "w": 19, "dur": 6.5},
   {"kind": "drop", "x": 969.5, "y1": 264, "y2": 310, "w": 19, "dur": 7.5},
   {"kind": "drop", "x": 1162, "y1": 264, "y2": 310, "w": 22, "dur": 7}]},
 "workshop": {"tone": "deep", "font": 13, "lines": [
   {"kind": "run", "p": [476, 286.5, 901, 286.5], "w": 13, "win": [[2, 96], [152, 189], [223, 272], [328, 424]], "dur": 20, "font": 11.5},
   {"kind": "run", "p": [334, 255, 432, 305], "w": 19, "win": [[2, 108]], "dur": 11},
   {"kind": "run", "p": [942, 308, 1044, 257], "w": 19, "win": [[2, 112]], "dur": 11.5},
   {"kind": "drop", "x": 295, "y1": 277, "y2": 391, "w": 25, "dur": 9, "font": 15},
   {"kind": "drop", "x": 682, "y1": 276, "y2": 391, "w": 25, "dur": 8.5, "font": 15},
   {"kind": "drop", "x": 1079, "y1": 277, "y2": 391, "w": 26, "dur": 9.5, "font": 15}]}
}/*END_TUBES_JSON*/;
window.TUBE_CODE = ["plan()  build()  test()  review()  ship()", "if verified: review()   queue.next()   status.ok",
  "approve(dee)   run(bench)   check(proof)"];
window.TUBE_WORDS = ["code", "test", "ship", "plan"];
window.TUBE_WORDS_LONG = ["build", "check", "proof"];
