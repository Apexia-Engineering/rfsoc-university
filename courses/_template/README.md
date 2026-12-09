# Course template

Copy this folder to start a flow course. It is excluded from the site.

1. Add the course to `catalog.yaml` (id, code, group, phase, tools, needs, modules).
2. `cp -r courses/_template courses/<id>` and delete this README from the copy.
3. Replace the overview text in `index.md`; keep `<CourseMeta>` and `<ModuleList>`.
4. Rename or remove unit pages to match the course. Foundation courses (F1 to F7) use
   numbered modules instead of the seven flow units; keep the `NN-name.md` pattern.
5. Every lab lives in `labs/<lab-name>/` with a `lab.yaml` and a Makefile that answers `make test`.
6. Run `make catalog` from the repository root, then `make site-dev` to preview.

The seven units every flow course follows: setup, tool tour, basic examples, building
blocks, RFSoC specifics, capstone, debug. See STYLE.md for voice, front matter and labs.
