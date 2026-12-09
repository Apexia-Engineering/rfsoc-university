# Site

Docusaurus site for RFSoC University. It renders `../courses/` and reads course
data from `src/data/*.json`, which `python ../tools/catalog.py export` writes from
`../catalog.yaml` and `../toolchains/versions.yaml`.

```bash
python ../tools/catalog.py all   # always first: stubs, data, checks
npm install
npm run start                    # http://localhost:3000
npm run build                    # static site in build/
```
