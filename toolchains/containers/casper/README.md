# CASPER container

The CASPER toolflow is tested on Ubuntu 20.04 with specific MATLAB and Vivado releases (see `toolchains/versions.yaml`). Ubuntu 20.04 is past standard support, so S5 runs it in this container instead of on your host.

## What is inside, and what is not

| Inside the image | Mounted from your host |
| --- | --- |
| Ubuntu 20.04, Python 3.8, mlib_devel (branch `m2022a`) and its requirements, device-tree-xlnx (branch `xlnx_rel_v2023.1`) | MATLAB and Simulink (licensed by MathWorks) |
| `startsg.local` pointing at the mount paths | Vivado and Model Composer (licensed by AMD) |

## Build and run

```bash
docker build -t rfsocu-casper:m2022a toolchains/containers/casper

docker run --rm -it \
  -v /opt/MATLAB/R2022a:/opt/MATLAB/R2022a:ro \
  -v /tools/Xilinx:/tools/Xilinx:ro \
  -e XILINXD_LICENSE_FILE=2100@your-license-server \
  -e DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix \
  -v "$PWD":/work -w /work rfsocu-casper:m2022a
```

Inside: `cd /opt/casper/mlib_devel && ./startsg` starts MATLAB with the CASPER libraries.

## Other branches

For MATLAB R2021a with Vivado 2021.1, build with `--build-arg MLIB_BRANCH=m2021a` and the matching `MATLAB_ROOT`, `XILINX_ROOT`, `COMPOSER_ROOT` and `DT_BRANCH` values. casperfpga, which talks to the board, runs outside this container: S5 module 6 installs it.
