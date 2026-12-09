# Vivado container

AMD does not allow its installer to be redistributed, so this image is never published. Build it where it will run: your workstation, or the licensed CI runner that builds `ci: vivado` labs and their prebuilt bitstreams.

## Build

1. Download the Unified installer for the pinned version (see `toolchains/versions.yaml`) from AMD and place the `.tar` in this folder.
2. Generate `install_config.txt` once with `./xsetup -b ConfigGen` from the extracted installer. Select Vivado and Vitis, and keep only the Zynq UltraScale+ MPSoC and RFSoC device families to save disk. Commit the config, not the installer.
3. Build:

   ```bash
   docker build --build-arg INSTALLER=<installer>.tar -t rfsocu-vivado:2026.1 toolchains/containers/vivado
   ```

## License

From Vivado 2026.1 a license file must be present before Vivado launches, and RFSoC devices are not covered by the no-cost tier. Pass the license at run time, never in the image:

```bash
docker run --rm -it -e XILINXD_LICENSE_FILE=2100@your-license-server \
  -v "$PWD":/work -w /work rfsocu-vivado:2026.1
```

A node-locked license is tied to a host ID; use a floating license server for containers and CI.

## Without a license

Learners without a license use **Vivado Lab Edition**, which programs boards and runs ILA debug with no license, together with the prebuilt bitstreams attached to each release.
