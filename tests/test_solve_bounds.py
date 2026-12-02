import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import solve_bounds  # noqa: E402


def _vectors(q_rxlevmin=None):
    if q_rxlevmin is None:
        return solve_bounds.solve_srxlev_vectors()
    return solve_bounds.solve_srxlev_vectors(q_rxlevmin)


def _assert_consistent(vector):
    assert isinstance(vector["q_rxlevmeas"], int)
    assert isinstance(vector["q_rxlevmin"], int)
    assert isinstance(vector["srxlev"], int)
    assert -140 <= vector["q_rxlevmeas"] <= -44
    assert vector["srxlev"] == vector["q_rxlevmeas"] - vector["q_rxlevmin"]


def test_vector_keys_are_fixed_order():
    vectors = _vectors()
    assert list(vectors) == ["normal", "boundary_pass", "negative_fail"]


def test_normal_vector_is_above_threshold():
    normal = _vectors()["normal"]
    _assert_consistent(normal)
    assert normal["srxlev"] >= 10
    assert normal["q_rxlevmin"] == -120


def test_boundary_pass_is_one_dB_above():
    vector = _vectors()["boundary_pass"]
    _assert_consistent(vector)
    assert vector["srxlev"] == 1
    assert vector["q_rxlevmin"] == -120


def test_negative_fail_is_one_dB_below():
    vector = _vectors()["negative_fail"]
    _assert_consistent(vector)
    assert vector["srxlev"] == -1
    assert vector["q_rxlevmin"] == -120


def test_custom_rxlevmin_resolves_within_domain():
    vectors = _vectors(-110)
    for vector in vectors.values():
        _assert_consistent(vector)
        assert vector["q_rxlevmin"] == -110


def test_unsat_constraint_raises_explicit_error():
    # q_RxLevMin = -10 时，q_rxlevmeas 域内 srxlev 不可能达到 1 或 -1
    with pytest.raises(solve_bounds.SolveBoundsError):
        solve_bounds.solve_srxlev_vectors(-10)


def test_main_emits_valid_json_and_exit_zero(capsys):
    code = solve_bounds.main([])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert set(payload) == {"normal", "boundary_pass", "negative_fail"}
    assert payload["boundary_pass"]["srxlev"] == 1
    assert payload["negative_fail"]["srxlev"] == -1
    assert payload["normal"]["srxlev"] >= 10
