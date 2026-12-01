/* Glass-tube centrelines, traced by hand in each picture's own 1376x768 pixels (checked with Pillow previews in
   switchboard/tube_previews/). Only M, L and Q commands. w = the tube's inner width (code is clipped to it). */
window.TUBES = /*TUBES_JSON*/{
 "floor": {"font": 12, "lines": [
   {"d": "M205,240 L1165,240", "w": 16, "dur": 26},
   {"d": "M212,284 L1160,284", "w": 16, "dur": 30, "rev": true},
   {"d": "M405,250 L405,312", "w": 18, "dur": 5},
   {"d": "M597,248 L597,310", "w": 18, "dur": 6},
   {"d": "M780,252 L780,306", "w": 18, "dur": 5.5},
   {"d": "M970,252 L970,306", "w": 18, "dur": 6.5}]},
 "night": {"font": 12, "lines": [
   {"d": "M205,242 L1165,242", "w": 16, "dur": 30},
   {"d": "M212,284 L1160,284", "w": 16, "dur": 34, "rev": true},
   {"d": "M214,260 L214,306", "w": 18, "dur": 6},
   {"d": "M405,258 L405,306", "w": 18, "dur": 5},
   {"d": "M970,260 L970,306", "w": 18, "dur": 5.5},
   {"d": "M1162,262 L1162,308", "w": 18, "dur": 6.5}]},
 "workshop": {"font": 17, "lines": [
   {"d": "M298,395 L298,268 Q299,250 318,254 L450,302", "w": 24, "dur": 9},
   {"d": "M682,395 L682,248", "w": 24, "dur": 7},
   {"d": "M1079,395 L1079,268 Q1079,252 1062,254 L930,312", "w": 24, "dur": 9.5},
   {"d": "M420,302 L420,395", "w": 20, "dur": 5},
   {"d": "M930,318 L930,395", "w": 20, "dur": 5.5},
   {"d": "M470,288 L915,290", "w": 16, "dur": 16, "rev": true}]}
}/*END_TUBES_JSON*/;
window.TUBE_CODE = ["def ship(): return proof", "if verified: review()", "queue.next() -> bench 2",
  "artifact ✓ fresh", "approve(note) ≥ 20", "status: online · 3 benches", "git status --short", "EXPECTED_ARTIFACT: out.md"];
window.TUBE_BITS = ["01 ✓", "→ ok", "1010", "0x2A", "✓ ✓", "{ }"];   /* for the short tubes */
