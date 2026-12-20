# Euclid · Publication controls

On 20 December 2026 the owner authorized public access to [Euclid](https://github.com/qLeviathan/Euclid) through commit `1143b610`, including the existing source, archives and history. The local working tree contains additional unpushed material. A push to origin now publishes to a public repository. Review future pushes separately.

## Review the results package

From the root run the following commands.

```sh
python -B -S make_release.py
python -B -S make_release.py --verify
python -B -m zipfile -l dist/public/Euclid-E09-results.zip
```

The package published as four files in [Euclid-Research](https://github.com/qLeviathan/Euclid-Research/commit/9926280473d087b156f3d353360f5a81536599cf) is `dist/public/Euclid-E09-results.zip` with its companion checksum. Its exact inventory is README.md, NOTICE.txt, results.csv and SHA256SUMS. The report presents aggregate findings and discloses the limits on independent verification. The notice reserves rights. It grants no commercial license.

The builder checks two reviewed text digests, reruns the private evidence checks and generates the CSV from fixed labels and verified counts. It cannot upload, push, change visibility or add private source files to the results ZIP. Verification regenerates the expected ZIP in memory and compares every byte. The manifest and checksum detect changes when checked against a trusted copy. They do not establish authorship.

If anything changes, inspect the differences before revising the approved digests in publication_guard.py. Stop on any failed check. A previously generated archive may still exist after a failed rebuild. Ensure the report has been cleared for disclosure, including any patent review, and confirm the intended public destination before uploading. A public announcement may itself disclose information even if implementation details are withheld.

## Keep private

`python -B make_release.py --private` builds the full replication archive under `dist/private/`. It includes the actual source, hardware designs, fixtures, protocols and wire data. The old Euclid-research.zip also contains sensitive material. Do not distribute either archive, the parent dist directory, the working tree or a branch of this repository as the public release.

These controls apply to local packaging only. Both GitHub repositories are public. Only Euclid-Research is limited to the four results files. Do not treat unpushed changes in the original working tree as protected by repository permissions.
