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

try:
    import folium
    from folium.plugins import MiniMap
except ImportError:
    sys.exit("The 'folium' package is missing. Install it with:  pip install folium")

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
OUTPUT_FILE = HERE / "index.html"

# =====================================================================
# 1. SETTINGS YOU CAN EDIT
# =====================================================================
PAGE_TITLE = "COMACO Map | Chiefdoms and Protected Areas, Zambia"
EXPORT_TITLE = "COMACO Operating Areas: Customary Chiefdoms and Protected Areas, Zambia"
SOURCES = "COMACO; DNPW Zambia; Esri; OpenStreetMap"

MAP_CENTER = [-13.1339, 27.8493]
MAP_ZOOM = 6

# Default Colours
PARK_FILL, PARK_LINE = "#0B6E04", "#06400A"
CCA_FILL, CCA_LINE = "#1E9C8A", "#0F5F54"
CHIEF_FILL, CHIEF_LINE = "#C99A3E", "#4A3512"
CHIEF_BADGE = "#A8782A"
ROAD_COLOUR, RIVER_COLOUR, BOUNDARY_COLOUR = "#D95F02", "#1F78B4", "#404040"

SHOW_ROADS = False
SHOW_RIVERS = False

DATA_FILES = {
    "zambia": "zambia_boundary",
    "protected": "protected_areas",
    "chiefdoms": "chiefdoms",
    "roads": "roads",
    "rivers": "rivers",
}

# =====================================================================
# 2. PAGE PARTS (CSS, HTML controls, JavaScript)
# =====================================================================
CUSTOM_CSS = r'''
<style>
.map-label { background: none; border: none; pointer-events: none; }
.map-label span {
    position: absolute;
    transform: translate(-50%, -50%);
    white-space: nowrap;
    font-family: Arial, sans-serif;
    font-weight: bold;
    line-height: 1;
    text-shadow: -1px -1px 0 #fff, 1px -1px 0 #fff, -1px 1px 0 #fff, 1px 1px 0 #fff, 0 0 4px #fff;
}
.map-label.lbl-pa span { font-size: clamp(10px, calc(8px + 0.28vw + 0.18vh), 13px); color: #0A4A06; }
.map-label.lbl-cca span { font-size: clamp(9px, calc(7px + 0.27vw + 0.17vh), 12px); color: __CCA_LINE__; }
.map-label.lbl-ch span { font-size: clamp(9px, calc(7px + 0.26vw + 0.17vh), 11.5px); color: __CHIEF_LINE__; font-weight: 600; }
.layers-toggle-head {
    cursor: pointer; font: bold 13px Arial, sans-serif; padding: 6px 10px;
    border-bottom: 1px solid #ddd; user-select: none; background: #fff;
}

/* Style & Labels Panel (excluded from PNG export) */
#style-panel {
    position: fixed;
    left: 10px;
    z-index: 9999;
    background: white;
    border: 2px solid rgba(0,0,0,0.2);
    border-radius: 4px;
    font-family: Arial, sans-serif;
    font-size: 12px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.2);
    min-width: 155px;
}
#style-panel-head {
    cursor: pointer;
    font-weight: bold;
    font-size: 13px;
    padding: 6px 10px;
    user-select: none;
    background: #fff;
    border-radius: 4px;
}
#style-panel-body {
    display: none;
    padding: 8px 10px;
    border-top: 1px solid #ddd;
    max-height: 44vh;
    overflow-y: auto;
    width: 230px;
}
.style-sec-title {
    font-weight: bold;
    font-size: 11px;
    text-transform: uppercase;
    color: #555;
    margin: 8px 0 5px 0;
    border-bottom: 1px solid #eee;
    padding-bottom: 2px;
}
.style-sec-title:first-child { margin-top: 0; }
.style-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 6px;
    gap: 6px;
}
.style-row label {
    flex: 1;
    color: #222;
    font-size: 12px;
}
.style-row input[type="color"] {
    width: 26px;
    height: 22px;
    padding: 0;
    border: 1px solid #ccc;
    border-radius: 3px;
    cursor: pointer;
    background: none;
}
.style-row input[type="range"] {
    width: 78px;
    cursor: pointer;
}
.style-row select {
    width: 84px;
    height: 24px;
    border: 1px solid #ccc;
    border-radius: 3px;
    background: #fff;
    font-size: 12px;
}
.grid-frame {
    position: fixed;
    z-index: 998;
    background: #fff;
    pointer-events: none;
    font-family: Arial, sans-serif;
    font-size: clamp(9px, calc(8px + 0.15vw), 11px);
    font-weight: bold;
    color: #333;
}
.grid-frame-x {
    left: 0;
    right: 0;
    height: var(--grid-margin, 24px);
}
.grid-frame-x.grid-top { top: 0; border-bottom: 1px solid #fff; }
.grid-frame-x.grid-bottom { bottom: 0; border-top: 1px solid #fff; }
.grid-frame-y {
    top: 0;
    bottom: 0;
    width: var(--grid-margin, 24px);
}
.grid-frame-y.grid-left { left: 0; border-right: 1px solid #fff; }
.grid-frame-y.grid-right { right: 0; border-left: 1px solid #fff; }
.grid-number {
    position: absolute;
    white-space: nowrap;
    background: #fff;
    line-height: 13px;
    padding: 0 2px;
}
.grid-frame-x .grid-number { top: 5px; transform: translateX(-50%); }
.grid-frame-y .grid-number { left: 50%; transform: translate(-50%, -50%) rotate(-90deg); }
.style-chk-row {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-bottom: 5px;
    cursor: pointer;
    font-size: 12px;
    color: #222;
}
#style-reset-btn {
    width: 100%;
    margin-top: 6px;
    padding: 5px 8px;
    font-size: 11px;
    font-weight: bold;
    background: #f4f4f4;
    border: 1px solid #ccc;
    border-radius: 3px;
    cursor: pointer;
}
#style-reset-btn:hover { background: #e8e8e8; }

/* Draw & Measure panel (same look as the Style panel; excluded from PNG export) */
#draw-panel {
    position: fixed; left: 10px; z-index: 9999; background: white;
    border: 2px solid rgba(0,0,0,0.2); border-radius: 4px;
    font-family: Arial, sans-serif; font-size: 12px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.2); min-width: 155px;
}
#draw-panel-head {
    cursor: pointer; font-weight: bold; font-size: 13px; padding: 6px 10px;
    user-select: none; background: #fff; border-radius: 4px;
}
#draw-panel-body {
    display: none; padding: 8px 10px; border-top: 1px solid #ddd;
    max-height: 44vh; overflow-y: auto; width: 230px;
}
.draw-btn-row { display: flex; gap: 6px; margin: 4px 0 8px 0; }
.draw-btn-row button, .draw-tool-btn {
    flex: 1; padding: 6px 8px; font-size: 12px; font-weight: bold; background: #f4f4f4;
    border: 1px solid #ccc; border-radius: 3px; cursor: pointer;
}
.draw-btn-row button:hover { background: #e8e8e8; }
.draw-btn-row button.active { background: #c2185b; color: #fff; border-color: #8e0038; }
.draw-note { font-size: 11px; color: #555; line-height: 1.35; margin-bottom: 4px; }
#draw-list { margin-bottom: 6px; }
.draw-empty { font-size: 11px; color: #777; padding: 2px 0 4px 0; }
.draw-row {
    display: flex; align-items: center; gap: 6px; padding: 5px 0; border-bottom: 1px solid #eee;
}
.draw-swatch { width: 12px; height: 12px; border-radius: 2px; border: 1px solid #555; flex: none; }
.draw-info { flex: 1; min-width: 0; font-size: 11px; line-height: 1.3; color: #222; }
.draw-info b { font-size: 12px; }
.draw-mini-btn {
    flex: none; border: 1px solid #ccc; background: #f4f4f4; border-radius: 3px;
    cursor: pointer; font-size: 11px; padding: 3px 6px;
}
.draw-mini-btn:hover { background: #e8e8e8; }
#draw-msg { font-size: 11px; color: #b00020; min-height: 14px; }

#draw-hud {
    display: none; position: fixed; top: 56px; left: 50%; transform: translateX(-50%);
    z-index: 9999; background: rgba(255,255,255,0.97); border: 2px solid #c2185b;
    border-radius: 4px; padding: 6px 10px; font-family: Arial, sans-serif; font-size: 13px;
    color: #222; box-shadow: 0 2px 6px rgba(0,0,0,0.25); align-items: center;
    justify-content: center; flex-wrap: wrap; gap: 6px 8px; max-width: 92vw;
}
#draw-hud button {
    padding: 5px 10px; font-size: 12px; font-weight: bold; background: #f4f4f4;
    border: 1px solid #ccc; border-radius: 3px; cursor: pointer;
}
#draw-hud button#draw-finish { background: #c2185b; color: #fff; border-color: #8e0038; }

.draw-label {
    background: rgba(255,255,255,0.93); border: 1px solid #333; color: #111;
    font: bold clamp(9px, calc(8px + 0.2vw), 12px) Arial, sans-serif;
    padding: 1px clamp(3px, 0.3vw, 5px); box-shadow: none;
}
.draw-label:before { display: none; }
.drawing-on .leaflet-container, .drawing-on .leaflet-interactive { cursor: crosshair !important; }
.drawing-on .leaflet-tooltip:not(.draw-label) { display: none !important; }

/* Live weather block inside the selection info card */
.wx-box { margin-top: 8px; padding-top: 7px; border-top: 1px solid #ddd; font-size: 12px; color: #333; }
.wx-title { font-weight: bold; font-size: 11px; text-transform: uppercase; color: #555; margin-bottom: 5px; }
.wx-cond { font-size: 13px; font-weight: bold; color: #222; margin-bottom: 4px; }
.wx-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px 10px; }
.wx-stat span { display: block; font-size: 10.5px; color: #666; }
.wx-stat b { font-size: 14px; color: #111; }
.wx-note { font-size: 10px; color: #777; margin-top: 6px; line-height: 1.3; }
.wx-note a { color: #555; }
.wx-loading, .wx-error { font-size: 11px; color: #777; }

/* Cartographic scale bar (alternating black / white segments) */
.leaflet-bottom .leaflet-control.map-scalebar {
    margin-left: 12px !important;
    margin-bottom: 34px !important;
    background: rgba(255, 255, 255, 0.88);
    border-radius: 3px;
    padding: 5px 16px 6px 16px;
    box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25);
    font-family: Arial, sans-serif;
    pointer-events: none;
}
.map-scalebar .sb-wrap { position: relative; height: 26px; }
.map-scalebar .sb-labels span {
    position: absolute; top: 0; transform: translateX(-50%);
    font-size: 11px; font-weight: bold; color: #111; white-space: nowrap; line-height: 1;
}
.map-scalebar .sb-bar {
    position: absolute; left: 0; right: 0; top: 14px; height: 7px;
    border: 1px solid #111; display: flex; box-sizing: content-box; margin-left: -1px;
}
.map-scalebar .sb-seg { flex: 1; display: block; }
.map-scalebar .sb-dark { background: #111; }
.map-scalebar .sb-light { background: #fff; }
</style>

<style>
@supports (height: 100dvh) {
    #__MAP__ { height: 100dvh !important; }
}
:root {
    --grid-margin: clamp(20px, 2.8vmin, 28px);
    --map-ui-font: clamp(11px, calc(9px + 0.3vw + 0.16vh), 15px);
}
.legend-head { cursor: pointer; user-select: none; }
#map-legend.legend-collapsed > div, #map-legend.legend-collapsed br { display: none !important; }
#map-legend {
    right: 34px !important;
    bottom: 34px !important;
    font-size: clamp(11px, calc(9px + 0.32vw + 0.18vh), 15px) !important;
    padding: clamp(6px, 0.55vw, 11px) clamp(8px, 0.75vw, 14px) !important;
    max-width: min(60vw, 320px);
}
#selection-info-card {
    right: var(--grid-safe-inset, 34px) !important;
    width: clamp(200px, 22vw, 320px) !important;
    padding: clamp(8px, 0.7vw, 14px) !important;
    font-size: var(--map-ui-font);
    max-height: min(55vh, 480px);
    overflow-y: auto;
}
#map-metadata-footer {
    bottom: calc(var(--grid-margin, 24px) + 8px) !important;
    max-width: min(520px, calc(100vw - 420px)) !important;
    white-space: nowrap !important;
    text-align: center;
    font-size: clamp(9px, calc(8px + 0.15vw), 11px) !important;
    padding: 3px 8px !important;
    overflow: hidden;
    text-overflow: ellipsis;
}
#north-arrow {
    width: clamp(32px, 3vw, 42px) !important;
    height: clamp(42px, 5.2vh, 56px) !important;
    font-size: clamp(12px, calc(10px + 0.25vw), 16px) !important;
}
#search-container {
    width: clamp(250px, 28vw, 420px) !important;
    top: var(--map-edge-gap, 10px) !important;
}
#search-input {
    font-size: clamp(13px, calc(11px + 0.22vw), 16px) !important;
}
#map-selection-title {
    top: calc(var(--map-edge-gap, 10px) + 46px) !important;
    max-width: calc(100vw - 2 * var(--grid-margin) - 40px);
    white-space: normal !important;
    text-align: center;
    font-size: clamp(13px, calc(11px + 0.32vw), 19px) !important;
    padding: clamp(4px, 0.4vw, 7px) clamp(8px, 1vw, 18px) !important;
}
#style-panel, #draw-panel {
    font-size: var(--map-ui-font) !important;
    max-width: min(300px, calc(100vw - 2 * var(--grid-margin) - 20px));
}
#style-panel-body, #draw-panel-body {
    width: clamp(190px, 18vw, 260px);
}
#style-panel-head, #draw-panel-head {
    font-size: clamp(12px, calc(10px + 0.25vw), 15px) !important;
}
.leaflet-control-zoom a {
    width: clamp(28px, 2.4vw, 34px) !important;
    height: clamp(28px, 2.4vw, 34px) !important;
    line-height: clamp(28px, 2.4vw, 34px) !important;
}
.map-scalebar .sb-labels span {
    font-size: clamp(9px, calc(8px + 0.18vw), 12px);
}
.leaflet-bottom .leaflet-control.map-scalebar {
    margin-left: calc(var(--grid-margin) + 6px) !important;
    padding: clamp(4px, 0.35vw, 6px) clamp(8px, 1vw, 16px);
}

@media (max-width: 700px) {
    #search-container {
        left: 54px !important; right: 56px !important;
        width: auto !important; transform: none !important;
    }
    #search-input { font-size: 16px !important; padding: 9px 8px !important; }
    #search-results { max-height: 40vh !important; }
    #search-results > div { padding: 11px 10px !important; }

    #north-arrow {
        width: 34px !important; height: 46px !important; font-size: 13px !important;
        padding-top: 4px !important;
    }
    #map-selection-title {
        left: 54px !important; right: 56px !important;
        transform: none !important; white-space: normal !important;
        font-size: 14px !important; padding: 5px 10px !important; text-align: center;
    }
    #selection-info-card {
        left: var(--grid-safe-inset, 10px) !important;
        right: var(--grid-safe-inset, 10px) !important; width: auto !important;
        bottom: 72px !important; max-height: 34vh; overflow-y: auto;
    }
    #map-legend {
        right: 34px !important; bottom: 34px !important;
        font-size: 12px !important; padding: 6px 9px !important; max-width: 60vw;
    }
    #map-metadata-footer {
        white-space: nowrap !important; font-size: 8px !important; text-align: center;
        width: auto !important;
        max-width: calc(100vw - 160px) !important;
        bottom: calc(var(--grid-margin, 24px) + 6px) !important;
        padding: 2px 5px !important;
    }
    .leaflet-bottom { bottom: 30px; }
    .leaflet-bottom .leaflet-control.map-scalebar {
        margin-left: calc(var(--grid-margin) + 6px) !important;
        margin-bottom: 34px !important;
    }
    .leaflet-touch .leaflet-bar a { width: 36px; height: 36px; line-height: 36px; }
    #reset-view-btn { width: 38px !important; height: 36px !important; }
    #export-map-btn { padding: 8px 10px !important; font-size: 12px !important; }
    .layers-toggle-head { padding: 9px 12px; font-size: 14px; }
    .leaflet-control-layers-list label { padding: 3px 0; font-size: 14px; }
    #style-panel-body { max-height: 35vh; width: 210px; }
    #draw-panel-body { max-height: 35vh; width: 210px; }
    #draw-hud { left: 54px !important; right: 56px !important; transform: none !important; top: 56px !important; max-width: none; }
    #draw-hud button { padding: 8px 12px; font-size: 13px; }
}

@media (max-height: 500px) {
    #map-metadata-footer { display: none !important; }
    #selection-info-card { max-height: 40vh; bottom: calc(var(--grid-margin) + 6px) !important; }
    #map-legend { bottom: calc(var(--grid-margin) + 6px) !important; }
    .leaflet-bottom .leaflet-control.map-scalebar { margin-bottom: 34px !important; }
}

/* ===== Accessibility & mobile improvements ===== */
.comaco-high-contrast #map-legend,
.comaco-high-contrast #selection-info-card,
.comaco-high-contrast #style-panel,
.comaco-high-contrast #draw-panel,
.comaco-high-contrast #search-container > div,
.comaco-high-contrast #map-selection-title,
.comaco-high-contrast #map-metadata-footer,
.comaco-high-contrast #north-arrow,
.comaco-high-contrast #reset-view-btn,
.comaco-high-contrast #export-map-btn {
    border-width: 3px !important;
    border-color: #000 !important;
    background: #fff !important;
    color: #000 !important;
}
.comaco-high-contrast .map-label span {
    text-shadow: -1px -1px 0 #fff, 1px -1px 0 #fff, -1px 1px 0 #fff, 1px 1px 0 #fff, 0 0 6px #fff;
    font-weight: 800;
}
.comaco-high-contrast .leaflet-control-layers,
.comaco-high-contrast .leaflet-control-zoom a {
    border: 2px solid #000 !important;
}

/* Larger touch targets on phones */
.comaco-mobile .draw-tool-btn,
.comaco-mobile #draw-hud button,
.comaco-mobile .draw-mini-btn,
.comaco-mobile #style-reset-btn {
    min-height: 44px;
    padding: 10px 12px !important;
    font-size: 14px !important;
}
.comaco-mobile #draw-hud {
    top: 64px !important;
    padding: 10px 12px;
    gap: 10px;
}
.comaco-mobile .draw-btn-row { gap: 10px; }
.comaco-mobile #style-panel-body,
.comaco-mobile #draw-panel-body { max-height: 42vh; }

/* Keyboard focus rings */
#style-panel-head:focus,
#draw-panel-head:focus,
.layers-toggle-head:focus,
.legend-head:focus,
#reset-view-btn:focus,
#export-map-btn:focus,
#search-input:focus,
#search-clear:focus,
.draw-tool-btn:focus,
#draw-hud button:focus {
    outline: 3px solid #005fcc;
    outline-offset: 2px;
}
.drawing-on .leaflet-container,
.drawing-on .leaflet-interactive { cursor: crosshair !important; }

</style>
'''

