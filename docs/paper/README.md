# Passerelle CAN vers MQTT sous Linux

[Read the ten-page paper in French](router.pdf) · [LaTeX source](router.tex) · [Project guide](../../README.md)

The article follows the ENSAH mini-project 06 report outline. Its diagrams are vector TikZ drawings. The bibliography and code excerpts are embedded in the source. The two-column paper uses Latin Modern text and mathematics. The cover uses the original [university](../assets/uae.png) and [school](../assets/ensah.png) logos from the team’s presentation. Text, equations and labels print in black. Colour distinguishes the diagram paths and data series. Keep the assets directory alongside the paper directory. The course handouts are cited by title and page.

## Build the paper

From the repository root, use a TeX Live installation with pdfLaTeX, Latin Modern, multicol, TikZ, listings, microtype, fancyhdr and booktabs. Run twice for bookmarks. The build stays in the ignored build directory.

```sh
mkdir -p build-paper
pdflatex -halt-on-error -output-directory=build-paper docs/paper/router.tex
pdflatex -halt-on-error -output-directory=build-paper docs/paper/router.tex
pdfinfo build-paper/router.pdf | grep Pages
```

## Audit the measurements

Run `python3 docs/paper/analyze.py` with the standard library. It checks final accounting and reproduces the statistics for Tables 2–4 and Figure 3.

| Data | Origin | What is measured |
| --- | --- | --- |
| [profiles.json](profiles.json) | [December 10 resource matrix](../validation/2026-12-10-v2.md) | One 10,000-frame run per CPU/RAM pair, subscriber connected |
| [faults.json](faults.json) | Selected final JSON records from the same deployment suite, keyed by test name | Five faults or overload cases and one subscriber-verified baseline |
| [sweep.jsonl](sweep.jsonl) · [high.jsonl](high.jsonl) | December 23 virtual CAN sweep, in execution order | 18 lower-rate and 9 higher-rate runs without a subscriber |
| [boundary.jsonl](boundary.jsonl) | December 23 follow-up, in execution order | Three shuffled rounds at 80, 85, 90, 95 and 100 thousand frames/s, no subscriber |

The December 23 experiment used the default gateway settings at [562ed2c](https://github.com/moadabdou/CAN_MQTT_ROUTER/tree/562ed2ce71669627ccc8c57a3b22618ac2b4b7bf). The runtime executable matched the [validated binary](../validation/2026-12-10-v2.md) by SHA-256. The generator uses Python CAN_RAW sockets in the simulator image. Frames carry a four-byte big-endian sequence. The original two blocks use separate shuffles with seed 6. The follow-up uses seed 23 and reshuffles the five rates once per round. Each round contains every rate once. A fresh gateway connects to the same broker within each block. The test runner waits one second after injection before the stop request. No application subscriber verifies payloads during the sweep.

Useful rate is final completions divided by elapsed injection time. It includes completions during drain. Loss is calculated per run from counts. Table 3 reports the median of three rates, the range of loss percentages, the highest queue peak and the median of three QoS 2 means. The occupancy check weights class means by completed counts. The initial and final transients limit its accuracy. These short trials cannot establish a sustainable hardware limit.

Figure 3a and Table 3 report only the 27 original trials. Figure 3b shows all 15 follow-up observations, in round order within each rate. Five of the six trials at 80,000 frames/s were loss-free. At 100,000, all six lost frames (0.79–11.29%). The machine was shared, with no controls for other workloads, CPU frequency or scheduler delays. The summaries cannot identify the cause of between-run variation. The two campaigns are reported separately to preserve that distinction.

## Repeat the tests

Use a Linux machine with vcan, Python 3 and Docker Compose. Run from the repository root with default gateway settings. The image override gives the isolated test projects access to the locally built images. The scripts create and remove their own Compose projects. Keep fresh measurements separate from the archived files.

```sh
make check
make resource-profiles
mkdir -p build-paper
(
  export COMPOSE_FILE=compose.yaml:docs/paper/images.yaml
  docker compose --profile demo build can-bus gateway simulator
  python3 docs/paper/sweep.py > build-paper/sweep.jsonl
  python3 docs/paper/sweep.py --high > build-paper/high.jsonl
  python3 docs/paper/sweep.py --boundary > build-paper/boundary.jsonl
)
```

The resource suite needs access to the Docker socket. See the [operations guide](../OPERATIONS.md#deployed-faults-and-resource-profiles) for isolation, permissions and report locations. The [subscriber test](../../tests/integration/test_gateway.py) checks payload presence separately. QoS 0 completion only means local send.
