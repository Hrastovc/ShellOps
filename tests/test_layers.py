"""Layer configuration tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.layers import LayerConfigError, load_user_file, resolve_layer_root


def test_load_user_file(tmp_path):
    users_dir = tmp_path / "users.d"
    users_dir.mkdir()
    path = users_dir / "alice.yaml"
    path.write_text(
        """
user: alice
unix_user: alice
layers:
  - name: alice
    repo: git@github.com:alice/meta-alice-shellops.git
    ref: deadbeefdeadbeefdeadbeefdeadbeefdeadbeef
    path: /var/lib/shellops/users/alice/layers/alice
    local_path: /dev/meta-alice-shellops
""",
        encoding="utf-8",
    )

    user = load_user_file(path)
    assert user.user == "alice"
    assert len(user.layers) == 1
    layer = user.layers[0]
    assert layer.name == "alice"
    assert layer.local_path == Path("/dev/meta-alice-shellops")


def test_local_path_wins(tmp_path):
    local = tmp_path / "dev-clone"
    local.mkdir()
    layer_path = tmp_path / "clone"
    from backend.layers import LayerDefinition

    layer = LayerDefinition(
        name="dev",
        repo="git@github.com:x/y.git",
        ref="main",
        path=layer_path,
        local_path=local,
    )
    assert resolve_layer_root(layer) == local.resolve()


def test_duplicate_layer_names_rejected(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text(
        """
user: bob
unix_user: bob
layers:
  - name: same
    repo: git@github.com:bob/a.git
    ref: main
    path: /var/a
  - name: same
    repo: git@github.com:bob/b.git
    ref: main
    path: /var/b
""",
        encoding="utf-8",
    )
    with pytest.raises(LayerConfigError):
        load_user_file(path)
