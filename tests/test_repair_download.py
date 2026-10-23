from tremor import repair_download as m

GOOD = [",".join(str(i * 33 + j) for j in range(33)) for i in range(50)]
SERVER = ("h," * 32 + "h\n" + "\n".join(GOOD) + "\n").encode()


def damaged(tmp_path):
    data = bytearray(SERVER)
    pos = SERVER.index(GOOD[20].encode()) + 40
    data[pos:pos + 5] = b"zz,,\n"
    p = tmp_path / "f.csv"
    p.write_bytes(bytes(data))
    return p


def fetch(a, b):
    return SERVER[a:b + 1]


def test_scan_finds_wrong_field_counts(tmp_path):
    assert len(m.scan(str(damaged(tmp_path)))) == 2
    clean = tmp_path / "ok.csv"
    clean.write_bytes(SERVER)
    assert m.scan(str(clean)) == []


def test_report_does_not_change_the_file(tmp_path):
    p = damaged(tmp_path)
    before = p.read_bytes()
    assert m.main([], str(p), fetch) == 1
    assert p.read_bytes() == before


def test_patch_restores_the_server_bytes(tmp_path):
    p = damaged(tmp_path)
    assert m.main(["patch", "500"], str(p), fetch) == 0
    assert p.read_bytes() == SERVER


def test_identical_window_is_not_patched(tmp_path):
    p = damaged(tmp_path)
    before = p.read_bytes()
    assert m.main(["patch"], str(p), lambda a, b: before[a:b + 1]) == 1
    assert p.read_bytes() == before


def test_diff_span():
    assert m.diff_span(b"abcd", b"abXd") == (2, 2, 1)
    assert m.diff_span(b"ab", b"ab") is None
