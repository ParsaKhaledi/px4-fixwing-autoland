# Gazebo model attribution

These models are downloaded at image build time from Gazebo Fuel and shipped
unchanged (no geometry edits). The only change is the folder layout: each zip
is unpacked under `/opt/gz_models/<name>` so Gazebo resolves `model://<name>`
with no network.

| Model | Owner | Version | Source | License | Author |
|---|---|---|---|---|---|
| baylands | OpenRobotics | 3 | https://fuel.gazebosim.org/1.0/OpenRobotics/models/baylands/3 | [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) | Cole Biesemeyer, cole@osrfoundation.org |
| coast_water (Fuel name "Coast Water") | OpenRobotics | 3 | https://fuel.gazebosim.org/1.0/OpenRobotics/models/Coast%20Water/3 | [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) | Open Robotics |

SHA-256 of the zips is pinned in `docker/px4_sitl/Dockerfile`
(`FUEL_BAYLANDS_SHA256`, `FUEL_COAST_SHA256`).
