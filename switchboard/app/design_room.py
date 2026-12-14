"""THE DESIGN ROOM (Stage 4; design BREA_BRAIN_AND_SUPPORT_DESIGN.html Part A2). It only SHOWS what Dee's Claude chats
produce; nothing here writes to a lane, and Brea doesn't spec here. Switch DESIGN_ROOM (born OFF). Reading goes through
the agent's file room (FILE_ROOM must be on too) with the deny list, read-only.
  drafting table  -> every lane's spec files (<lane>\specs\*.md / *.html)
  wall screens    -> website designs and mock-ups: each FACTORY_PROJECTS project's pages and pictures, plus each lane's
                     own design / mock-up files (names with "design" or "mock")
  checklist panel -> the status board's checklists and bars (opens the Status board)
  lectern         -> the free idea pad
  door plate      -> just the name, engraved"""
import re

SPEC = re.compile(r"\.(md|html?)$", re.I)
SHOW = re.compile(r"\.(html?|png|jpe?g|webp|pdf)$", re.I)
DESIGNISH = re.compile(r"(design|mock)", re.I)


def pick(lane: dict, root_entries: list, spec_entries: list) -> tuple[list, list]:
    specs = [{"lane": lane["key"], "lane_name": lane["name"], "path": "specs/" + e["name"], "mtime": e.get("mtime")}
             for e in spec_entries if not e.get("dir") and SPEC.search(e["name"])]
    designs = [{"lane": lane["key"], "lane_name": lane["name"], "path": e["name"], "mtime": e.get("mtime")}
               for e in root_entries if not e.get("dir") and SHOW.search(e["name"])
               and (lane.get("kind") == "project" or DESIGNISH.search(e["name"]))]
    return specs, designs
