#!/usr/bin/env python3
"""
COMACO Map builder
==================
Builds a single web page (index.html) showing Zambia's COMACO chiefdoms,
protected areas, roads and rivers, with search, labels, legend, style editor,
locator inset (minimap shows the selected boundary), cartographic scale bar,
draw-and-measure tools (polygons and lines), live weather in the info card
(Open-Meteo), latitude/longitude grid controls, PNG export and a phone-friendly layout.

How to use (VS Code):
    1. pip install -r requirements.txt
    2. Put this script inside the same folder as your "data" folder
    3. Press the "Run Python File" button (or in terminal: python build_comaco_map.py)
    4. Open the generated index.html in your browser.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from config import (
    CCA_FILL,
    CCA_LINE,
    CHIEF_BADGE,
    CHIEF_FILL,
    CHIEF_LINE,
    DATA_FILES,
    EXPORT_TITLE,
    EXPORT_PRESETS,
    MAP_CENTER,
    MAP_ZOOM,
    PAGE_TITLE,
    PARK_FILL,
    PARK_LINE,
    RIVER_COLOUR,
    ROAD_COLOUR,
    SHOW_RIVERS,
    SHOW_ROADS,
    SOURCES,
    BOUNDARY_COLOUR,
)

try:
    import folium
    from folium.plugins import MiniMap
except ImportError:
    sys.exit("The 'folium' package is missing. Install it with:  pip install folium")

HERE = Path(__file__).resolve().parent
ASSET_DIR = HERE
DATA_DIR = HERE / "data"
OUTPUT_FILE = HERE / "index.html"

# =====================================================================
# 2. PAGE PARTS (CSS, HTML controls, JavaScript)
# =====================================================================
CUSTOM_CSS = ASSET_DIR.joinpath("templates/map.css").read_text(encoding="utf-8")
CUSTOM_BODY_HTML = ASSET_DIR.joinpath("templates/map.html").read_text(encoding="utf-8")
CUSTOM_JS = ASSET_DIR.joinpath("static/map.js").read_text(encoding="utf-8")

BASE_CSS = """
<style>
html, body { width: 100%; height: 100%; margin: 0; padding: 0; }
#__MAP__ { position: absolute !important; top: 0; left: 0; width: 100vw !important; height: 100vh !important; }
.leaflet-container { font-size: 1rem; }
</style>
"""


# =====================================================================
# 3. BUILD
# =====================================================================
def load_layer(stem: str, optional: bool = False) -> dict:
    """Read data/<stem>.geojson, or data/<stem>.shp (needs geopandas)."""
    geojson_path = DATA_DIR / f"{stem}.geojson"
    shp_path = DATA_DIR / f"{stem}.shp"
    if geojson_path.exists():
        return json.loads(geojson_path.read_text(encoding="utf-8"))
    if shp_path.exists():
        try:
            import geopandas as gpd
        except ImportError:
            sys.exit(f"{shp_path.name} is a shapefile. Install geopandas first:  pip install geopandas")
        return json.loads(gpd.read_file(shp_path).to_crs(4326).to_json())
    if optional:
        return {"type": "FeatureCollection", "features": []}
    sys.exit(f"Missing data file: put {stem}.geojson (or {stem}.shp) in {DATA_DIR}")


def hex_to_rgba(hex_colour: str, alpha: float) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def build() -> None:
    zambia = load_layer(DATA_FILES["zambia"])
    protected = load_layer(DATA_FILES["protected"])
    chiefdoms = load_layer(DATA_FILES["chiefdoms"])
    roads = load_layer(DATA_FILES["roads"], optional=True)
    rivers = load_layer(DATA_FILES["rivers"], optional=True)

    m = folium.Map(
        location=MAP_CENTER, zoom_start=MAP_ZOOM, tiles=None,
        prefer_canvas=True, control_scale=False, attributionControl=True,
    )
    light_gray_url = ("https://server.arcgisonline.com/ArcGIS/rest/services/"
                      "Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}")
    folium.TileLayer(
        tiles=light_gray_url, attr="Tiles &copy; Esri", name="Light Gray Basemap",
        overlay=False, control=True, show=True, max_zoom=19, max_native_zoom=16,
    ).add_to(m)
    folium.TileLayer(
        tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        attr="&copy; OpenStreetMap contributors", name="OpenStreetMap",
        overlay=False, control=True, show=False, max_zoom=19,
    ).add_to(m)
    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles &copy; Esri", name="Satellite Imagery",
        overlay=False, control=True, show=False, max_zoom=18,
    ).add_to(m)

    zam_layer = folium.GeoJson(
        zambia, name="Zambia Boundary",
        style_function=lambda f: {"color": BOUNDARY_COLOUR, "fillOpacity": 0, "weight": 2},
    ).add_to(m)

    def park_style(feature):
        if feature["properties"].get("DESIG") == "National Park":
            return {"color": PARK_LINE, "fillColor": PARK_FILL, "fillOpacity": 0.8, "weight": 1.2}
        return {"color": CCA_LINE, "fillColor": CCA_FILL, "fillOpacity": 0.75, "weight": 1.2}

    pa_layer = folium.GeoJson(
        protected, name="Protected Areas", style_function=park_style,
        tooltip=folium.GeoJsonTooltip(fields=["NAME", "DESIG"],
                                      aliases=["Protected Area:", "Type:"], sticky=True),
        popup=folium.GeoJsonPopup(fields=["NAME", "DESIG", "STATUS", "Area_Ha"],
                                  aliases=["Protected Area:", "Designation:", "Status:", "Area (Ha):"]),
    ).add_to(m)

    ch_layer = folium.GeoJson(
        chiefdoms, name="COMACO Chiefdoms",
        style_function=lambda f: {"color": CHIEF_LINE, "fillColor": CHIEF_FILL, "fillOpacity": 0.55, "weight": 1.4},
        tooltip=folium.GeoJsonTooltip(fields=["Name", "Project_Ar"],
                                      aliases=["Chiefdom:", "Project Area:"], sticky=True),
        popup=folium.GeoJsonPopup(fields=["Name", "Project_Ar", "Ethnicity", "LanguageGr", "AreaHA"],
                                  aliases=["Chiefdom:", "Project Area:", "Ethnicity:",
                                           "Language Group:", "Area (ha):"]),
    ).add_to(m)

    roads_layer = folium.GeoJson(
        roads, name="Roads", show=SHOW_ROADS,
        style_function=lambda f: {"color": ROAD_COLOUR, "opacity": 0.55, "weight": 1.5},
    ).add_to(m)

    rivers_layer = folium.GeoJson(
        rivers, name="Rivers", show=SHOW_RIVERS,
        style_function=lambda f: {"color": RIVER_COLOUR, "opacity": 0.55, "weight": 1.5},
    ).add_to(m)

    folium.LayerControl(position="topleft", collapsed=False, autoZIndex=True).add_to(m)

    mini_map = MiniMap(
        tile_layer=folium.TileLayer(tiles=light_gray_url, attr="Tiles &copy; Esri",
                                    max_zoom=16, min_zoom=0),
        position="topleft", width=130, height=130,
        collapsed_width=25, collapsed_height=25, zoom_level_offset=-4,
        center_fixed=False, zoom_animation=False, toggle_display=True,
        auto_toggle_display=False, minimized=False,
    ).add_to(m)

    html = m.get_root().render()

    placeholders = {
        "__MAP__": m.get_name(),
        "__ZAM__": zam_layer.get_name(),
        "__PA__": pa_layer.get_name(),
        "__CH__": ch_layer.get_name(),
        "__MINI__": mini_map.get_name(),
        "__ROADS__": roads_layer.get_name(),
        "__RIVERS__": rivers_layer.get_name(),
        "__PARK_FILL__": PARK_FILL, "__PARK_LINE__": PARK_LINE,
        "__CCA_FILL__": CCA_FILL, "__CCA_LINE__": CCA_LINE,
        "__CHIEF_FILL__": CHIEF_FILL, "__CHIEF_LINE__": CHIEF_LINE,
        "__CHIEF_BADGE__": CHIEF_BADGE,
        "__CHIEF_LEGEND__": hex_to_rgba(CHIEF_FILL, 0.55),
        "__ROAD__": ROAD_COLOUR, "__RIVER__": RIVER_COLOUR, "__BOUNDARY__": BOUNDARY_COLOUR,
        "__SOURCES__": SOURCES, "__EXPORT_TITLE__": EXPORT_TITLE,
        "__EXPORT_PRESETS__": json.dumps(EXPORT_PRESETS),
        "__CENTER__": json.dumps(MAP_CENTER), "__ZOOM__": str(MAP_ZOOM),
    }

    def fill(text: str) -> str:
        for key, value in placeholders.items():
            text = text.replace(key, value)
        return text

    def insert_before(page: str, marker: str, chunk: str, last: bool = False) -> str:
        pos = page.rfind(marker) if last else page.find(marker)
        if pos == -1:
            sys.exit(f"Could not find {marker!r} in folium's output (folium version change?).")
        return page[:pos] + chunk + page[pos:]

    if '"minimized": false' in html:
        html = html.replace('"minimized": false', '"minimized": window.innerWidth < 700')

    html = insert_before(html, "</head>", fill(BASE_CSS) + fill(CUSTOM_CSS))
    html = insert_before(html, "</body>", fill(CUSTOM_BODY_HTML), last=True)
    html = insert_before(html, "</html>", "<script>\n" + fill(CUSTOM_JS) + "\n</script>\n", last=True)

    if "<html>" in html:
        html = html.replace("<html>", '<html lang="en">', 1)
    html = insert_before(html, "</head>", f"<title>{PAGE_TITLE}</title>\n")

    OUTPUT_FILE.write_text(html, encoding="utf-8")
    size_mb = OUTPUT_FILE.stat().st_size / 1e6
    print(f"Done. Wrote {OUTPUT_FILE.name} ({size_mb:.1f} MB). Open it in your browser.")


if __name__ == "__main__":
    build()
