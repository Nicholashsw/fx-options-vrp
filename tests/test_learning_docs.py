"""START_HERE.md and docs/curriculum.md quote only numbers computed by docs/curriculum_numbers.py.

Two checks per document: every registered value it uses appears in it, and every decimal,
comma-grouped or percentage number in its prose is a registered value or a listed setting.
The simulation numbers need marimo; the 2024-08 smile numbers need the derived smile panel.
"""
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("cn", ROOT / "docs" / "curriculum_numbers.py")
cn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cn)

# Inputs and constants, not results: contract terms, strikes, settings, versions.
SETTINGS = {"1.08", "1.06", "1.10", "0.8", "365.25", "1.96", "3.10", "3.12", "0.26", "0.6.2",
            "125,000", "6.5", "1", "3", "5", "7", "8", "9", "60"}
NUM = re.compile(r"(?<![\w.\-+])[-+]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|(?<![\w.\-+])[-+]?\d+\.\d+|"
                 r"(?<![\w.\-+])[-+]?\d+(?=%)")
SIM_KEYS = {"sim_mean", "sim_pos", "sim_q1", "sim_q1_24", "sim_skew", "sim_err_daily",
            "sim_err_24", "sim_cost_daily", "sim_cost_24", "sim_jump_err"}
PANEL_KEYS = {"j_atm_0801", "j_atm_0805", "j_rr_0801", "j_rr_0805"}


def prose(name):
    t = (ROOT / name).read_text(encoding="utf-8").replace("−", "-")
    t = re.sub(r"```.*?```", " ", t, flags=re.S)
    t = re.sub(r"`[^`]*`", " ", t)
    t = re.sub(r"\$\$.*?\$\$", " ", t, flags=re.S)
    return re.sub(r"\$[^$]*\$", " ", t)


@pytest.fixture(scope="module")
def numbers():
    have_marimo = importlib.util.find_spec("marimo") is not None
    out = cn.all_numbers(with_sim=have_marimo, with_panel=True)
    return out, have_marimo


@pytest.mark.parametrize("doc", ["START_HERE.md", "docs/curriculum.md"])
def test_every_number_is_registered(doc, numbers):
    vals, have_marimo = numbers
    known = {v.lstrip("+") for v in vals.values()} | SETTINGS
    bad = [m.group() for m in NUM.finditer(prose(doc)) if m.group().lstrip("+") not in known]
    if bad and (not have_marimo or not PANEL_KEYS <= set(vals)):
        pytest.skip("simulation or smile-panel numbers cannot be computed here")
    assert not bad, f"unregistered numbers in {doc}: {bad}"


def test_curriculum_quotes_the_computed_values(numbers):
    vals, _ = numbers
    text = prose("docs/curriculum.md")
    not_quoted = {"best_t_is_top1", "n_variants", "y2022_neg", "static_t21", "smile_months",
                  "straddle8_usd"}
    assert vals["best_t_is_top1"] == "True"
    missing = {k: v for k, v in vals.items()
               if k not in not_quoted and v.lstrip("+") not in text}
    assert not missing, missing
