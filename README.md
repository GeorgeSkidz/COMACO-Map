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

## Project structure

- `build_comaco_map.py` loads map data and generates the HTML.
- `config.py` contains colours, map settings, and data filenames.
- `templates/map.html` contains fixed page controls and cards.
- `templates/map.css` contains responsive and map UI styles.
- `static/map.js` contains Leaflet browser interactions.
