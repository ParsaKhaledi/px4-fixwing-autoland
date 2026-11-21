# tests/unit

Offline tests (no Docker, no ROS). Run `pytest -m "unit or contract"`, which takes
about 20 s. `test_rl_contract.py` is the closed-loop RL contract suite (marker
`contract`). `test_repo_hygiene.py` enforces the repository rules. See
docs/coverage.md for the map from component to test.
