#!/usr/bin/env python3
"""Adds the checksums that klayout_maximal.py needs to parts run by another script.

  stamp_parts.py GDS PARTS --pdk DIR

Run it on the machine that ran the parts, with the files where they were. PARTS
holds NAME.drc, NAME.out, NAME.lyrdb and NAME.json for each part. It refuses a
part that read another file, or that is older than the GDS or the rule files.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from klayout_drc import RUNSET, rules_hash, sha256


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("gds", type=Path)
    parser.add_argument("parts", type=Path)
    parser.add_argument("--pdk", type=Path, required=True, help=".../ihp-sg13g2")
    args = parser.parse_args()
    version = subprocess.run(
        ["klayout", "-v"], capture_output=True, text=True, check=True
    ).stdout.strip()
    source = {
        "gds": sha256(args.gds),
        "rule_files": rules_hash(args.pdk),
        "klayout": version,
    }
    deck = args.pdk / RUNSET.parent / "rule_decks/sg13g2_maximal.drc"
    newest = max(args.gds.stat().st_mtime, deck.stat().st_mtime)
    done = failed = 0
    for script in sorted(args.parts.glob("*.drc")):
        record, out = script.with_suffix(".json"), script.with_suffix(".out")
        problem = data = None
        try:
            data = json.loads(record.read_text())
            read = re.search(r"maximum runset on (.+)$", out.read_text(), re.M)
            if not read or Path(read[1]).resolve() != args.gds.resolve():
                problem = f"it read {read and read[1]}"
            elif not newest < script.stat().st_mtime <= out.stat().st_mtime:
                problem = "the GDS, the deck or the script is newer than the run"
        except (OSError, ValueError) as error:
            problem = str(error)
        if problem:
            print(f"FAIL  {script.stem}: {problem}")
            failed += 1
            continue
        if "gds" not in data:
            data |= {**source, "script": sha256(script), "stamped": True}
            record.write_text(json.dumps(data) + "\n")
        done += 1
    print(f"{done} parts stamped, {failed} refused, GDS {source['gds']}")
    return bool(failed or not done)


if __name__ == "__main__":
    sys.exit(main())
