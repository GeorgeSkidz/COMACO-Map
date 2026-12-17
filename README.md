# COMACO Map

An interactive web map of customary chiefdoms where COMACO operates and protected areas in Zambia.

## View the map

Open `index.html` directly, or use the GitHub Pages deployment.

## Build locally

```bash
pip install -r requirements.txt
python build_comaco_map.py
```

The map builder reads GeoJSON data from `data/` and regenerates `index.html`.
