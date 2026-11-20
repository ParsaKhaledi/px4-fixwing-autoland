"""Modular cleanup scripts (artifacts pruning, docker commands in dry-run)."""

import os
import time

import pytest

from scripts.cleanup import artifacts, docker_resources

pytestmark = pytest.mark.unit


def test_prune_keeps_newest(tmp_path):
    for i in range(5):
        d = tmp_path / f"run{i}"
        d.mkdir()
        os.utime(d, (time.time() - (10 - i) * 100,) * 2)
    removed = artifacts.prune(tmp_path, keep=2)
    assert sorted(p.name for p in removed) == ["run0", "run1", "run2"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["run3", "run4"]
    assert artifacts.prune(tmp_path / "missing", keep=1) == []


def test_prune_dry_run_deletes_nothing(tmp_path):
    for i in range(3):
        (tmp_path / f"r{i}").mkdir()
    assert len(artifacts.prune(tmp_path, keep=0, dry_run=True)) == 3
    assert len(list(tmp_path.iterdir())) == 3


def test_docker_down_dry_run(capsys):
    assert docker_resources.down(dry_run=True) == 0
    out = capsys.readouterr().out
    assert "px4_fw_rl_landing_sim" in out and "--profile gui" in out and "down -v" in out
