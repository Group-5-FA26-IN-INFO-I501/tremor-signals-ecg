import pandas as pd
import pytest
from matplotlib.figure import Figure

from check_outputs import CONTRACT, PARTS, check_part, main


def valid_frame(columns, rules):
    n = rules.get("rows", 3)
    df = pd.DataFrame({c: [0.5] * n for c in columns})
    for c in columns:
        if c in ("variable", "feature", "feature_set", "model", "test", "subset", "step"):
            df[c] = [f"{c}{i}" for i in range(n)]
    for c in rules.get("counts", []):
        df[c] = [0, 50, "<11"][:n] + [60] * max(0, n - 3)
    if "non_increasing" in rules:
        df[rules["non_increasing"]] = list(range(1000, 1000 - 10 * n, -10))
    if "tremor_n_leads" in columns:
        df["tremor_n_leads"] = list(range(n))
    return df


def write_valid(root, part):
    for rel, columns, rules in CONTRACT[part]:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if columns is None:
            fig = Figure(figsize=(2, 2))
            fig.add_subplot(111).plot([0, 1], [0, 1])
            fig.savefig(path)
        else:
            valid_frame(columns, rules).to_csv(path, index=False)


@pytest.mark.parametrize("part", PARTS)
def test_valid_outputs_pass(tmp_path, part):
    write_valid(tmp_path, part)
    assert check_part(tmp_path, part) == []


def test_missing_file_and_wrong_columns(tmp_path):
    assert any("missing" in p for p in check_part(tmp_path, "effects"))
    write_valid(tmp_path, "effects")
    df = pd.read_csv(tmp_path / "tables/effect_sizes.csv").drop(columns=["ci_high"])
    df.to_csv(tmp_path / "tables/effect_sizes.csv", index=False)
    assert any("columns are not exactly" in p for p in check_part(tmp_path, "effects"))


def test_ranges_and_intervals(tmp_path):
    write_valid(tmp_path, "checks")
    f = tmp_path / "results/auc_ci.csv"
    df = pd.read_csv(f)
    df.loc[0, "auc"] = 1.7
    df.loc[1, "ci_low"], df.loc[1, "ci_high"] = 0.9, 0.2
    df.to_csv(f, index=False)
    problems = check_part(tmp_path, "checks")
    assert any("auc has values outside 0 to 1" in p for p in problems)
    assert any("ci_low is greater than ci_high" in p for p in problems)


def test_unsuppressed_small_counts_fail_only_for_real_data(tmp_path):
    write_valid(tmp_path, "quality")
    f = tmp_path / "tables/lead_counts.csv"
    df = pd.read_csv(f)
    df["case_count"] = df["case_count"].astype(object)
    df.loc[3, "case_count"] = 4
    df.to_csv(f, index=False)
    assert any("unsuppressed small counts" in p for p in check_part(tmp_path, "quality"))
    assert check_part(tmp_path, "quality", suppression=False) == []


def test_cohort_counts_must_not_increase(tmp_path):
    write_valid(tmp_path, "cohort")
    f = tmp_path / "tables/cohort_steps.csv"
    df = pd.read_csv(f)
    df.loc[2, "count"] = 5000
    df.to_csv(f, index=False)
    assert any("increases" in p for p in check_part(tmp_path, "cohort"))


def test_bad_png(tmp_path):
    write_valid(tmp_path, "figures")
    (tmp_path / "figures/roc_curves.png").write_text("not a png")
    assert check_part(tmp_path, "figures") == ["{}: not a valid PNG figure".format((tmp_path / "figures/roc_curves.png").as_posix())]


def test_messages_never_contain_values(tmp_path, capsys):
    write_valid(tmp_path, "stats")
    f = tmp_path / "tables/compare_continuous.csv"
    df = pd.read_csv(f)
    df.loc[0, "p_value"] = 7.123456
    df.to_csv(f, index=False)
    assert main(["--root", str(tmp_path), "--part", "stats"]) == 1
    assert "7.12" not in capsys.readouterr().out


def test_main_ok_and_all(tmp_path, capsys):
    for part in PARTS:
        write_valid(tmp_path, part)
    assert main(["--root", str(tmp_path), "--part", "all"]) == 0
    assert capsys.readouterr().out.startswith("ok:")
