# scripts/cleanup

A modular cleanup tool in Python 3.12. It only touches this project's resources:
compose project `px4_fw_rl_landing_sim`, images `fwrl/*`, and `./artifacts`.

```bash
python3 -m scripts.cleanup --down --dry-run        # print what would run
python3 -m scripts.cleanup --down                  # compose down -v (all profiles)
python3 -m scripts.cleanup --images                # remove fwrl/* images
python3 -m scripts.cleanup --artifacts 5           # keep the 5 newest runs
```

| Module | Purpose |
|---|---|
| `__main__.py` | CLI |
| `docker_resources.py` | compose down and image removal, scoped to the project |
| `artifacts.py` | prune old run folders |

`--dry-run` is supported everywhere. Snapshot anything you need before a real run.
