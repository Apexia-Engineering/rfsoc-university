# RFSoC University

**A free, open curriculum for the AMD Zynq UltraScale+ RFSoC, from your first line of HDL to multi-board, phase-coherent systems.** Published by [Apexia LLC](https://apexia-us.com), Palm Bay, Florida.

30 courses in five groups:

| Group | Courses | Hardware |
| --- | --- | --- |
| Setup | S1 to S7: free simulators, Vivado and Vitis, PetaLinux, PYNQ, CASPER, MATLAB, ZCU208/216 bring-up | as each course needs |
| Tier 0: Foundations | F1 Verilog/SystemVerilog, F2 VHDL, F3 verification, F4 DSP, F5 RF sampling, F6 FPGA engineering, F7 building blocks, F8 from NumPy to FPGA | none, free tools only |
| Tier 1 | 101 First light, then one course per flow: 110 PYNQ, 120 Vivado + RTL, 130 Vitis + Linux, 140 HLS, 150 CASPER, 160 model-based | RFSoC 4x2 |
| Tier 2 | 201 multi-tile sync, 210 coherence, 220 multi-board sync, 230 wideband datapaths, 240 applications, 250 RF hardware | ZCU208 or ZCU216 |
| Electives | E1 quantum control with QICK, E2 radio astronomy | RFSoC 4x2 or ZCU216 |

Every Tier 1 flow ends in the same capstone, a real-time spectrum analyzer with six acceptance tests ([`capstone/`](capstone)), so you can compare flows on equal terms.

**What makes it different:** every lesson teaches you to judge a result. Each important number has its left and right limits (normal, check it, wrong), and gut checks show you real output and ask whether you would believe it. All the limits are in one searchable page, [Left and right limits](https://university.apexia-us.com/limits).

**Status:** every course is in review except 240, which is not published yet. Labs that run in free tools pass in CI. Most steps on a board or in licensed tools have not been run yet, and an engineer's read-through is still pending: each page says which. Found a mistake? Please open an issue.

## Start here

- **Read the courses:** the site (built from this repo).
- **Run a lab with nothing installed:** open this repo in GitHub Codespaces, then
  `cd courses/s1-free-sim-tools/labs/smoke-test && make test`.
- **Run a lab on your machine:** follow S1, or use the course container:
  `docker build -t rfsocu-sim -f toolchains/containers/sim/Dockerfile .` (from the repository root).

## How this repository is laid out

```text
catalog.yaml              every course: code, group, phase, tools, prerequisites, modules
toolchains/versions.yaml  every pinned tool version; lessons never state a version by hand
toolchains/containers/    sim (free tools), vivado (bring your own installer), casper (Ubuntu 20.04)
courses/<id>/             one folder per course: index.md, numbered lessons, labs/<lab>/
glossary/                 terms shared by every course; each course adds its own glossary.yaml
capstone/                 the Tier 1 capstone: golden model, portable core, tests
courses/_template/        copy this to start a course
site/                     Docusaurus site that renders courses/
tools/catalog.py          checks catalog, folders and front matter; generates stubs and site data
.github/workflows/        site build, sim labs on every push, licensed Vivado builds
```

## Commands

```bash
make catalog    # validate catalog.yaml and courses/, generate missing stubs, export site data
make lessons    # check every exercise, limit, link and front matter
make labs       # run every lab whose lab.yaml says ci: sim
make site-dev   # live preview at http://localhost:3000
make site       # production build into site/build
```

## Tool versions

Pinned in [`toolchains/versions.yaml`](toolchains/versions.yaml) as of 2026-12-07 (PYNQ rechecked 2027-01-01): Vivado and Vitis 2026.1, PYNQ 4.1.0, GHDL 4.1.0, Icarus Verilog 12.0, Verilator 5.020, cocotb 2.1.0, and the CASPER matrix for the RFSoC 4x2 (Ubuntu 20.04, MATLAB R2022a, Vivado 2023.1, branch m2022a).

RFSoC parts need a paid Vivado license (or an AMD University Program license). Prebuilt bitstreams for the RFSoC labs are planned and not published yet. Until then, the labs that use PYNQ's own base overlay need no Vivado, and every design's logic runs in the free simulators.

## License

- Lesson text, figures and site content: [CC BY-SA 4.0](LICENSES/CC-BY-SA-4.0.txt).
- Code, HDL, scripts and build files: [MIT](LICENSES/MIT.txt).
- Each file says which applies (SPDX headers and [`REUSE.toml`](REUSE.toml)). Material adapted from *Free Range VHDL* (Mealy and Tappero, CC BY-SA 3.0) stays CC BY-SA and credits its authors.

"AMD", "Zynq", "Vivado" and "Vitis" are trademarks of Advanced Micro Devices. RFSoC University is not affiliated with or endorsed by AMD. Boards are not included.

Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md) and [STYLE.md](STYLE.md).
