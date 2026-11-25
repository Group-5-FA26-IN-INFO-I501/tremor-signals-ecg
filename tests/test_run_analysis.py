"""Acceptance tests for src/tremor/run_analysis.py (brief 013).

Each part is run on the synthetic analysis table (load functions monkeypatched) and its output must pass
tools/check_outputs.py with suppression on, since run_analysis suppresses small counts. Parts whose module is not
merged yet are skipped, so this suite passes on main today and fully once M06 to M09 land.
"""
from pathlib import Path

import pandas as pd
import pytest

from tremor import run_analysis as ra

REQUIRES = {
    "quality": ["tremor.quality"],
    "stats": ["tremor.stats", "tremor.quality"],
    "effects": ["tremor.effect_sizes"],
    "distribution": ["tremor.distribution", "tremor.quality"],
    "models": ["tremor.modeling"],
    "checks": ["tremor.model_checks", "tremor.modeling"],
    "figures": ["tremor.plots", "tremor.modeling"],
}
STEP_NAMES = ["all ECGs", "ED or hospital ECGs", "eligible ECGs", "patients with an index ECG", "matched cohort"]


@pytest.fixture
def synth(monkeypatch, tmp_path):
    from tremor.synthetic import make_analysis_table, make_lead_table
    table = make_analysis_table()
    leads = make_lead_table(table)
    (tmp_path / "tables").mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"step": STEP_NAMES, "count": [2000, 1400, 1200, 1000, len(table)]}).to_csv(
        tmp_path / "tables" / "cohort_steps.csv", index=False)
    monkeypatch.setattr(ra, "load_table", lambda env: table)
    monkeypatch.setattr(ra, "load_leads", lambda env: leads)
    return table, str(tmp_path)


def test_parts_list():
    assert ra.PARTS == ["quality", "stats", "effects", "distribution", "models", "checks", "figures"]


@pytest.mark.parametrize("part", ra.PARTS)
def test_part_output_passes_check_outputs(part, synth):
    for module in REQUIRES[part]:
        pytest.importorskip(module)
    from tools import check_outputs as co
    _, root = synth
    ra.run_part(part, "prod", root)
    problems = co.check_part(Path(root), part, suppression=True)
    assert problems == [], problems


def test_small_counts_are_suppressed(synth):
    pytest.importorskip("tremor.quality")
    _, root = synth
    ra.run_part("quality", "prod", root)
    leads = pd.read_csv(Path(root) / "tables" / "lead_counts.csv")
    joined = " ".join(leads.astype(str).to_numpy().ravel())
    assert "<11" in joined


def test_main_runs_a_part_and_prints_paths(synth, capsys):
    pytest.importorskip("tremor.modeling")
    _, root = synth
    rc = ra.main(["--env", "prod", "--part", "models", "--root", root])
    assert rc == 0
    assert "summary.csv" in capsys.readouterr().out
