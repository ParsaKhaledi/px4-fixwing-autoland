# CI artifact storage quota

Run `45243776915` (push to `main`, 2026-11-23T18:57Z) failed in the `unit`
job at "Upload unit results":

```text
Failed to CreateArtifact: Artifact storage quota has been hit.
Unable to upload any new artifacts.
```

`lint` passed. `build`, `e2e` and `retain` were skipped. This private
repository is on the free plan. Actions artifact storage included with that
plan is 0.5 GB per month, billed as GB-hours across the billing cycle.
Deleting an artifact does not return the GB-hours already accrued. The
usage figure on the billing page lags a deletion by about 6–12 hours.

## What was stored

Live artifacts on 2026-11-23, from
`gh api repos/ParsaKhaledi/px4-fixwing-autoland/actions/artifacts --paginate`.
53 artifacts, none expired, 125,091,750 bytes (119.3 MiB):

| Group | Count | Size |
|---|---|---|
| `e2e-<sha>` (14 days) | 8 | 117.6 MiB |
| `*.dockerbuild` build records (90 days) | 35 | about 1.5 MiB |
| `unit-results` | 13 | about 0.1 MiB |

The bytes that filled the quota were already gone from that list. On a pull
request the build job ran `docker save` and uploaded three image tars with
`compression-level: 0` and a 1-day retention. Sizes are from the run logs:

| PR run | px4_sitl | ros_apps | micro_xrce_agent | Total |
|---|---|---|---|---|
| 45000124928 | 2203 MiB | 1046 MiB | 107 MiB | 3.36 GB |
| 44997931329 | 1797 | 1046 | 107 | 2.95 GB |
| 44996571414 | 2203 | 1046 | 107 | 3.36 GB |
| 44995608639 | 1797 | 1046 | 107 | 2.95 GB |
| 44994907702 | 1797 | 1046 | 107 | 2.95 GB |
| 44994365868 | 1797 | 1046 | 107 | 2.95 GB |

About 18.5 GiB uploaded on 2026-11-22 between 06:34Z and 08:11Z. Held for a
day, that is about 450 GB-hours, roughly 0.6 GB-month, which is past the
0.5 GB included. The `e2e` logs add about 0.12 GB while they are kept. The
first quota failure was about 11 hours after the last tar expired, and live
storage was only 119 MiB, so the block is month-to-date accrual.

An `e2e` artifact is almost one PX4 ulog (118 MB raw, about 35 MB zipped).
`compose.log` is about 250 KB. The rest is the mission log and the grade JSON.

The Actions cache is separate. `gh cache list` showed 143 caches, 4.27 GB,
under its own 10 GB cap. It does not count toward artifact storage. The
billing API and the GHCR package API both rejected the read-only token
(403 and 404), so the month-to-date number on Settings, Billing is the
figure to confirm.

## What this change does

1. Every `upload-artifact` step sets `continue-on-error: true`. A quota
   error is a warning. The job result stays the test or the flight.
2. Image tars are not artifacts. On a pull request, `e2e` rebuilds
   `px4_sitl`, `micro_xrce_agent` and `ros_apps` with `load: true`,
   `push: false`, `cache-from` only, and provenance off. `build` still
   builds all four images and still writes the cache (`mode=max`,
   `ignore-error=true`). `scripts/ci_image_build.sh` is the only copy of
   the Dockerfile paths and build-args. `e2e` timeout is 150 minutes so a
   cache miss can compile PX4. `actions: write` stays, because that
   permission includes the cache read and the upload needs write.
3. Flight logs except `ulog/` upload on every run as `e2e-logs-<sha>`,
   7 days, compression level 9. The ulog uploads as `e2e-ulog-<sha>`,
   3 days, only when the flight failed or the ref is `main`.
4. `unit-results` is kept 3 days, with `if-no-files-found: ignore`.
5. `DOCKER_BUILD_RECORD_UPLOAD=false` on every `build-push-action` step,
   including the pull-request rebuilds.

`lint`, the four image builds, the `px4_land` flight, the GHCR push on
`main`, and `scripts/ghcr_retain.py` are unchanged in role. The 60 m
temporary touchdown gate is not part of this change.

## Not done

6. A scheduled workflow that deletes artifacts older than a few days.
   Destructive, and not required once the uploads above are small.
7. The repository setting that caps Actions artifact retention at 7 days.
   That is a Settings change, not a file.

Deleting the 119.3 MiB that is still live stops further accrual of those
objects. It does not clear GB-hours already counted this billing cycle.
That deletion was not run. If the quota is still hit after this change,
the upload steps warn and the jobs still pass. The billing page, an Actions
budget, or the cycle reset are the ways to clear the block itself.
