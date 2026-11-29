# baseline_v1/

The baseline policy artifact: `params.json` (gains and phase thresholds for
`rl_service/baseline_policy.py`) and its `MANIFEST.json` with the sha256.

This is **not a trained RL model**. After any change to `params.json`, update
the hash in `MANIFEST.json` (`sha256sum params.json`); the loader refuses a
mismatch and `tests/unit/test_rl_service.py` checks the packaged artifact loads.
