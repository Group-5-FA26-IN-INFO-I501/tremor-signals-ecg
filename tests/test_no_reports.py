from check_no_data import bad_paths


def test_reports_folder_is_blocked():
    assert bad_paths(["reports/real/figures/roc_curves.png", "reports/tables/x.txt"])
    assert bad_paths(["docs/reports.md", "src/tremor/run_analysis.py"]) == []