CUSTOM_BODY_HTML = r'''<div id="map-static-title" style="
display: none;
position: fixed;
top: 12px;
left: 50%;
transform: translateX(-50%);
z-index: 9998;
background-color: rgba(255, 255, 255, 0.96);
border: 2px solid #5A5A38;
border-radius: 4px;
padding: 6px 18px;
font-family: Arial, sans-serif;
font-size: 17px;
font-weight: bold;
color: #222;
white-space: nowrap;"></div>

<div id="north-arrow" role="img" aria-label="North arrow" style="
position: fixed;
top: 10px;
right: 10px;
width: 38px;
height: 52px;
z-index: 9999;
background-color: white;
border: 2px solid rgba(0,0,0,0.3);
border-radius: 4px;
text-align: center;
font-family: Arial, sans-serif;
font-weight: bold;
font-size: 15px;
line-height: 1.2;
padding-top: 4px;
box-shadow: 0 1px 4px rgba(0,0,0,0.2);">
N<br>
&#9650;
</div>
    
<div id="map-selection-title" role="status" aria-live="polite" style="
display: none;
position: fixed;
top: 56px;
left: 50%;
transform: translateX(-50%);
z-index: 9998;
background-color: rgba(255, 255, 255, 0.96);
border: 2px solid #5A5A38;
border-radius: 4px;
padding: 6px 18px;
font-family: Arial, sans-serif;
font-size: 18px;
font-weight: bold;
color: #222;
box-shadow: 0 2px 6px rgba(0,0,0,0.2);
white-space: nowrap;">
</div>
    
<div id="selection-info-card" role="region" aria-label="Selected feature details" aria-live="polite" style="
display: none;
position: fixed;
bottom: 245px;
right: 20px;
width: 240px;
z-index: 9999;
background-color: rgba(255, 255, 255, 0.96);
border: 2px solid #5A5A38;
border-radius: 4px;
padding: 10px 12px;
font-family: Arial, sans-serif;
box-shadow: 0 2px 6px rgba(0,0,0,0.2);">
</div>
    
<div id="map-metadata-footer" style="
position: fixed;
bottom: 10px;
left: 50%;
transform: translateX(-50%);
z-index: 9998;
background-color: rgba(255, 255, 255, 0.9);
border: 1px solid #bbb;
border-radius: 3px;
padding: 4px 12px;
font-family: Arial, sans-serif;
font-size: 11px;
color: #333;
white-space: nowrap;">
<b>Sources:</b> COMACO | DNPW Zambia | Esri | OpenStreetMap
</div>
    
<style>
.leaflet-control-attribution {
    right: auto !important;
    left: 4px !important;
    bottom: 4px !important;
    max-width: calc(100vw - 180px);
    font-size: 10px;
    background: rgba(255, 255, 255, 0.9) !important;
}
</style>

<div id="map-legend" role="region" aria-label="Map legend" style="
position: fixed;
bottom: 20px;
right: 20px;
z-index: 9999;
background-color: white;
padding: 10px 12px;
border: 2px solid grey;
border-radius: 4px;
font-family: Arial, sans-serif;
font-size: 14px;">

<b class="legend-head">Legend</b><br><br>

<div class="legend-pa" style="margin-bottom:4px;">
<span id="leg-swatch-park" style="
display:inline-block;
width:15px;
height:15px;
background:__PARK_FILL__;
border:1px solid __PARK_LINE__;
box-sizing:border-box;
vertical-align:middle;
margin-right:6px;"></span>
State Protected Area / National Park
</div>

<div class="legend-pa" style="margin-bottom:4px;">
<span id="leg-swatch-cca" style="
display:inline-block;
width:15px;
height:15px;
background:__CCA_FILL__;
border:1px solid __CCA_LINE__;
box-sizing:border-box;
vertical-align:middle;
margin-right:6px;"></span>
Community Conservation Area
</div>

<div class="legend-ch" style="margin-bottom:4px;">
<span id="leg-swatch-chief" style="
display:inline-block;
width:15px;
height:15px;
background:__CHIEF_LEGEND__;
border:1px solid __CHIEF_LINE__;
box-sizing:border-box;
vertical-align:middle;
margin-right:6px;"></span>
Customary Chiefdom — COMACO operating area
</div>

<div class="legend-zb" style="margin-bottom:4px;">
<span id="leg-swatch-zb" style="
display:inline-block;
width:15px;
height:3px;
background:__BOUNDARY__;
vertical-align:middle;
margin-right:6px;"></span>
Zambia boundary
</div>

<div class="legend-roads" style="display:none; margin-bottom:4px;">
<span id="leg-swatch-roads" style="
display:inline-block;
width:15px;
height:3px;
background:__ROAD__;
vertical-align:middle;
margin-right:6px;"></span>
Roads
</div>

<div class="legend-rivers" style="display:none;">
<span id="leg-swatch-rivers" style="
display:inline-block;
width:15px;
height:3px;
background:__RIVER__;
vertical-align:middle;
margin-right:6px;"></span>
Rivers
</div>

</div>
    
<div id="search-container" style="
position: fixed;
top: 10px;
left: 50%;
transform: translateX(-50%);
width: 340px;
z-index: 9999;
font-family: Arial, sans-serif;">

    <div style="
    display: flex;
    background: white;
    border: 2px solid grey;
    border-radius: 4px;">

        <input id="search-input" type="text" autocomplete="off"
        placeholder="Search Protected Area or Customary Chiefdom..."
        role="combobox" aria-autocomplete="list" aria-controls="search-results" aria-expanded="false" aria-label="Search National Park, CCA or Chiefdom"
        style="
        flex: 1;
        border: none;
        outline: none;
        padding: 8px 10px;
        font-size: 14px;
        border-radius: 4px;">

        <button id="search-clear" title="Clear selection" aria-label="Clear selection and search" style="
        border: none;
        background: white;
        cursor: pointer;
        font-size: 16px;
        padding: 0 10px;
        color: #666;">&#10005;</button>
    </div>

    <div id="search-results" role="listbox" aria-label="Search results" style="
    display: none;
    background: white;
    border: 2px solid grey;
    border-top: none;
    max-height: 260px;
    overflow-y: auto;"></div>
</div>
    
<script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"></script>
<button id="reset-view-btn" title="Reset map view to Zambia" aria-label="Reset map view to Zambia" style="
position: fixed;
top: 10px;
left: 10px;
width: 34px;
height: 32px;
z-index: 9999;
background-color: white;
border: 2px solid rgba(0,0,0,0.2);
border-radius: 4px;
font-size: 16px;
line-height: 1;
cursor: pointer;
box-shadow: 0 1px 4px rgba(0,0,0,0.2);">
&#8962;
</button>

<div id="style-panel">
    <div id="style-panel-head">&#9656; Style &amp; Labels</div>
    <div id="style-panel-body">
        <div class="style-sec-title">Map Labels</div>
        <label class="style-chk-row">
            <input type="checkbox" id="toggle-lbl-pa" checked> Protected Area Labels
        </label>
        <label class="style-chk-row">
            <input type="checkbox" id="toggle-lbl-ch" checked> Chiefdom Labels
        </label>

        <div class="style-sec-title">Grid</div>
        <label class="style-chk-row">
            <input type="checkbox" id="toggle-grid"> Show Latitude/Longitude Grid
        </label>
        <div class="style-row">
            <label for="grid-spacing">Spacing</label>
            <select id="grid-spacing">
                <option value="0.2">0.2 degrees</option>
                <option value="0.5">0.5 degrees</option>
                <option value="1">1 degree</option>
                <option value="2">2 degrees</option>
                <option value="5" selected>5 degrees</option>
            </select>
        </div>
        <div class="style-row">
            <label>Grid Colour</label>
            <input type="color" id="color-grid" value="#666666">
            <input type="range" id="opacity-grid" min="0" max="1" step="0.05" value="0.55">
        </div>

        <div class="style-sec-title">Basemap</div>
        <div class="style-row">
            <label>Tint</label>
            <input type="color" id="color-basemap" value="#ffffff">
            <input type="range" id="opacity-basemap" min="0" max="1" step="0.05" value="1">
        </div>

        <div class="style-sec-title">Layer Colours &amp; Opacity</div>
        <div class="style-row">
            <label>National Park</label>
            <input type="color" id="color-park" value="__PARK_FILL__">
            <input type="range" id="opacity-park" min="0" max="1" step="0.05" value="0.8">
        </div>
        <div class="style-row">
            <label>CCA</label>
            <input type="color" id="color-cca" value="__CCA_FILL__">
            <input type="range" id="opacity-cca" min="0" max="1" step="0.05" value="0.75">
        </div>
        <div class="style-row">
            <label>Chiefdoms</label>
            <input type="color" id="color-chief" value="__CHIEF_FILL__">
            <input type="range" id="opacity-chief" min="0" max="1" step="0.05" value="0.45">
        </div>
        <div class="style-row">
            <label>Boundary</label>
            <input type="color" id="color-zb" value="__BOUNDARY__">
            <input type="range" id="opacity-zb" min="0" max="1" step="0.05" value="1">
        </div>
        <div class="style-row">
            <label>Roads</label>
            <input type="color" id="color-roads" value="__ROAD__">
            <input type="range" id="opacity-roads" min="0" max="1" step="0.05" value="0.55">
        </div>
        <div class="style-row">
            <label>Rivers</label>
            <input type="color" id="color-rivers" value="__RIVER__">
            <input type="range" id="opacity-rivers" min="0" max="1" step="0.05" value="0.55">
        </div>

        <div class="style-sec-title">Accessibility</div>
        <label class="style-chk-row">
            <input type="checkbox" id="toggle-high-contrast"> High contrast mode
        </label>

        <button id="style-reset-btn" type="button">Reset Default Style</button>
    </div>
</div>

<div id="draw-panel">
    <div id="draw-panel-head">&#9656; Draw &amp; Measure</div>
    <div id="draw-panel-body">
        <div class="style-sec-title">Draw on the map</div>
        <div class="draw-btn-row">
            <button type="button" id="draw-btn-polygon" class="draw-tool-btn">Polygon</button>
            <button type="button" id="draw-btn-line" class="draw-tool-btn">Line</button>
        </div>
        <div class="style-row">
            <label>Colour</label>
            <input type="color" id="draw-colour" value="#c2185b">
        </div>
        <div class="draw-note">Click the map to add points. Double-click, press Enter, or tap Finish to complete. Backspace undoes the last point.</div>

        <div class="style-sec-title">Your drawings</div>
        <div id="draw-list"></div>
        <div class="draw-btn-row">
            <button type="button" id="draw-export">Export GeoJSON</button>
            <button type="button" id="draw-clear">Clear all</button>
        </div>
        <div id="draw-msg"></div>
    </div>
</div>

<div id="draw-hud" role="status" aria-live="assertive" aria-label="Drawing instructions">
    <span id="draw-hud-text"></span>
    <button type="button" id="draw-undo">Undo</button>
    <button type="button" id="draw-finish">Finish</button>
    <button type="button" id="draw-cancel">Cancel</button>
</div>

<button id="export-map-btn" title="Export current map view as PNG" aria-label="Export current map view as PNG image" style="
position: fixed;
top: 320px;
left: 10px;
z-index: 9999;
background-color: white;
border: 2px solid rgba(0,0,0,0.2);
border-radius: 4px;
padding: 6px 12px;
font-family: Arial, sans-serif;
font-size: 13px;
font-weight: bold;
cursor: pointer;
box-shadow: 0 1px 4px rgba(0,0,0,0.2);">
&#11015; Export PNG
</button>
'''

