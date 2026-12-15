# Presentation

Slides for the project, built with [reveal.js](https://revealjs.com/) on the same pattern as our
lead discussion: `public/slides.md` holds the slides, `public/index.html` the diagram, and
`public/charts.js` draws the charts.

## View

Online at <https://vincentnguyenduc.github.io/spraypoint-flow-bypass/>, deployed from the
GitHub mirror by `.github/workflows/pages.yml` whenever the slides change on main.

Locally: the slides load their markdown and data over HTTP, so serve the folder rather than opening the file:

    python3 -m http.server -d presentation/public 8000

then open <http://localhost:8000>. Press `S` for speaker notes, `M` for the slide minimap.

## Data

The charts read `public/data/*.json`, which the analysis notebooks write in their last cell:

| File | Notebook |
|---|---|
| `data/model.json` | `experiments/analysis/01-model.ipynb` |
| `data/ns3.json`, `data/load-aware.json` | `experiments/analysis/02-ns3.ipynb` |
| `figures/pair-small.svg`, `figures/pair-large.svg` (backup slides) | `experiments/analysis/02-ns3.ipynb` |

After new results come in, rerun the notebook, for example:

    experiments/analysis/.venv/bin/jupyter nbconvert --to notebook --execute --inplace \
        experiments/analysis/02-ns3.ipynb
