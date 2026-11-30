# Ganjoor-LetterPrecedenceAnalysis

Shows each Persian letter’s most frequent successor in the Ganjoor corpus.
Arrow thickness represents conditional probability or occurrence count.
Explore the whole corpus or ten featured poets.

## Build and preview

Requires Python 3.10+ with no additional packages. Prepared results are included.

```sh
python3 -m unittest discover -s tests -v
python3 build.py
python3 -m http.server 8000 --directory dist
```

Open <http://localhost:8000>. Serve `dist/`; opening `index.html` directly will
not load the data. Builds replace the previous contents of `dist/`.

## Source snapshot and regeneration

Included results use the November 20, 2026 snapshot (246 poets),
[revision `7d7beabc`](https://github.com/ganjoor/ganjoor-data/tree/7d7beabc1edfbddbd51835e979b309d653d25e39).
To regenerate:

```sh
git clone https://github.com/ganjoor/ganjoor-data.git ../ganjoor-data
git -C ../ganjoor-data checkout 7d7beabc1edfbddbd51835e979b309d653d25e39
python3 analyze.py --data-dir ../ganjoor-data --featured-poets \
  --source-revision 7d7beabc1edfbddbd51835e979b309d653d25e39
python3 build.py
```

`--featured-poets` prepares All plus the ten featured poets required by the site.
Use `--poet hafez` instead to refresh one poet. For another snapshot, set
`--output-dir` and pass that directory to `build.py --results-dir`.

## Counting and interpretation

Counts use only `Verses[].Text`, excluding summaries and AI annotations.
Letter variants are normalized and diacritics and joiners removed; pairs never
cross normalized word or verse boundaries. See `analyze.py` for exact rules.

Relative mode shows `P(next letter | current letter)`; Absolute shows pair
counts. Thickness is scaled within each selection. Tooltip counts include
repeated pair occurrences. Graph loops do not prove a complete sequence occurs
in a word. “Verse lines” can include prose; “poems” counts files containing pairs.

## Deployment and assets

Select **Settings → Pages → GitHub Actions**. Push to `main` or run the publish
workflow manually. It tests, builds, and deploys a standalone static site.
Commit source, tests, results, and assets; `dist/` is generated and ignored.
Font licenses are bundled with the site.

## Credits

- Poetry and data: [Ganjoor](https://github.com/ganjoor/ganjoor-data) and contributors, [Hamid Reza Mohammadi](https://github.com/hrmoh), and [ArmanJR](https://github.com/ArmanJR).
- Fonts: [Vazirmatn](https://github.com/rastikerdar/vazirmatn) by Saber Rastikerdar ([license](assets/OFL.txt)), [Sora](assets/Sora-OFL.txt), and [Ubuntu](assets/Ubuntu-UFL.txt).
- Visual inspiration: [Joshua Feldman](https://www.linkedin.com/feed/update/urn:li:activity:7530998911512092672/) and [Sepehr Radmard](https://www.linkedin.com/feed/update/urn:li:activity:7530545059151101952/).
