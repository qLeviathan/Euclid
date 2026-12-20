# FineWeb Dataset Viewer fixture

The structural-semantic experiment uses four public rows from `HuggingFaceFW/fineweb`, subset `default`, split `train`.

The repository release does not redistribute the source document text. Materialize the rows locally with:

```bash
python scripts/fetch_fineweb_viewer_fixture.py
```

The script uses the Hugging Face datasets-server rows endpoint and writes `data/fineweb_viewer_sample.json`.

Rows used by the experiment:

| CASLO ID | Dataset Viewer offset |
|---|---:|
| `fineweb-clara` | 2 |
| `fineweb-49ers` | 14 |
| `fineweb-motorcycle` | 23 |
| `fineweb-insurance` | 26 |

The measured 64M run in `results/SEMANTIC_FINEWEB_REPORT.md` used a captured/trimmed viewer fixture from the same rows. A fresh rows-API fetch can contain a longer source document and can therefore change exact token counts while exercising the same retrieval law.
