"""PASS-59-249: the RDNA2 kernel override is set only for RDNA2 cards.

HSA_OVERRIDE_GFX_VERSION=10.3.0 makes an RX 6600 (gfx1032) use gfx1030
kernels. It was forced for every AMD card, and over a value the user set."""
import pytest

from services import gpu_env


def _nodes(tmp_path, *versions):
    for i, v in enumerate(versions):
        node = tmp_path / str(i)
        node.mkdir()
        (node / 'properties').write_text(f'simd_count 4\ngfx_target_version {v}\n')
    return str(tmp_path)


@pytest.mark.parametrize('versions,wanted', [
    ((0, 100302), True),        # CPU node + RX 6600
    ((100300,), True),          # gfx1030 itself: harmless
    ((0, 110000), False),       # RDNA3
    ((90010,), False),          # Vega
    ((100302, 110000), False),  # mixed: the override would break the other card
    ((0,), False),              # no GPU
])
def test_override_only_for_rdna2(tmp_path, versions, wanted):
    assert gpu_env.rdna2_override_wanted(_nodes(tmp_path, *versions)) is wanted


def test_missing_topology_wants_nothing(tmp_path):
    assert gpu_env.rdna2_override_wanted(str(tmp_path / 'none')) is False


def test_a_users_own_value_is_kept(tmp_path, monkeypatch):
    monkeypatch.setenv('HSA_OVERRIDE_GFX_VERSION', '11.0.0')
    gpu_env.apply_rdna2_override(_nodes(tmp_path, 0, 100302))
    import os
    assert os.environ['HSA_OVERRIDE_GFX_VERSION'] == '11.0.0'


def test_set_for_an_rx_6600(tmp_path, monkeypatch):
    # setenv first so monkeypatch records the original and restores it even
    # when the code under test sets the variable after delenv.
    monkeypatch.setenv('HSA_OVERRIDE_GFX_VERSION', 'placeholder')
    monkeypatch.delenv('HSA_OVERRIDE_GFX_VERSION')
    assert gpu_env.apply_rdna2_override(_nodes(tmp_path, 0, 100302)) is True
    import os
    assert os.environ['HSA_OVERRIDE_GFX_VERSION'] == '10.3.0'


def _app_tree():
    import ast
    from pathlib import Path
    path = Path(gpu_env.__file__).resolve().parent.parent / 'app.py'
    return ast.parse(path.read_text(encoding='utf-8'))


def test_app_py_sets_the_override_only_through_gpu_env():
    """app.py cannot be imported here (it opens the real database, and the
    block only runs where /dev/kfd exists), so its syntax tree is checked:
    it calls gpu_env.apply_rdna2_override, and nothing else in it names the
    variable, however the assignment is spelled."""
    import ast
    tree = _app_tree()
    imported = [n for n in ast.walk(tree)
                if isinstance(n, ast.ImportFrom) and n.module == 'services.gpu_env'
                for a in n.names if a.name == 'apply_rdna2_override']
    assert imported, 'app.py does not import apply_rdna2_override'
    alias = next(a.asname or a.name for n in imported for a in n.names
                 if a.name == 'apply_rdna2_override')
    called = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
              and isinstance(n.func, ast.Name) and n.func.id == alias]
    assert called, 'app.py never calls apply_rdna2_override'
    named = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Constant)
             and n.value == 'HSA_OVERRIDE_GFX_VERSION']
    assert not named, f'app.py names HSA_OVERRIDE_GFX_VERSION itself (line {named})'
