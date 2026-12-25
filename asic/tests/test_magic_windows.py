"""check_signoff.py must refuse every record of Magic's windows but a good one."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

ASIC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ASIC))
import check_signoff  # noqa: E402

KINDS = check_signoff.PLANTED + check_signoff.PLANTED_AT_SRAMS
BAD = {
    "an error": {"errors": [{"rule": "x", "box": [0, 0, 1, 1]}]},
    "other GDS": {"gds": "0"},
    "other script": {"script": "0"},
    "window missing": {"invalid": ["3_3"], "complete": False},
    "planted error missed": {"planted_missed": {"1_1": ["Metal1 width"]}},
    "nothing planted": {"planted": {}, "planted_windows": []},
    "a kind not planted": {"planted": {k: 1 for k in KINDS if k != "Activ width"}},
    "none at the SRAMs": {"planted": {k: 1 for k in check_signoff.PLANTED}},
}


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setattr(check_signoff, "is_chip", lambda path: True)
    gds = tmp_path / "final" / "gds" / "chip.gds"
    gds.parent.mkdir(parents=True)
    gds.write_bytes(b"layout")
    script = (ASIC / "chip" / "magic_drc_windows.py").read_bytes()

    def result(**changes):
        record = {
            "gds": hashlib.sha256(b"layout").hexdigest(),
            "script": hashlib.sha256(script).hexdigest(),
            "windows": 2,
            "invalid": [],
            "complete": True,
            "errors": [],
            "planted_windows": ["1_1"],
            "planted": {kind: 1 for kind in KINDS},
            "planted_missed": {},
        }
        path = tmp_path / "final" / "magic_windows.json"
        path.write_text(json.dumps(record | changes))
        return check_signoff.magic_drc_windows(tmp_path)[1]

    return result


def test_good(run):
    assert run()


@pytest.mark.parametrize("change", BAD.values(), ids=BAD.keys())
def test_bad(run, change):
    assert not run(**change)


def test_no_record(tmp_path):
    assert check_signoff.magic_drc_windows(tmp_path) == (None, False)
