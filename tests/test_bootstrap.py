import json

import pandas as pd
import pytest

from check_no_data import notebook_has_outputs
from tremor import bootstrap


def test_missing_files(tmp_path):
    ok = tmp_path / "a.csv"
    ok.write_text("x\n1\n")
    empty = tmp_path / "b.csv"
    empty.write_text("")
    files = {"present": ok, "empty": empty, "absent": tmp_path / "c.csv"}
    assert bootstrap.missing_files(files) == ["empty", "absent"]


def test_prod_plan_skips_loaded_pieces():
    counts = {"ecg_records": 100, "machine_measurements": 0, "ecg_context": None, "ecg_diagnosis": 5}
    assert bootstrap.prod_plan(counts) == ["machine", "context"]
    assert bootstrap.prod_plan({t: 1 for t in bootstrap.PROD_TARGET_TABLE.values()}) == []


def test_envs_with_data():
    assert bootstrap.envs_with_data({"demo": {"patients": 100}, "prod": {}}) == ["demo"]
    prod_ready = {"ecg_context": 10, "ecg_diagnosis": 20}
    assert bootstrap.envs_with_data({"demo": {"patients": 0}, "prod": prod_ready}) == ["prod"]
    assert bootstrap.envs_with_data({"prod": {"ecg_context": 10, "ecg_diagnosis": 0}}) == []


def test_env_selection():
    assert bootstrap._envs("both") == ["demo", "prod"]
    assert bootstrap._envs(None) == ["demo", "prod"]
    assert bootstrap._envs(["prod", "both"]) == ["prod", "demo"]
    with pytest.raises(bootstrap.BootstrapError):
        bootstrap._envs("staging")


def test_counts_table_marks_missing():
    df = bootstrap.counts_table({"demo": {"patients": 100}, "prod": {"patients": None}})
    assert df.loc["patients", "demo"] == 100
    assert df.loc["patients", "prod"] == "-"
    assert list(df.index) == list(bootstrap.ALL_TABLES)


def test_prod_requires_confirmation():
    with pytest.raises(bootstrap.BootstrapError, match="credentialed"):
        bootstrap.prod(confirm_credentialed=False)


def test_notebook_output_check():
    clean = {"cells": [{"cell_type": "code", "outputs": [], "execution_count": None, "source": "1"}]}
    dirty_out = {"cells": [{"cell_type": "code", "outputs": [{"output_type": "stream"}], "execution_count": None}]}
    dirty_count = {"cells": [{"cell_type": "code", "outputs": [], "execution_count": 3}]}
    assert not notebook_has_outputs(json.dumps(clean))
    assert notebook_has_outputs(json.dumps(dirty_out))
    assert notebook_has_outputs(json.dumps(dirty_count))
    assert notebook_has_outputs("not json")


def test_ecg_plan_only_open_pieces():
    assert bootstrap.ecg_plan({}) == ["records", "machine"]
    assert bootstrap.ecg_plan({"ecg_records": 5}) == ["machine"]
    assert bootstrap.ecg_plan({"ecg_records": 5, "machine_measurements": 5}) == []


def test_ecg_plan_reloads_partial_tables():
    counts = {"ecg_records": 90, "machine_measurements": 100}
    assert bootstrap.ecg_plan(counts, {"records": 100, "machine": 100}) == ["records"]
    assert bootstrap.ecg_plan(counts, {"records": 90, "machine": 100}) == []


def test_csv_rows_counts_rows_not_lines(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text('a,b\n1,"x\ny"\n2,z\n')
    assert bootstrap.csv_rows(p) == 2