CUSTOM_JS = r'''(function () {
    var map = __MAP__;
    var zamLayer = __ZAM__;
    var paLayer = __PA__;
    var chLayer = __CH__;
    var roadsLayer = __ROADS__;
    var riversLayer = __RIVERS__;

    // CARTOGRAPHIC SCALE BAR (alternating black / white segments, updates with zoom and pan)
    var ScaleBar = L.Control.extend({
        options: {position: "bottomleft", maxWidth: 150},
        onAdd: function (m) {
            var c = L.DomUtil.create("div", "map-scalebar");
            c.innerHTML =
                '<div class="sb-wrap">' +
                '<div class="sb-labels"><span class="sb-l0">0</span><span class="sb-lm"></span><span class="sb-lx"></span></div>' +
                '<div class="sb-bar"><i class="sb-seg sb-dark"></i><i class="sb-seg sb-light"></i></div>' +
                '</div>';
            this._wrap = c.querySelector(".sb-wrap");
            this._lm = c.querySelector(".sb-lm");
            this._lx = c.querySelector(".sb-lx");
            this._l0 = c.querySelector(".sb-l0");
            m.on("move zoom resize", this._update, this);
            this._update();
            return c;
        },
        onRemove: function (m) {
            m.off("move zoom resize", this._update, this);
        },
        _update: function () {
            var m = this._map;
            if (!m) { return; }
            var y = m.getSize().y / 2;
            var maxPx = Math.min(this.options.maxWidth, Math.max(80, m.getSize().x * 0.12));
            var km = m.distance(m.containerPointToLatLng([0, y]),
                                m.containerPointToLatLng([maxPx, y])) / 1000;
            var steps = [0.01, 0.02, 0.04, 0.1, 0.2, 0.4, 1, 2, 4, 10, 20, 40, 100, 200, 400, 1000, 2000];
            var nice = steps[0];
            for (var i = 0; i < steps.length; i++) {
                if (steps[i] <= km) { nice = steps[i]; }
            }
            var px = Math.max(40, Math.round(nice / km * maxPx));
            var inMetres = nice < 1;
            var total = inMetres ? Math.round(nice * 1000) : nice;
            var half = total / 2;
            function clean(v) { return String(Math.round(v * 10) / 10); }
            this._wrap.style.width = px + "px";
            this._l0.style.left = "0px";
            this._lm.style.left = (px / 2) + "px";
            this._lx.style.left = px + "px";
            this._lm.textContent = clean(half);
            this._lx.textContent = clean(total) + (inMetres ? " m" : " km");
        }
    });
    new ScaleBar().addTo(map);


    // =====================================================================
    // DRAW & MEASURE: polygons and lines with live length / area
    // =====================================================================
    var drawnGroup = L.featureGroup().addTo(map);
    var drawPreview = L.featureGroup().addTo(map);
    var drawing = {active: false, mode: null, points: [], cursor: null, raf: null};
    var drawnItems = [];
    var drawCounter = {polygon: 0, line: 0};

    function geodesicArea(ll) {
        // spherical polygon area in square metres
        var n = ll.length, area = 0, d2r = Math.PI / 180;
        if (n < 3) { return 0; }
        for (var i = 0; i < n; i++) {
            var p1 = ll[i], p2 = ll[(i + 1) % n];
            area += ((p2.lng - p1.lng) * d2r) * (2 + Math.sin(p1.lat * d2r) + Math.sin(p2.lat * d2r));
        }
        return Math.abs(area * 6378137 * 6378137 / 2);
    }
    function pathLength(ll, closed) {
        var total = 0;
        for (var i = 0; i < ll.length - 1; i++) { total += map.distance(ll[i], ll[i + 1]); }
        if (closed && ll.length > 2) { total += map.distance(ll[ll.length - 1], ll[0]); }
        return total;
    }
    function fmtLength(m) {
        if (m >= 1000) { return (m / 1000).toLocaleString(undefined, {maximumFractionDigits: 2}) + " km"; }
        return Math.round(m) + " m";
    }
    function fmtHa(m2) {
        var ha = m2 / 10000;
        return ha.toLocaleString(undefined, {maximumFractionDigits: ha < 100 ? 2 : 1}) + " ha";
    }
    function fmtArea(m2) {
        return fmtHa(m2) + " (" + (m2 / 1e6).toLocaleString(undefined, {maximumFractionDigits: 2}) + " km\u00B2)";
    }
    function drawColour() {
        var el = document.getElementById("draw-colour");
        return (el && el.value) || "#c2185b";
    }

    var hudEl = document.getElementById("draw-hud");
    var hudText = document.getElementById("draw-hud-text");
    var btnPoly = document.getElementById("draw-btn-polygon");
    var btnLine = document.getElementById("draw-btn-line");
    var drawMsgEl = document.getElementById("draw-msg");

    function flashMsg(text) {
        if (!drawMsgEl) { return; }
        drawMsgEl.textContent = text;
        setTimeout(function () { if (drawMsgEl.textContent === text) { drawMsgEl.textContent = ""; } }, 2500);
    }

    function hudUpdate() {
        if (!hudText) { return; }
        var n = drawing.points.length;
        var ll = drawing.cursor ? drawing.points.concat([drawing.cursor]) : drawing.points;
        var txt;
        if (drawing.mode === "polygon") {
            txt = "Polygon: " + n + " point" + (n === 1 ? "" : "s");
            txt += ll.length >= 3
                ? "  |  " + fmtArea(geodesicArea(ll)) + "  |  perimeter " + fmtLength(pathLength(ll, true))
                : "  |  click to add points";
        } else {
            txt = "Line: " + n + " point" + (n === 1 ? "" : "s");
            txt += ll.length >= 2
                ? "  |  " + fmtLength(pathLength(ll, false))
                : "  |  click to add points";
        }
        hudText.textContent = txt;
    }

    function refreshPreview() {
        drawPreview.clearLayers();
        var col = drawColour();
        var pts = drawing.points.slice();
        var withCursor = drawing.cursor ? pts.concat([drawing.cursor]) : pts;
        if (withCursor.length >= 2) {
            if (drawing.mode === "polygon" && withCursor.length >= 3) {
                L.polygon(withCursor, {color: col, weight: 2, dashArray: "6 4", fillColor: col,
                                       fillOpacity: 0.12, interactive: false}).addTo(drawPreview);
            } else {
                L.polyline(withCursor, {color: col, weight: 2, dashArray: "6 4",
                                        interactive: false}).addTo(drawPreview);
            }
        }
        pts.forEach(function (pt, i) {
            var isFirst = (i === 0 && drawing.mode === "polygon" && pts.length >= 3);
            var mk = L.circleMarker(pt, {radius: isFirst ? 8 : 4, color: col, weight: 2,
                                         fillColor: "#ffffff", fillOpacity: 1, interactive: isFirst});
            if (isFirst) {
                mk.on("click", function (e) { L.DomEvent.stopPropagation(e); finishDrawing(); });
            }
            mk.addTo(drawPreview);
        });
        drawPreview.bringToFront();
        hudUpdate();
    }

    function setToolButtons() {
        if (btnPoly) { btnPoly.classList.toggle("active", drawing.active && drawing.mode === "polygon"); }
        if (btnLine) { btnLine.classList.toggle("active", drawing.active && drawing.mode === "line"); }
    }

    function endDrawingMode() {
        drawing.active = false;
        drawing.mode = null;
        drawing.points = [];
        drawing.cursor = null;
        document.body.classList.remove("drawing-on");
        map.doubleClickZoom.enable();
        map.dragging.enable();
        map.touchZoom.enable();
        drawPreview.clearLayers();
        if (hudEl) { hudEl.style.display = "none"; }
        setToolButtons();
    }

    function startDrawing(mode) {
        if (drawing.active && drawing.mode === mode) { endDrawingMode(); return; }
        if (drawing.active) { endDrawingMode(); }
        reset();                       // clear any selected area first
        map.closePopup();
        drawing.active = true;
        drawing.mode = mode;
        drawing.points = [];
        drawing.cursor = null;
        document.body.classList.add("drawing-on");
        map.doubleClickZoom.disable();
        // On phones, lock pan/zoom while drawing so taps add points precisely
        if (window.matchMedia("(max-width: 700px)").matches) {
            map.dragging.disable();
            map.touchZoom.disable();
        }
        if (hudEl) { hudEl.style.display = "flex"; }
        setToolButtons();
        var body = document.getElementById("draw-panel-body");
        if (window.innerWidth < 700 && body && body.style.display === "block") {
            document.getElementById("draw-panel-head").click();   // free the screen on phones
        }
        refreshPreview();
    }

    function undoPoint() {
        if (!drawing.active) { return; }
        drawing.points.pop();
        refreshPreview();
    }

    function finishDrawing() {
        if (!drawing.active) { return; }
        var need = drawing.mode === "polygon" ? 3 : 2;
        if (drawing.points.length < need) {
            if (hudText) {
                hudText.textContent = "Add at least " + need + " points first";
                setTimeout(hudUpdate, 1800);
            }
            return;
        }
        addShape(drawing.mode, drawing.points.slice());
        endDrawingMode();
    }

    function addShape(mode, pts) {
        var col = drawColour();
        var layer, rec, label;
        if (mode === "polygon") {
            drawCounter.polygon += 1;
            var area = geodesicArea(pts);
            layer = L.polygon(pts, {color: col, weight: 3, fillColor: col, fillOpacity: 0.2, interactive: false});
            rec = {name: "Polygon " + drawCounter.polygon, type: "polygon",
                   area_m2: area, perimeter_m: pathLength(pts, true)};
            label = fmtHa(area);
        } else {
            drawCounter.line += 1;
            var len = pathLength(pts, false);
            layer = L.polyline(pts, {color: col, weight: 3, interactive: false});
            rec = {name: "Line " + drawCounter.line, type: "line", length_m: len};
            label = fmtLength(len);
        }
        layer.bindTooltip(label, {permanent: true, direction: "center", className: "draw-label", opacity: 1});
        layer.addTo(drawnGroup);
        rec.layer = layer;
        rec.colour = col;
        drawnItems.push(rec);
        drawnGroup.bringToFront();
        renderDrawList();
    }

    function renderDrawList() {
        var box = document.getElementById("draw-list");
        if (!box) { return; }
        box.innerHTML = "";
        if (!drawnItems.length) {
            var empty = document.createElement("div");
            empty.className = "draw-empty";
            empty.textContent = "No drawings yet.";
            box.appendChild(empty);
        }
        drawnItems.forEach(function (rec) {
            var row = document.createElement("div");
            row.className = "draw-row";

            var sw = document.createElement("span");
            sw.className = "draw-swatch";
            sw.style.background = rec.colour;

            var info = document.createElement("div");
            info.className = "draw-info";
            var nm = document.createElement("b");
            nm.textContent = rec.name;
            var detail = document.createElement("div");
            detail.textContent = rec.type === "polygon"
                ? fmtArea(rec.area_m2) + ", perimeter " + fmtLength(rec.perimeter_m)
                : "Length " + fmtLength(rec.length_m);
            info.appendChild(nm);
            info.appendChild(detail);

            var zoomBtn = document.createElement("button");
            zoomBtn.type = "button";
            zoomBtn.className = "draw-mini-btn";
            zoomBtn.textContent = "Zoom";
            zoomBtn.addEventListener("click", function () {
                map.fitBounds(rec.layer.getBounds(), {padding: [40, 40], maxZoom: 14});
            });

            var delBtn = document.createElement("button");
            delBtn.type = "button";
            delBtn.className = "draw-mini-btn";
            delBtn.title = "Delete";
            delBtn.textContent = "\u2715";
            delBtn.addEventListener("click", function () {
                drawnGroup.removeLayer(rec.layer);
                drawnItems.splice(drawnItems.indexOf(rec), 1);
                renderDrawList();
            });

            row.appendChild(sw);
            row.appendChild(info);
            row.appendChild(zoomBtn);
            row.appendChild(delBtn);
            box.appendChild(row);
        });
        setTimeout(layoutControls, 0);
    }

    function exportDrawings() {
        if (!drawnItems.length) { flashMsg("Nothing to export yet."); return; }
        var fc = {type: "FeatureCollection", features: drawnItems.map(function (rec) {
            var f = rec.layer.toGeoJSON();
            var props = {name: rec.name, type: rec.type, colour: rec.colour};
            if (rec.type === "polygon") {
                props.area_m2 = Math.round(rec.area_m2);
                props.area_ha = Math.round(rec.area_m2 / 100) / 100;
                props.perimeter_m = Math.round(rec.perimeter_m);
            } else {
                props.length_m = Math.round(rec.length_m);
            }
            f.properties = props;
            return f;
        })};
        var blob = new Blob([JSON.stringify(fc, null, 2)], {type: "application/geo+json"});
        var url = URL.createObjectURL(blob);
        var a = document.createElement("a");
        a.href = url;
        a.download = "comaco_drawings.geojson";
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
    }

    // map events used while drawing (all ignore events when no tool is active)
    map.on("click", function (e) {
        if (!drawing.active) { return; }
        var last = drawing.points[drawing.points.length - 1];
        if (last && map.latLngToContainerPoint(last).distanceTo(map.latLngToContainerPoint(e.latlng)) < 5) {
            return;               // second click of a double-click
        }
        drawing.points.push(e.latlng);
        drawing.cursor = null;
        refreshPreview();
    });
    map.on("mousemove", function (e) {
        if (!drawing.active || !drawing.points.length) { return; }
        drawing.cursor = e.latlng;
        if (drawing.raf) { return; }
        drawing.raf = requestAnimationFrame(function () { drawing.raf = null; refreshPreview(); });
    });
    map.on("dblclick", function () { if (drawing.active) { finishDrawing(); } });
    map.on("popupopen", function () { if (drawing.active) { map.closePopup(); } });

    document.addEventListener("keydown", function (e) {
        if (!drawing.active) { return; }
        var tag = (e.target && e.target.tagName) || "";
        if (tag === "INPUT" || tag === "TEXTAREA") { return; }
        if (e.key === "Enter") { finishDrawing(); }
        else if (e.key === "Escape") { endDrawingMode(); }
        else if (e.key === "Backspace") { e.preventDefault(); undoPoint(); }
    });

    // panel and buttons
    (function () {
        var head = document.getElementById("draw-panel-head");
        var body = document.getElementById("draw-panel-body");
        if (!head || !body) { return; }
        var open = false;
        head.setAttribute("role", "button");
        head.setAttribute("tabindex", "0");
        head.setAttribute("aria-expanded", "false");
        head.addEventListener("keydown", function (e) {
            if (e.key === "Enter" || e.key === " ") { e.preventDefault(); head.click(); }
        });
        head.addEventListener("click", function () {
            open = !open;
            head.innerHTML = (open ? "&#9662; " : "&#9656; ") + "Draw &amp; Measure";
            head.setAttribute("aria-expanded", open ? "true" : "false");
            body.style.display = open ? "block" : "none";
            if (open) {                       // keep only one tool panel open at a time
                var sb = document.getElementById("style-panel-body");
                if (sb && sb.style.display === "block") { document.getElementById("style-panel-head").click(); }
            }
            setTimeout(layoutControls, 0);
        });
        var styleHead = document.getElementById("style-panel-head");
        if (styleHead) {
            styleHead.addEventListener("click", function () {
                setTimeout(function () {
                    var sb = document.getElementById("style-panel-body");
                    if (sb && sb.style.display === "block" && open) { head.click(); }
                }, 0);
            });
        }
        if (btnPoly) { btnPoly.addEventListener("click", function () { startDrawing("polygon"); }); }
        if (btnLine) { btnLine.addEventListener("click", function () { startDrawing("line"); }); }
        var u = document.getElementById("draw-undo");
        var f = document.getElementById("draw-finish");
        var c = document.getElementById("draw-cancel");
        if (u) { u.addEventListener("click", undoPoint); }
        if (f) { f.addEventListener("click", finishDrawing); }
        if (c) { c.addEventListener("click", endDrawingMode); }
        var ex = document.getElementById("draw-export");
        if (ex) { ex.addEventListener("click", exportDrawings); }
        var cl = document.getElementById("draw-clear");
        if (cl) {
            cl.addEventListener("click", function () {
                if (!drawnItems.length) { return; }
                if (!window.confirm("Delete all drawings?")) { return; }
                drawnGroup.clearLayers();
                drawnItems = [];
                drawCounter = {polygon: 0, line: 0};
                renderDrawList();
            });
        }
        renderDrawList();
    })();

    // LOCATOR INSET: when something is selected, the minimap becomes a fixed map of Zambia
    // with the selected boundary highlighted. With nothing selected it works as before.
    var mini = __MINI__;
    var miniMap = mini && mini._miniMap;
    var insetGroup = null;
    var insetActive = false;
    var insetAutoExpanded = false;
    var zamGeoJSON = null;
    if (miniMap) { miniMap.options.zoomSnap = 0; }

    function setInsetInteractions(on) {
        if (!miniMap) { return; }
        ["dragging", "touchZoom", "scrollWheelZoom", "doubleClickZoom", "boxZoom"].forEach(function (h) {
            if (miniMap[h]) { if (on) { miniMap[h].enable(); } else { miniMap[h].disable(); } }
        });
    }

    function clearInset() {
        if (!miniMap) { return; }
        if (insetGroup) { miniMap.removeLayer(insetGroup); insetGroup = null; }
        if (!insetActive) { return; }
        insetActive = false;
        try {
            mini.options.centerFixed = false;
            mini.options.zoomLevelFixed = false;
            setInsetInteractions(true);
            if (insetAutoExpanded && !mini._minimized) { mini._minimize(); }
            insetAutoExpanded = false;
            mini._onMainMapMoved();
        } catch (err) { /* inset is optional; ignore */ }
        setTimeout(layoutControls, 0);
    }

    function updateInset(entry) {
        if (!miniMap) { return; }
        if (!entry || !entry.layers || !entry.layers.length) { clearInset(); return; }
        try {
            if (insetGroup) { miniMap.removeLayer(insetGroup); insetGroup = null; }
            if (mini._minimized) { mini._restore(); insetAutoExpanded = true; }
            miniMap.invalidateSize({animate: false});

            if (!zamGeoJSON) { zamGeoJSON = zamLayer.toGeoJSON(); }
            insetGroup = L.layerGroup().addTo(miniMap);
            L.geoJSON(zamGeoJSON, {
                style: {color: "#555555", weight: 1.2, fill: false, opacity: 1},
                interactive: false
            }).addTo(insetGroup);
            entry.layers.forEach(function (l) {
                L.geoJSON(l.toGeoJSON(), {
                    style: {color: "#ff6f00", weight: 1.5, fillColor: "#ff6f00", fillOpacity: 0.7, opacity: 1},
                    interactive: false
                }).addTo(insetGroup);
            });

            // lock the inset on the whole country
            insetActive = true;
            setInsetInteractions(false);
            mini._mainMapMoving = true;   // stops the inset from moving the main map
            miniMap.fitBounds(zamLayer.getBounds(), {padding: [6, 6], animate: false});
            mini.options.centerFixed = miniMap.getCenter();
            mini.options.zoomLevelFixed = miniMap.getZoom();

            // ring around very small areas so they are still easy to see
            var fb = L.featureGroup(entry.layers).getBounds();
            var p1 = miniMap.latLngToContainerPoint(fb.getSouthWest());
            var p2 = miniMap.latLngToContainerPoint(fb.getNorthEast());
            if (Math.max(Math.abs(p2.x - p1.x), Math.abs(p2.y - p1.y)) < 12) {
                L.circleMarker(fb.getCenter(), {
                    radius: 8, color: "#ff6f00", weight: 1.5, fill: false, interactive: false
                }).addTo(insetGroup);
            }
        } catch (err) { /* inset is optional; ignore */ }
        setTimeout(layoutControls, 0);
    }

    var DEFAULT_CENTER = __CENTER__;
    var DEFAULT_ZOOM = __ZOOM__;

    var currentStyle = {
        parkFill: "__PARK_FILL__",
        parkLine: "__PARK_LINE__",
        parkOpacity: 0.8,
        ccaFill: "__CCA_FILL__",
        ccaLine: "__CCA_LINE__",
        ccaOpacity: 0.75,
        chiefFill: "__CHIEF_FILL__",
        chiefLine: "__CHIEF_LINE__",
        chiefOpacity: 0.45,
        zbColor: "__BOUNDARY__",
        zbOpacity: 1.0,
        roadsColor: "__ROAD__",
        roadsOpacity: 0.55,
        riversColor: "__RIVER__",
        riversOpacity: 0.55,
        basemapOpacity: 1.0,
        basemapTint: "#ffffff"
    };

    var labelVisibility = {
        pa: true,
        ch: true
    };
    var highContrast = false;

    var groups = [
        {layer: paLayer, kind: "pa"},
        {layer: chLayer, kind: "ch"}
    ];

    var gridLayer = L.featureGroup();
    var gridState = {
        visible: false,
        spacing: 5,
        color: "#666666",
        opacity: 0.55
    };
    var gridFrame = null;

    function fmtLongitude(lon) {
        var value = Math.abs(lon);
        var text = Number.isInteger(value) ? String(value) : value.toFixed(1);
        return text + "\u00B0" + (lon < 0 ? "W" : lon > 0 ? "E" : "");
    }

    function fmtLatitude(lat) {
        var value = Math.abs(lat);
        var text = Number.isInteger(value) ? String(value) : value.toFixed(1);
        return text + "\u00B0" + (lat < 0 ? "S" : lat > 0 ? "N" : "");
    }

    function ensureGridFrame() {
        if (gridFrame) { return gridFrame; }
        gridFrame = {};
        [
            ["top", "grid-frame grid-frame-x grid-top"],
            ["bottom", "grid-frame grid-frame-x grid-bottom"],
            ["left", "grid-frame grid-frame-y grid-left"],
            ["right", "grid-frame grid-frame-y grid-right"]
        ].forEach(function (item) {
            var el = document.createElement("div");
            el.id = "grid-" + item[0];
            el.className = item[1];
            el.style.display = "none";
            document.body.appendChild(el);
            gridFrame[item[0]] = el;
        });
        return gridFrame;
    }

    function updateGridLabels() {
        if (!gridState.visible) { return; }
        var frame = ensureGridFrame();
        var bounds = map.getBounds();
        if (!bounds.isValid()) { return; }
        var step = gridState.spacing;
        var westIndex = Math.floor(bounds.getWest() / step);
        var eastIndex = Math.ceil(bounds.getEast() / step);
        var southIndex = Math.floor(bounds.getSouth() / step);
        var northIndex = Math.ceil(bounds.getNorth() / step);
        var labelEvery = step < 1 ? Math.round(1 / step) : 1;
        var size = map.getSize();
        var margin = frame.top.getBoundingClientRect().height;

        ["top", "bottom", "left", "right"].forEach(function (side) {
            frame[side].innerHTML = "";
            frame[side].style.display = "block";
        });

        for (var lonIndex = westIndex; lonIndex <= eastIndex; lonIndex++) {
            var lon = Number((lonIndex * step).toFixed(6));
            var px = map.latLngToContainerPoint([bounds.getCenter().lat, lon]).x;
            if (lonIndex % labelEvery === 0 && px >= margin && px <= size.x - margin) {
                ["top", "bottom"].forEach(function (side) {
                    var label = document.createElement("span");
                    label.className = "grid-number";
                    label.style.left = px + "px";
                    label.textContent = fmtLongitude(lon);
                    frame[side].appendChild(label);
                });
            }
        }

        for (var latIndex = southIndex; latIndex <= northIndex; latIndex++) {
            var lat = Number((latIndex * step).toFixed(6));
            var py = map.latLngToContainerPoint([lat, bounds.getCenter().lng]).y;
            if (latIndex % labelEvery === 0 && py >= margin && py <= size.y - margin) {
                ["left", "right"].forEach(function (side) {
                    var label = document.createElement("span");
                    label.className = "grid-number";
                    label.style.top = py + "px";
                    label.textContent = fmtLatitude(lat);
                    frame[side].appendChild(label);
                });
            }
        }
    }

    function rebuildGrid() {
        gridLayer.clearLayers();
        if (!gridState.visible) { return; }

        var step = gridState.spacing;
        var bounds = map.getBounds();
        if (!bounds.isValid()) { return; }

        var westIndex = Math.floor(bounds.getWest() / step);
        var eastIndex = Math.ceil(bounds.getEast() / step);
        var southIndex = Math.floor(bounds.getSouth() / step);
        var northIndex = Math.ceil(bounds.getNorth() / step);
        var west = Number((westIndex * step).toFixed(6));
        var east = Number((eastIndex * step).toFixed(6));
        var south = Number((southIndex * step).toFixed(6));
        var north = Number((northIndex * step).toFixed(6));
        var gridOptions = {
            color: gridState.color,
            opacity: gridState.opacity,
            weight: 1,
            dashArray: "4 4",
            interactive: false
        };

        for (var lonIndex = westIndex; lonIndex <= eastIndex; lonIndex++) {
            var lon = Number((lonIndex * step).toFixed(6));
            L.polyline([[south, lon], [north, lon]], gridOptions).addTo(gridLayer);
        }
        for (var latIndex = southIndex; latIndex <= northIndex; latIndex++) {
            var lat = Number((latIndex * step).toFixed(6));
            L.polyline([[lat, west], [lat, east]], gridOptions).addTo(gridLayer);
        }
        updateGridLabels();
    }

    function setGridVisible(visible) {
        gridState.visible = visible;
        if (visible) {
            rebuildGrid();
            if (!map.hasLayer(gridLayer)) { gridLayer.addTo(map); }
            gridLayer.bringToBack();
            var inset = gridFrame.top.getBoundingClientRect().height + 6;
            document.documentElement.style.setProperty("--grid-safe-inset", inset + "px");
            document.documentElement.style.setProperty("--map-edge-gap", inset + "px");
        } else if (map.hasLayer(gridLayer)) {
            map.removeLayer(gridLayer);
            if (gridFrame) {
                ["top", "bottom", "left", "right"].forEach(function (side) {
                    gridFrame[side].style.display = "none";
                });
            }
        }
        if (!visible) {
            document.documentElement.style.removeProperty("--grid-safe-inset");
            document.documentElement.style.removeProperty("--map-edge-gap");
        }
        setTimeout(layoutControls, 0);
    }

    map.on("moveend zoomend resize", function () {
        if (gridState.visible) { rebuildGrid(); }
    });

    var HILITE = {
        color: "#ff6f00",
        weight: 3,
        opacity: 1,
        fillOpacity: 0.9
    };

    var TYPE_COLOURS = {
        "National Park": currentStyle.parkFill,
        "Community Conservation Area": currentStyle.ccaFill,
        "Chiefdom": "__CHIEF_BADGE__"
    };

    function getFeatureStyle(feature, kind, isDimmed) {
        var factor = isDimmed ? 0.35 : 1.0;
        if (kind === "pa") {
            var isPark = feature && feature.properties && feature.properties.DESIG === "National Park";
            if (isPark) {
                return {
                    color: currentStyle.parkLine,
                    fillColor: currentStyle.parkFill,
                    fillOpacity: currentStyle.parkOpacity * factor,
                    opacity: currentStyle.parkOpacity > 0 ? (isDimmed ? 0.4 : 1) : 0,
                    weight: isDimmed ? 0.8 : 1.2
                };
            }
            return {
                color: currentStyle.ccaLine,
                fillColor: currentStyle.ccaFill,
                fillOpacity: currentStyle.ccaOpacity * factor,
                opacity: currentStyle.ccaOpacity > 0 ? (isDimmed ? 0.4 : 1) : 0,
                weight: isDimmed ? 0.8 : 1.2
            };
        }
        return {
            color: currentStyle.chiefLine,
            fillColor: currentStyle.chiefFill,
            fillOpacity: currentStyle.chiefOpacity * factor,
            opacity: currentStyle.chiefOpacity > 0 ? (isDimmed ? 0.4 : 1) : 0,
            weight: isDimmed ? 0.6 : 1
        };
    }

    function applyCustomStyles() {
        paLayer.setStyle(function (feature) {
            return getFeatureStyle(feature, "pa", false);
        });

        chLayer.setStyle(function (feature) {
            return getFeatureStyle(feature, "ch", false);
        });

        zamLayer.setStyle({
            color: currentStyle.zbColor,
            opacity: currentStyle.zbOpacity,
            fillOpacity: 0,
            weight: 2
        });

        roadsLayer.setStyle({
            color: currentStyle.roadsColor,
            opacity: currentStyle.roadsOpacity,
            weight: 1.5
        });

        riversLayer.setStyle({
            color: currentStyle.riversColor,
            opacity: currentStyle.riversOpacity,
            weight: 1.5
        });

        if (gridState.visible) {
            rebuildGrid();
        }

        var mapEl = document.getElementById("__MAP__");
        if (mapEl) {
            mapEl.style.backgroundColor = currentStyle.basemapTint;
        }
        map.eachLayer(function (layer) {
            if (layer instanceof L.TileLayer) {
                layer.setOpacity(currentStyle.basemapOpacity);
            }
        });

        if (activeKey !== null) {
            allLayers.forEach(function (item) {
                if (item.key === activeKey) {
                    item.layer.setStyle(HILITE);
                    item.layer.bringToFront();
                } else {
                    item.layer.setStyle(getFeatureStyle(item.layer.feature, item.kind, true));
                }
            });
        }

        var swPark = document.getElementById("leg-swatch-park");
        if (swPark) {
            swPark.style.background = currentStyle.parkFill;
            swPark.style.opacity = currentStyle.parkOpacity;
        }
        var swCca = document.getElementById("leg-swatch-cca");
        if (swCca) {
            swCca.style.background = currentStyle.ccaFill;
            swCca.style.opacity = currentStyle.ccaOpacity;
        }
        var swChief = document.getElementById("leg-swatch-chief");
        if (swChief) {
            swChief.style.background = currentStyle.chiefFill;
            swChief.style.opacity = Math.min(1, currentStyle.chiefOpacity + 0.15);
        }
        var swZb = document.getElementById("leg-swatch-zb");
        if (swZb) {
            swZb.style.background = currentStyle.zbColor;
            swZb.style.opacity = currentStyle.zbOpacity;
        }
        var swRoads = document.getElementById("leg-swatch-roads");
        if (swRoads) {
            swRoads.style.background = currentStyle.roadsColor;
            swRoads.style.opacity = currentStyle.roadsOpacity;
        }
        var swRivers = document.getElementById("leg-swatch-rivers");
        if (swRivers) {
            swRivers.style.background = currentStyle.riversColor;
            swRivers.style.opacity = currentStyle.riversOpacity;
        }

        TYPE_COLOURS["National Park"] = currentStyle.parkFill;
        TYPE_COLOURS["Community Conservation Area"] = currentStyle.ccaFill;
    }

    function stackLayers() {
        if (map.hasLayer(paLayer)) { paLayer.bringToFront(); }
        if (activeKey !== null && index[activeKey]) {
            index[activeKey].layers.forEach(function (l) { l.bringToFront(); });
        }
        drawnGroup.bringToFront();      // drawings always stay on top
        drawPreview.bringToFront();
    }

    var index = {};
    var searchKeys = [];
    var allLayers = [];
    var activeKey = null;

    var input = document.getElementById("search-input");
    var list = document.getElementById("search-results");
    var clearBtn = document.getElementById("search-clear");
    var titleBanner = document.getElementById("map-selection-title");
    var infoCard = document.getElementById("selection-info-card");
    var legendBox = document.getElementById("map-legend");

    function describe(kind, p) {
        if (kind === "ch") {
            return {name: p.Name, type: "Chiefdom"};
        }
        if (p.DESIG === "National Park" ||
            p.DESIG === "Community Conservation Area") {
            return {name: p.NAME, type: p.DESIG};
        }
        return {name: p.NAME, type: null};
    }

    function formatArea(val) {
        if (val === null || val === undefined || val === "") { return "N/A"; }
        var num = Number(val);
        if (isNaN(num)) { return String(val); }
        var km2 = num / 100;
        return num.toLocaleString(undefined, {maximumFractionDigits: 1}) + " ha (" +
            km2.toLocaleString(undefined, {maximumFractionDigits: 2}) + " km\u00B2)";
    }

    groups.forEach(function (g) {
        g.layer.eachLayer(function (layer) {
            var p = (layer.feature && layer.feature.properties) || {};
            var d = describe(g.kind, p);
            var searchable = d.type && d.name;
            var key = searchable ? d.type + "|" + d.name
                                 : "other|" + L.stamp(layer);

            if (!index[key]) {
                index[key] = {name: d.name, type: d.type, kind: g.kind, props: p, layers: []};
                if (searchable) { searchKeys.push(key); }
            }
            index[key].layers.push(layer);
            allLayers.push({group: g.layer, layer: layer, key: key, kind: g.kind});

            layer.on("mouseover", function () {
                if (drawing.active) { return; }
                if (activeKey !== key) {
                    layer.setStyle({weight: 2.5, color: "#222222"});
                    layer.bringToFront();
                }
            });

            layer.on("mouseout", function () {
                if (activeKey === null) {
                    layer.setStyle(getFeatureStyle(layer.feature, g.kind, false));
                } else if (activeKey !== key) {
                    layer.setStyle(getFeatureStyle(layer.feature, g.kind, true));
                }
                stackLayers();
            });

            layer.on("click", function (e) {
                if (drawing.active) { return; }   // let the click reach the map so it adds a point
                L.DomEvent.stopPropagation(e);
                select(key, false);
            });
        });
    });

    // =====================================================================
    // LIVE WEATHER for the selected area (Open-Meteo, free, no API key)
    // =====================================================================
    var wxCache = {};
    var wxToken = 0;
    var WX_TTL = 10 * 60 * 1000;      // reuse a result for 10 minutes

    function wxDescribe(code) {
        if (code === 0) { return "Clear sky"; }
        if (code === 1) { return "Mainly clear"; }
        if (code === 2) { return "Partly cloudy"; }
        if (code === 3) { return "Overcast"; }
        if (code === 45 || code === 48) { return "Fog"; }
        if (code >= 51 && code <= 57) { return "Drizzle"; }
        if (code >= 61 && code <= 67) { return "Rain"; }
        if (code >= 80 && code <= 82) { return "Rain showers"; }
        if (code === 95) { return "Thunderstorm"; }
        if (code === 96 || code === 99) { return "Thunderstorm with hail"; }
        return "";
    }

    function wxNum(v, digits) {
        return (typeof v === "number" && isFinite(v)) ? v.toFixed(digits) : "n/a";
    }

    function wxRender(box, cur) {
        var cond = wxDescribe(cur.weather_code);
        var when = (cur.time && cur.time.length >= 16) ? cur.time.slice(11, 16) : "";
        box.innerHTML =
            '<div class="wx-title">Current weather</div>' +
            (cond ? '<div class="wx-cond">' + cond + '</div>' : '') +
            '<div class="wx-grid">' +
            '<div class="wx-stat"><span>Temperature</span><b>' + wxNum(cur.temperature_2m, 1) + ' \u00B0C</b></div>' +
            '<div class="wx-stat"><span>Precipitation</span><b>' + wxNum(cur.precipitation, 1) + ' mm</b></div>' +
            '<div class="wx-stat"><span>Wind speed</span><b>' + wxNum(cur.wind_speed_10m, 1) + ' km/h</b></div>' +
            '<div class="wx-stat"><span>Humidity</span><b>' + wxNum(cur.relative_humidity_2m, 0) + ' %</b></div>' +
            '</div>' +
            '<div class="wx-note">' + (when ? 'Updated ' + when + ' local time. ' : '') +
            'Weather data by <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo.com</a> (CC BY 4.0).</div>';
    }

    function loadWeather(entry) {
        var box = document.getElementById("wx-box");
        if (!box || !entry || !entry.layers || !entry.layers.length) { return; }
        var c;
        try { c = L.featureGroup(entry.layers).getBounds().getCenter(); } catch (err) { return; }
        var lat = Math.round(c.lat * 1000) / 1000;
        var lon = Math.round(c.lng * 1000) / 1000;
        var key = lat + "," + lon;
        var token = ++wxToken;

        var hit = wxCache[key];
        if (hit && (Date.now() - hit.t) < WX_TTL) { wxRender(box, hit.d); return; }

        box.innerHTML = '<div class="wx-loading">Loading current weather...</div>';
        if (typeof fetch !== "function") {
            box.innerHTML = '<div class="wx-error">Weather unavailable in this browser.</div>';
            return;
        }
        var url = "https://api.open-meteo.com/v1/forecast?latitude=" + lat + "&longitude=" + lon +
            "&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code" +
            "&temperature_unit=celsius&wind_speed_unit=kmh&precipitation_unit=mm&timezone=auto";
        fetch(url).then(function (r) {
            if (!r.ok) { throw new Error("HTTP " + r.status); }
            return r.json();
        }).then(function (j) {
            if (!j || !j.current) { throw new Error("no data"); }
            wxCache[key] = {t: Date.now(), d: j.current};
            if (token !== wxToken) { return; }          // a different area was selected meanwhile
            var now = document.getElementById("wx-box");
            if (now) { wxRender(now, j.current); }
        }).catch(function () {
            if (token !== wxToken) { return; }
            var now = document.getElementById("wx-box");
            if (now) { now.innerHTML = '<div class="wx-error">Weather unavailable right now (check your internet connection).</div>'; }
        });
    }

    function updateTitleAndCard(entry) {
        if (!titleBanner || !infoCard) { return; }

        if (entry && entry.name) {
            function escapeHtml(value) {
                var div = document.createElement("div");
                div.textContent = value == null ? "N/A" : String(value);
                return div.innerHTML;
            }

            var label = entry.type === "Chiefdom"
                ? entry.name + " Chiefdom"
                : entry.name + (entry.type ? " (" + entry.type + ")" : "");
            titleBanner.textContent = label;
            titleBanner.style.display = "block";

            var p = entry.props || {};
            var badgeColor = TYPE_COLOURS[entry.type] || "#555";
            var rows = "";

            if (entry.kind === "ch") {
                rows += "<div><b>Boundary Type:</b> Customary Chiefdom</div>";
                rows += "<div><b>COMACO:</b> Operating area</div>";
                rows += "<div><b>Project Area:</b> " + escapeHtml(p.Project_Ar) + "</div>";
                rows += "<div><b>Ethnicity:</b> " + escapeHtml(p.Ethnicity) + "</div>";
                rows += "<div><b>Language Group:</b> " + escapeHtml(p.LanguageGr) + "</div>";
                rows += "<div><b>Total Area:</b> " + escapeHtml(formatArea(p.AreaHA)) + "</div>";
            } else {
                rows += "<div><b>Designation:</b> " + escapeHtml(p.DESIG) + "</div>";
                if (p.DESIG === "National Park") {
                    rows += "<div><b>Governance:</b> State protected area</div>";
                } else if (p.DESIG === "Community Conservation Area") {
                    rows += "<div><b>Governance:</b> Community conservation area</div>";
                }
                rows += "<div><b>Status:</b> " + escapeHtml(p.STATUS) + "</div>";
                rows += "<div><b>Total Area:</b> " + escapeHtml(formatArea(p.Area_Ha)) + "</div>";
            }

            infoCard.innerHTML =
                '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">' +
                '<span style="font-weight:bold;font-size:clamp(13px, calc(11px + 0.28vw), 16px);color:#222;">' + escapeHtml(entry.name) + '</span>' +
                '<span style="font-size:clamp(10px, calc(9px + 0.16vw), 12px);color:white;background:' + badgeColor + ';padding:2px 6px;border-radius:3px;margin-left:8px;">' + escapeHtml(entry.type || "Protected Area") + '</span>' +
                '</div>' +
                '<div style="font-size:clamp(11px, calc(10px + 0.22vw), 14px);line-height:1.5;color:#333;">' + rows + '</div>' +
                '<div id="wx-box" class="wx-box"></div>';
            infoCard.style.display = "block";
            loadWeather(entry);
            if (typeof syncLegend === "function") { syncLegend(); }
        } else {
            wxToken++;
            titleBanner.textContent = "";
            titleBanner.style.display = "none";
            infoCard.innerHTML = "";
            infoCard.style.display = "none";
            if (typeof syncLegend === "function") { syncLegend(); }
        }
    }

    function select(key, zoom) {
        var entry = index[key];
        if (!entry) { return; }
        activeKey = key;

        applyCustomStyles();

        if (entry.name) {
            input.value = entry.name;
        }
        updateTitleAndCard(entry);
        updateInset(entry);
        list.style.display = "none";

        if (zoom) {
            var bounds = L.featureGroup(entry.layers).getBounds();
            map.fitBounds(bounds, {padding: [40, 40], maxZoom: 11});
        }
    }

    function reset() {
        activeKey = null;
        applyCustomStyles();
        input.value = "";
        updateTitleAndCard(null);
        map.closePopup();
        clearInset();
        list.style.display = "none";
        stackLayers();
    }

    function showMatches(text) {
        var q = text.trim().toLowerCase();
        list.innerHTML = "";
        if (!q) { list.style.display = "none"; return []; }

        var matches = searchKeys.filter(function (k) {
            return index[k].name.toLowerCase().indexOf(q) !== -1;
        }).sort(function (a, b) {
            return index[a].name.localeCompare(index[b].name);
        }).slice(0, 12);

        if (!matches.length) {
            var none = document.createElement("div");
            none.textContent = "No matches";
            none.style.cssText = "padding:8px 10px;color:#777;font-size:13px;";
            list.appendChild(none);
        }

        matches.forEach(function (k) {
            var row = document.createElement("div");
            row.style.cssText = "padding:7px 10px;cursor:pointer;" +
                "font-size:14px;border-bottom:1px solid #eee;";

            var name = document.createElement("span");
            name.textContent = index[k].name;

            var tag = document.createElement("span");
            tag.textContent = index[k].type;
            tag.style.cssText = "float:right;font-size:11px;color:white;" +
                "padding:1px 6px;border-radius:3px;margin-left:8px;" +
                "background:" + TYPE_COLOURS[index[k].type] + ";";

            row.appendChild(name);
            row.appendChild(tag);

            row.addEventListener("mouseenter", function () {
                row.style.background = "#f2f2f2";
            });
            row.addEventListener("mouseleave", function () {
                row.style.background = "white";
            });
            row.addEventListener("mousedown", function (e) {
                e.preventDefault();
                select(k, true);
            });
            list.appendChild(row);
        });

        list.style.display = "block";
        return matches;
    }

    input.addEventListener("input", function () {
        showMatches(input.value);
    });

    input.addEventListener("keydown", function (e) {
        if (e.key === "Enter") {
            var matches = showMatches(input.value);
            if (matches.length) { select(matches[0], true); }
        } else if (e.key === "Escape") {
            reset();
        }
    });

    input.addEventListener("blur", function () {
        setTimeout(function () { list.style.display = "none"; }, 150);
    });

    clearBtn.addEventListener("click", reset);
    map.on("click", function () { if (!drawing.active) { reset(); } });

    stackLayers();
    map.on("overlayadd", stackLayers);
    map.on("baselayerchange", applyCustomStyles);

    // MAP LABELS (zoom dependent, respect layer toggles AND label toggles)
    var LABEL_MIN_ZOOM = {
        "National Park": 6,
        "Community Conservation Area": 8,
        "Chiefdom": 9
    };
    var LABEL_CLASS = {
        "National Park": "lbl-pa",
        "Community Conservation Area": "lbl-cca",
        "Chiefdom": "lbl-ch"
    };
    var labelEntries = [];
    searchKeys.forEach(function (k) {
        var e = index[k];
        if (!e || !e.name || !LABEL_MIN_ZOOM[e.type]) { return; }
        var center;
        try { center = L.featureGroup(e.layers).getBounds().getCenter(); } catch (err) { return; }
        var span = document.createElement("span");
        span.textContent = e.name;
        var marker = L.marker(center, {
            interactive: false,
            keyboard: false,
            icon: L.divIcon({
                className: "map-label " + LABEL_CLASS[e.type],
                html: span,
                iconSize: [0, 0]
            })
        });
        labelEntries.push({marker: marker, type: e.type, kind: e.kind});
    });

    function updateLabels() {
        var z = map.getZoom();
        labelEntries.forEach(function (item) {
            var layerOn = item.kind === "ch" ? map.hasLayer(chLayer) : map.hasLayer(paLayer);
            var labelToggleOn = item.kind === "ch" ? labelVisibility.ch : labelVisibility.pa;
            var show = layerOn && labelToggleOn && z >= LABEL_MIN_ZOOM[item.type];
            if (show && !map.hasLayer(item.marker)) { item.marker.addTo(map); }
            if (!show && map.hasLayer(item.marker)) { map.removeLayer(item.marker); }
        });
    }
    map.on("zoomend overlayadd overlayremove", updateLabels);
    updateLabels();

    // COLLAPSIBLE LAYER PANEL
    (function () {
        var lc = document.querySelector(".leaflet-control-layers");
        if (!lc) { return; }
        var lst = lc.querySelector(".leaflet-control-layers-list");
        if (!lst) { return; }
        var head = document.createElement("div");
        head.className = "layers-toggle-head";
        var open = window.innerWidth >= 700;
        function paint() {
            head.textContent = (open ? "▾ " : "▸ ") + "Layers";
            lst.style.display = open ? "block" : "none";
            setTimeout(layoutControls, 0);
        }
        head.addEventListener("click", function (ev) {
            ev.stopPropagation();
            open = !open;
            paint();
        });
        lc.insertBefore(head, lc.firstChild);
        paint();
    })();

    // STYLE & LABELS PANEL INTERACTIONS
    (function () {
        var sp = document.getElementById("style-panel");
        var head = document.getElementById("style-panel-head");
        var body = document.getElementById("style-panel-body");
        if (!sp || !head || !body) { return; }

        L.DomEvent.disableClickPropagation(sp);
        L.DomEvent.disableScrollPropagation(sp);

        var open = false;
        head.addEventListener("click", function () {
            open = !open;
            head.textContent = (open ? "▾ " : "▸ ") + "Style & Labels";
            head.setAttribute("aria-expanded", open ? "true" : "false");
            body.style.display = open ? "block" : "none";
            setTimeout(layoutControls, 0);
        });

        var chkPa = document.getElementById("toggle-lbl-pa");
        var chkCh = document.getElementById("toggle-lbl-ch");
        if (chkPa) {
            chkPa.addEventListener("change", function () {
                labelVisibility.pa = chkPa.checked;
                updateLabels();
            });
        }
        if (chkCh) {
            chkCh.addEventListener("change", function () {
                labelVisibility.ch = chkCh.checked;
                updateLabels();
            });
        }

        function bindStyle(colorId, opacityId, colorKey, opacityKey) {
            var cEl = document.getElementById(colorId);
            var oEl = document.getElementById(opacityId);
            if (cEl && colorKey) {
                cEl.addEventListener("input", function () {
                    currentStyle[colorKey] = cEl.value;
                    applyCustomStyles();
                });
            }
            if (oEl && opacityKey) {
                oEl.addEventListener("input", function () {
                    currentStyle[opacityKey] = parseFloat(oEl.value);
                    applyCustomStyles();
                });
            }
        }

        bindStyle("color-basemap", "opacity-basemap", "basemapTint", "basemapOpacity");
        bindStyle("color-park", "opacity-park", "parkFill", "parkOpacity");
        bindStyle("color-cca", "opacity-cca", "ccaFill", "ccaOpacity");
        bindStyle("color-chief", "opacity-chief", "chiefFill", "chiefOpacity");
        bindStyle("color-zb", "opacity-zb", "zbColor", "zbOpacity");
        bindStyle("color-roads", "opacity-roads", "roadsColor", "roadsOpacity");
        bindStyle("color-rivers", "opacity-rivers", "riversColor", "riversOpacity");

        var chkGrid = document.getElementById("toggle-grid");
        var gridSpacing = document.getElementById("grid-spacing");
        var gridColour = document.getElementById("color-grid");
        var gridOpacity = document.getElementById("opacity-grid");

        if (chkGrid) {
            chkGrid.addEventListener("change", function () {
                setGridVisible(chkGrid.checked);
            });
        }
        if (gridSpacing) {
            gridSpacing.addEventListener("change", function () {
                gridState.spacing = parseFloat(gridSpacing.value);
                rebuildGrid();
            });
        }
        if (gridColour) {
            gridColour.addEventListener("input", function () {
                gridState.color = gridColour.value;
                rebuildGrid();
            });
        }
        if (gridOpacity) {
            gridOpacity.addEventListener("input", function () {
                gridState.opacity = parseFloat(gridOpacity.value);
                rebuildGrid();
            });
        }


        // High-contrast mode
        var hcChk = document.getElementById("toggle-high-contrast");
        if (hcChk) {
            hcChk.addEventListener("change", function () {
                highContrast = hcChk.checked;
                document.documentElement.classList.toggle("comaco-high-contrast", highContrast);
                if (highContrast) {
                    currentStyle.parkFill = "#004d00";
                    currentStyle.parkLine = "#000000";
                    currentStyle.parkOpacity = 0.95;
                    currentStyle.ccaFill = "#006666";
                    currentStyle.ccaLine = "#003333";
                    currentStyle.ccaOpacity = 0.9;
                    currentStyle.chiefFill = "#8B5A00";
                    currentStyle.chiefLine = "#000000";
                    currentStyle.chiefOpacity = 0.75;
                    currentStyle.zbColor = "#000000";
                    currentStyle.zbOpacity = 1;
                    currentStyle.roadsColor = "#990000";
                    currentStyle.riversColor = "#003399";
                } else {
                    currentStyle.parkFill = "__PARK_FILL__";
                    currentStyle.parkLine = "__PARK_LINE__";
                    currentStyle.parkOpacity = 0.8;
                    currentStyle.ccaFill = "__CCA_FILL__";
                    currentStyle.ccaLine = "__CCA_LINE__";
                    currentStyle.ccaOpacity = 0.75;
                    currentStyle.chiefFill = "__CHIEF_FILL__";
                    currentStyle.chiefLine = "__CHIEF_LINE__";
                    currentStyle.chiefOpacity = 0.45;
                    currentStyle.zbColor = "__BOUNDARY__";
                    currentStyle.zbOpacity = 1.0;
                    currentStyle.roadsColor = "__ROAD__";
                    currentStyle.riversColor = "__RIVER__";
                }
                applyCustomStyles();
            });
        }

        // Keyboard support for panel headers
        head.setAttribute("role", "button");
        head.setAttribute("tabindex", "0");
        head.setAttribute("aria-expanded", "false");
        head.addEventListener("keydown", function (e) {
            if (e.key === "Enter" || e.key === " ") { e.preventDefault(); head.click(); }
        });

        var rstBtn = document.getElementById("style-reset-btn");
        if (rstBtn) {
            rstBtn.addEventListener("click", function () {
                currentStyle.parkFill = "__PARK_FILL__";
                currentStyle.parkOpacity = 0.8;
                currentStyle.ccaFill = "__CCA_FILL__";
                currentStyle.ccaOpacity = 0.75;
                currentStyle.chiefFill = "__CHIEF_FILL__";
                currentStyle.chiefOpacity = 0.45;
                currentStyle.zbColor = "__BOUNDARY__";
                currentStyle.zbOpacity = 1.0;
                currentStyle.roadsColor = "__ROAD__";
                currentStyle.roadsOpacity = 0.55;
                currentStyle.riversColor = "__RIVER__";
                currentStyle.riversOpacity = 0.55;
                currentStyle.basemapOpacity = 1.0;
                currentStyle.basemapTint = "#ffffff";

                document.getElementById("color-basemap").value = "#ffffff";
                document.getElementById("opacity-basemap").value = "1";
                document.getElementById("color-park").value = "__PARK_FILL__";
                document.getElementById("opacity-park").value = "0.8";
                document.getElementById("color-cca").value = "__CCA_FILL__";
                document.getElementById("opacity-cca").value = "0.75";
                document.getElementById("color-chief").value = "__CHIEF_FILL__";
                document.getElementById("opacity-chief").value = "0.45";
                document.getElementById("color-zb").value = "__BOUNDARY__";
                document.getElementById("opacity-zb").value = "1";
                document.getElementById("color-roads").value = "__ROAD__";
                document.getElementById("opacity-roads").value = "0.55";
                document.getElementById("color-rivers").value = "__RIVER__";
                document.getElementById("opacity-rivers").value = "0.55";
                document.getElementById("toggle-grid").checked = false;
                document.getElementById("grid-spacing").value = "5";
                document.getElementById("color-grid").value = "#666666";
                document.getElementById("opacity-grid").value = "0.55";
                gridState.visible = false;
                gridState.spacing = 5;
                gridState.color = "#666666";
                gridState.opacity = 0.55;
                setGridVisible(false);

                var hc = document.getElementById("toggle-high-contrast");
                if (hc) { hc.checked = false; }
                highContrast = false;
                document.documentElement.classList.remove("comaco-high-contrast");

                applyCustomStyles();
            });
        }
    })();

    // HOME VIEW
    function homeView() {
        if (window.innerWidth < 700) {
            map.fitBounds(zamLayer.getBounds(), {padding: [12, 12]});
        } else {
            map.setView(DEFAULT_CENTER, DEFAULT_ZOOM);
        }
    }
    homeView();

    // Mark mobile devices for larger touch targets
    if (window.matchMedia("(max-width: 700px)").matches) {
        document.body.classList.add("comaco-mobile");
    }

    // Escape closes open panels / cancels drawing
    document.addEventListener("keydown", function (e) {
        if (e.key !== "Escape") { return; }
        if (drawing.active) { endDrawingMode(); return; }
        var styleBody = document.getElementById("style-panel-body");
        var drawBody = document.getElementById("draw-panel-body");
        if (styleBody && styleBody.style.display === "block") {
            document.getElementById("style-panel-head").click();
        }
        if (drawBody && drawBody.style.display === "block") {
            document.getElementById("draw-panel-head").click();
        }
    });

    // COLLAPSIBLE LEGEND
    (function () {
        var lg = document.getElementById("map-legend");
        var head = lg && lg.querySelector(".legend-head");
        if (!lg || !head) { return; }
        function paint(collapsed) {
            lg.classList.toggle("legend-collapsed", collapsed);
            head.textContent = (collapsed ? "▸ " : "▾ ") + "Legend";
        }
        head.addEventListener("click", function (ev) {
            ev.stopPropagation();
            paint(!lg.classList.contains("legend-collapsed"));
        });
        paint(window.innerWidth < 700);
    })();

    // RESET VIEW (HOME) BUTTON
    var resetViewBtn = document.getElementById("reset-view-btn");
    if (resetViewBtn) {
        resetViewBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            reset();
            homeView();
        });
    }

    // POSITION LEFT & TOP-RIGHT CONTROLS CLEANLY
    function layoutControls() {
        var northArrow = document.getElementById("north-arrow");
        var zoomCtrl = document.querySelector(".leaflet-control-zoom");
        var miniMapCtrl = document.querySelector(".leaflet-control-minimap");
        var layerCtrl = document.querySelector(".leaflet-control-layers");
        var stylePanel = document.getElementById("style-panel");
        var drawPanel = document.getElementById("draw-panel");
        var exportBtn = document.getElementById("export-map-btn");
        var frameMargin = gridState.visible && gridFrame
            ? gridFrame.top.getBoundingClientRect().height
            : 0;
        var edgeGap = frameMargin ? frameMargin + 6 : 10;

        // Top-Right Stack: North Arrow -> Zoom (+/-)
        var rightTop = edgeGap;
        if (northArrow) {
            northArrow.style.top = rightTop + "px";
            northArrow.style.right = edgeGap + "px";
            rightTop = northArrow.getBoundingClientRect().bottom + 8;
        }
        if (zoomCtrl) {
            zoomCtrl.style.position = "fixed";
            zoomCtrl.style.top = rightTop + "px";
            zoomCtrl.style.right = edgeGap + "px";
            zoomCtrl.style.left = "auto";
            zoomCtrl.style.margin = "0";
        }

        // Top-Left Stack: MiniMap -> Home (Reset) -> Layers -> Style & Labels -> Export PNG
        var leftTop = edgeGap;
        if (miniMapCtrl) {
            miniMapCtrl.style.position = "fixed";
            miniMapCtrl.style.top = leftTop + "px";
            miniMapCtrl.style.left = edgeGap + "px";
            miniMapCtrl.style.bottom = "auto";
            miniMapCtrl.style.right = "auto";
            miniMapCtrl.style.margin = "0";
            leftTop = miniMapCtrl.getBoundingClientRect().bottom + 8;
        }
        if (resetViewBtn) {
            resetViewBtn.style.top = leftTop + "px";
            resetViewBtn.style.left = edgeGap + "px";
            leftTop = resetViewBtn.getBoundingClientRect().bottom + 8;
        }
        if (layerCtrl) {
            layerCtrl.style.position = "fixed";
            layerCtrl.style.top = leftTop + "px";
            layerCtrl.style.left = edgeGap + "px";
            layerCtrl.style.margin = "0";
            leftTop = layerCtrl.getBoundingClientRect().bottom + 8;
        }
        if (stylePanel) {
            stylePanel.style.top = leftTop + "px";
            stylePanel.style.left = edgeGap + "px";
            leftTop = stylePanel.getBoundingClientRect().bottom + 8;
        }
        if (drawPanel) {
            drawPanel.style.top = leftTop + "px";
            drawPanel.style.left = edgeGap + "px";
            leftTop = drawPanel.getBoundingClientRect().bottom + 8;
        }
        if (exportBtn) {
            exportBtn.style.top = leftTop + "px";
            exportBtn.style.left = edgeGap + "px";
        }
    }

    setTimeout(layoutControls, 150);
    window.addEventListener("resize", layoutControls);

    // DYNAMIC LEGEND SYNC
    function syncLegend() {
        var zbOn = map.hasLayer(zamLayer);
        var paOn = map.hasLayer(paLayer);
        var chOn = map.hasLayer(chLayer);
        var roadsOn = map.hasLayer(roadsLayer);
        var riversOn = map.hasLayer(riversLayer);

        document.querySelectorAll(".legend-zb").forEach(function (el) {
            el.style.display = zbOn ? "block" : "none";
        });
        document.querySelectorAll(".legend-pa").forEach(function (el) {
            el.style.display = paOn ? "block" : "none";
        });
        document.querySelectorAll(".legend-ch").forEach(function (el) {
            el.style.display = chOn ? "block" : "none";
        });
        document.querySelectorAll(".legend-roads").forEach(function (el) {
            el.style.display = roadsOn ? "block" : "none";
        });
        document.querySelectorAll(".legend-rivers").forEach(function (el) {
            el.style.display = riversOn ? "block" : "none";
        });

        if (legendBox) {
            var legendHasLayers = zbOn || paOn || chOn || roadsOn || riversOn;
            var selectedCardOpen = window.innerWidth < 700 &&
                titleBanner && titleBanner.style.display === "block";
            legendBox.style.display = legendHasLayers && !selectedCardOpen ? "block" : "none";
        }
        setTimeout(layoutControls, 50);
    }

    map.on("overlayadd overlayremove baselayerchange", syncLegend);
    syncLegend();

    // EXPORT PNG BUTTON (hides interactive controls including Style & Labels)
    var exportBtn = document.getElementById("export-map-btn");
    if (exportBtn) {
        exportBtn.addEventListener("click", function () {
            syncLegend();

            var searchBox = document.getElementById("search-container");
            var layerCtrl = document.querySelector(".leaflet-control-layers");
            var zoomCtrl = document.querySelector(".leaflet-control-zoom");
            var miniMapCtrl = document.querySelector(".leaflet-control-minimap");
            var stylePanel = document.getElementById("style-panel");
            var drawPanelEl = document.getElementById("draw-panel");
            var drawHudEl = document.getElementById("draw-hud");

            var legendWasCollapsed = legendBox && legendBox.classList.contains("legend-collapsed");
            if (legendBox) { legendBox.classList.remove("legend-collapsed"); }
            var staticTitle = document.getElementById("map-static-title");
            var selectionShown = titleBanner && titleBanner.style.display === "block";
            if (staticTitle && !selectionShown) {
                staticTitle.textContent = "__EXPORT_TITLE__  |  " +
                    new Date().toLocaleDateString("en-GB", {day: "numeric", month: "long", year: "numeric"});
                staticTitle.style.display = "block";
            }

            exportBtn.style.display = "none";
            if (resetViewBtn) { resetViewBtn.style.display = "none"; }
            if (searchBox) { searchBox.style.display = "none"; }
            if (layerCtrl) { layerCtrl.style.display = "none"; }
            if (zoomCtrl) { zoomCtrl.style.display = "none"; }
            var miniToggle = miniMapCtrl && miniMapCtrl.querySelector(".leaflet-control-minimap-toggle-display");
            if (miniMapCtrl && activeKey === null) { miniMapCtrl.style.display = "none"; }
            if (miniToggle) { miniToggle.style.display = "none"; }
            if (stylePanel) { stylePanel.style.display = "none"; }
            if (drawPanelEl) { drawPanelEl.style.display = "none"; }
            if (drawHudEl) { drawHudEl.style.display = "none"; }

            function restoreUI() {
                if (staticTitle) { staticTitle.style.display = "none"; }
                if (legendBox && legendWasCollapsed) { legendBox.classList.add("legend-collapsed"); }
                exportBtn.style.display = "block";
                if (resetViewBtn) { resetViewBtn.style.display = "block"; }
                if (searchBox) { searchBox.style.display = "block"; }
                if (layerCtrl) { layerCtrl.style.display = "block"; }
                if (zoomCtrl) { zoomCtrl.style.display = "block"; }
                if (miniMapCtrl) { miniMapCtrl.style.display = "block"; }
                if (miniToggle) { miniToggle.style.display = ""; }
                if (stylePanel) { stylePanel.style.display = "block"; }
                if (drawPanelEl) { drawPanelEl.style.display = "block"; }
                if (drawHudEl) { drawHudEl.style.display = drawing.active ? "flex" : "none"; }
                layoutControls();
            }

            if (typeof html2canvas !== "function") {
                restoreUI();
                window.print();
                return;
            }

            html2canvas(document.body, { useCORS: true, allowTaint: true }).then(function (canvas) {
                var link = document.createElement("a");
                var titleText = titleBanner && titleBanner.textContent.trim();
                var safeName = titleText
                    ? titleText.toLowerCase().replace(/[^a-z0-9]+/g, "_") + "_map.png"
                    : "comaco_map_export.png";
                link.download = safeName;
                link.href = canvas.toDataURL("image/png");
                link.click();
                restoreUI();
            }).catch(function () {
                restoreUI();
                window.print();
            });
        });
    }
})();'''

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
