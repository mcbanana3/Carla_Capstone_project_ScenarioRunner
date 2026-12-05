# CP2 Phase 8 · Route survey and vehicle execution

**The straight-route milestone passed on 5 December 2026.** Later engineering runs executed both lead braking and crossing traffic. The straight-route readings below describe the original solo drives.

## Objective and implementation

A deterministic Town01 survey selected a single directed driving lane with no junctions or branches along the chosen stretch. The survey stored the lane geometry and OpenDRIVE fingerprint. A CARLA BasicAgent wrapper followed the explicit waypoint plan through ScenarioRunner. A separate rendered repeat added an ego chase camera, a live spectator follow view, and MP4 export.

| Route or controller parameter | Value |
|---|---|
| Map, road, section, lane | Town01, road 1, section 0, lane −1 |
| Survey length and interval | 100 m, sampled every 2 m |
| Route waypoints | 51 |
| Lane width | 4 m |
| Start and end positions, approximately | (325.631, −2.011) m → (225.630, −2.037) m |
| Ego vehicle | `vehicle.lincoln.mkz_2017` |
| BasicAgent target | 10.00 m/s (36.00 km/h) |
| Simulation timestep | 0.05 s |

## Live readings

| Measurement | Solo drive | Chase-camera repeat |
|---|---:|---:|
| ScenarioRunner result | SUCCESS | SUCCESS |
| Arrival tick / simulation time | 241 / 12.05 s | 241 / 12.05 s |
| Telemetry snapshots | 262 | 262 |
| Peak recorded speed | 10.1785 m/s | 10.1779 m/s |
| Final recorded speed | 0.0022 m/s | 0.0022 m/s |
| Observed collision callbacks | 0 | 0 |
| Video frames | — | 261 at 20 fps, 960 × 540 |

The script applies braking after the arrival condition is met and records through 13.05 s. The rendered run produced 13.05 s of video. Route, telemetry, collision callback, and video checksums were verified for the rendered run. **69 offline tests passed.**

## Endpoint telemetry

| Measurement | Solo drive | Chase-camera repeat |
|---|---:|---:|
| First valid sample time | 0.05 s | 0.05 s |
| First valid pose `(x, y, z)` | (325.6311, −2.0113, 0.3353) m | (325.6311, −2.0113, 0.3353) m |
| Final recorded time | 13.05 s | 13.05 s |
| Final recorded pose `(x, y, z)` | (220.5218, −2.0425, 0.0366) m | (220.5323, −2.0421, 0.0366) m |
| Brake command at final sample | 1.00 | 1.00 |

Both runs used execution seed 42 on CARLA 0.9.16 and their route file SHA-256 matched. [Solo telemetry](run_20261205_181804_048091/telemetry.csv) · [Rendered telemetry](run_20261205_182416_687816/telemetry.csv)

## Data quality and scope

Both telemetry files contain a frame-zero row with a zero pose even though the route starts near x = 325.63 m. The rendered run also has an out-of-range frame-zero steering value. These initial rows are unsuitable for trajectory, steering, or start-position metrics. The 262 figure counts rows, and the reported arrival and peak speeds come from the live runner. A readiness check before the initial sample is needed if this nominal capture is reused for analysis. The chase recording has one fewer frame than telemetry. Zero callbacks are an observation from the smoke, with callback completeness still unverified.

The later Town01 survey found 36 candidate route pairs. The selected pair for the engineering fixture is survey index 1 at junction 26. Both nominal and tight variants completed their 18.00 s horizons. The nominal release delay was 4.00 s and the tight delay was 0.00 s. The two BasicAgent controllers ignored traffic lights under the recorded fixture policy. The nominal crossing arrival offset was +4.40 s and the tight offset was +1.55 s. [Crossing engineering results](../phase10/Phase_10_Pilot.md)

## Evidence

- [Solo drive report](run_20261205_181804_048091/nominal_report.json)
- [Rendered drive report](run_20261205_182416_687816/nominal_report.json)
- [Survey geometry](run_20261205_182416_687816/route.json) and [ego telemetry](run_20261205_182416_687816/telemetry.csv)
- [Chase video](run_20261205_182416_687816/chase.mp4) and [offline tests](offline_tests.txt)
- [Lead-braking results](../phase9/Phase_09_Report.md)
