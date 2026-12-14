-- Stage 4 (Dee, Dec 13): the design room. It only shows; nothing in it writes to a lane. Born OFF.
INSERT INTO switches (key) VALUES ('DESIGN_ROOM') ON CONFLICT (key) DO NOTHING;
