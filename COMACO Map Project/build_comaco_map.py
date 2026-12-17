#!/usr/bin/env python3
"""
COMACO Map builder
==================
Builds a single web page (index.html) showing Zambia's COMACO chiefdoms,
protected areas, roads and rivers, with search, labels, legend, PNG export
and a phone-friendly layout.

How to use (VS Code):
    1. pip install -r requirements.txt
    2. Open this folder in VS Code and press the "Run Python File" button
       (or in the terminal:  python build_comaco_map.py)
    3. Open the new index.html in your browser, or upload it to GitHub.

Data lives in the "data" folder (see DATA_FILES below). Each layer can be a
.geojson file or a shapefile (.shp, needs: pip install geopandas).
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
PAGE_TITLE = "COMACO Map | Chiefdoms and Protected Areas, Zambia"   # browser tab
EXPORT_TITLE = "COMACO Chiefdoms and Protected Areas, Zambia"       # title on exported PNG
SOURCES = "COMACO, DNPW Zambia, OpenStreetMap"                      # footer text

MAP_CENTER = [-13.1339, 27.8493]
MAP_ZOOM = 6                      # opening zoom on computers (phones auto-fit Zambia)

# Colours
PARK_FILL, PARK_LINE = "#0B6E04", "#06400A"        # National Parks
CCA_FILL, CCA_LINE = "#1E9C8A", "#0F5F54"          # Community Conservation Areas
CHIEF_FILL, CHIEF_LINE = "#C99A3E", "#5C4016"      # COMACO chiefdoms
CHIEF_BADGE = "#A8782A"                            # chiefdom tag colour in search results
ROAD_COLOUR, RIVER_COLOUR, BOUNDARY_COLOUR = "#D95F02", "#1F78B4", "#404040"

# Show these layers when the page opens? (users can still tick them on the map)
SHOW_ROADS = False
SHOW_RIVERS = False

# Data file names (without extension) inside the "data" folder
DATA_FILES = {
    "zambia": "zambia_boundary",
    "protected": "protected_areas",
    "chiefdoms": "chiefdoms",
    "roads": "roads",
    "rivers": "rivers",
}

# =====================================================================
# 2. PAGE PARTS (CSS, HTML controls, JavaScript). Placeholders like
#    __MAP__ and __PARK_FILL__ are filled in by build() below.
#    Edit with care: this is the interactive part of the map.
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
.map-label.lbl-pa span { font-size: 12px; color: #0A4A06; }
.map-label.lbl-cca span { font-size: 11px; color: __CCA_LINE__; }
.map-label.lbl-ch span { font-size: 10.5px; color: __CHIEF_LINE__; font-weight: 600; }
.layers-toggle-head {
    cursor: pointer; font: bold 13px Arial, sans-serif; padding: 6px 10px;
    border-bottom: 1px solid #ddd; user-select: none; background: #fff;
}
</style>

<style>
/* Use the real visible height on phones (address bar aware) */
@supports (height: 100dvh) {
    #__MAP__ { height: 100dvh !important; }
}
.legend-head { cursor: pointer; user-select: none; }
#map-legend.legend-collapsed > div, #map-legend.legend-collapsed br { display: none !important; }

/* PHONES AND SMALL TABLETS */
@media (max-width: 700px) {
    #search-container {
        left: 54px !important; right: 56px !important;
        width: auto !important; transform: none !important; top: 10px !important;
    }
    #search-input { font-size: 16px !important; padding: 9px 8px !important; }
    #search-results { max-height: 40vh !important; }
    #search-results > div { padding: 11px 10px !important; }

    #north-arrow {
        width: 34px !important; height: 46px !important; font-size: 13px !important;
        padding-top: 4px !important; top: 10px !important; right: 10px !important;
    }
    #map-selection-title {
        top: 56px !important; left: 54px !important; right: 10px !important;
        transform: none !important; white-space: normal !important;
        font-size: 14px !important; padding: 5px 10px !important; text-align: center;
    }
    #selection-info-card {
        left: 10px !important; right: 10px !important; width: auto !important;
        bottom: 72px !important; max-height: 34vh; overflow-y: auto;
    }
    #map-legend {
        right: 10px !important; bottom: 40px !important;
        font-size: 12px !important; padding: 6px 9px !important; max-width: 60vw;
    }
    #map-metadata-footer {
        white-space: normal !important; font-size: 9px !important; text-align: center;
        width: calc(100vw - 20px); bottom: 4px !important; padding: 2px 6px !important;
    }
    .leaflet-bottom { bottom: 30px; }
    .leaflet-touch .leaflet-bar a { width: 36px; height: 36px; line-height: 36px; }
    #reset-view-btn { width: 38px !important; height: 36px !important; }
    #export-map-btn { padding: 8px 10px !important; font-size: 12px !important; }
    .layers-toggle-head { padding: 9px 12px; font-size: 14px; }
    .leaflet-control-layers-list label { padding: 3px 0; font-size: 14px; }
}

/* LANDSCAPE PHONES (very short screens) */
@media (max-height: 500px) {
    #map-metadata-footer { display: none !important; }
    #selection-info-card { max-height: 40vh; bottom: 12px !important; }
    #map-legend { bottom: 12px !important; }
}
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
<div id="north-arrow" style="
position: fixed;
top: 12px;
right: 12px;
width: 42px;
height: 60px;
z-index: 9999;
background-color: white;
border: 2px solid rgba(0,0,0,0.3);
border-radius: 4px;
text-align: center;
font-family: Arial, sans-serif;
font-weight: bold;
font-size: 17px;
line-height: 1.2;
padding-top: 6px;
box-shadow: 0 1px 4px rgba(0,0,0,0.2);">
N<br>
▲
</div>
    
<div id="map-selection-title" style="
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
    
<div id="selection-info-card" style="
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
<b>Data CRS:</b> WGS 84 (EPSG:4326) &nbsp;|&nbsp; <b>Display:</b> Web Mercator &nbsp;|&nbsp; <b>Sources:</b> __SOURCES__
</div>
    
<style>
.leaflet-control-attribution {
    display: none !important;
}
</style>
<div id="map-legend" style="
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
<span style="
display:inline-block;
width:15px;
height:15px;
background:__PARK_FILL__;
border:1px solid __PARK_LINE__;
box-sizing:border-box;
vertical-align:middle;
margin-right:6px;"></span>
National Park
</div>

<div class="legend-pa" style="margin-bottom:4px;">
<span style="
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
<span style="
display:inline-block;
width:15px;
height:15px;
background:__CHIEF_LEGEND__;
border:1px solid __CHIEF_LINE__;
box-sizing:border-box;
vertical-align:middle;
margin-right:6px;"></span>
COMACO Chiefdoms
</div>

<div class="legend-zb" style="margin-bottom:4px;">
<span style="
display:inline-block;
width:15px;
height:3px;
background:__BOUNDARY__;
vertical-align:middle;
margin-right:6px;"></span>
Zambia boundary
</div>

<div class="legend-roads" style="display:none; margin-bottom:4px;">
<span style="
display:inline-block;
width:15px;
height:3px;
background:__ROAD__;
vertical-align:middle;
margin-right:6px;"></span>
Roads
</div>

<div class="legend-rivers" style="display:none;">
<span style="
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
        placeholder="Search National Park, CCA or Chiefdom..."
        style="
        flex: 1;
        border: none;
        outline: none;
        padding: 8px 10px;
        font-size: 14px;
        border-radius: 4px;">

        <button id="search-clear" title="Clear selection" style="
        border: none;
        background: white;
        cursor: pointer;
        font-size: 16px;
        padding: 0 10px;
        color: #666;">✕</button>
    </div>

    <div id="search-results" style="
    display: none;
    background: white;
    border: 2px solid grey;
    border-top: none;
    max-height: 260px;
    overflow-y: auto;"></div>
</div>
    
<script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"></script>
<button id="reset-view-btn" title="Reset map view to Zambia" style="
position: fixed;
top: 82px;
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
⌂
</button>

<button id="export-map-btn" title="Export current map view as PNG" style="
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
⬇ Export PNG
</button>
    
'''

CUSTOM_JS = r'''(function () {
    var map = __MAP__;
    L.control.scale({metric: true, imperial: false}).addTo(map);
    var zamLayer = __ZAM__;
    var paLayer = __PA__;
    var chLayer = __CH__;
    var roadsLayer = __ROADS__;
    var riversLayer = __RIVERS__;

    var DEFAULT_CENTER = __CENTER__;
    var DEFAULT_ZOOM = __ZOOM__;

    var groups = [
        {layer: paLayer, kind: "pa"},
        {layer: chLayer, kind: "ch"}
    ];

    // Style applied to everything that is NOT selected
    var GREY = {
        fillColor: "#d9d9d9",
        color: "#bdbdbd",
        weight: 0.5,
        opacity: 0.6,
        fillOpacity: 0.25
    };

    // Extra style applied to the selected feature(s)
    var HILITE = {
        color: "#ff6f00",
        weight: 3,
        opacity: 1,
        fillOpacity: 0.9
    };

    var TYPE_COLOURS = {
        "National Park": "__PARK_FILL__",
        "Community Conservation Area": "__CCA_FILL__",
        "Chiefdom": "__CHIEF_BADGE__"
    };

    // Keep protected areas drawn ABOVE chiefdoms so parks are never muddied by the chiefdom tint
    function stackLayers() {
        if (map.hasLayer(paLayer)) { paLayer.bringToFront(); }
    }

    var index = {};        // key -> {name, type, props, layers[]}
    var searchKeys = [];   // keys that appear in the search bar
    var allLayers = [];    // every feature layer, for greying out
    var activeKey = null;  // currently selected key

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
        return num.toLocaleString(undefined, {maximumFractionDigits: 1}) + " ha";
    }

    // Build the search index, hover effect, and click handlers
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
            allLayers.push({group: g.layer, layer: layer, key: key});

            layer.on("mouseover", function () {
                if (activeKey !== key) {
                    layer.setStyle({weight: 2.5, color: "#222222"});
                    layer.bringToFront();
                }
            });

            layer.on("mouseout", function () {
                if (activeKey === null) {
                    g.layer.resetStyle(layer);
                } else if (activeKey !== key) {
                    layer.setStyle(GREY);
                }
                if (g.kind === "ch") { stackLayers(); }
            });

            layer.on("click", function (e) {
                L.DomEvent.stopPropagation(e);   // don't trigger map reset
                select(key, false);
            });
        });
    });

    function updateTitleAndCard(entry) {
        if (!titleBanner || !infoCard) { return; }

        if (entry && entry.name) {
            var label = entry.type === "Chiefdom"
                ? entry.name + " Chiefdom"
                : entry.name + (entry.type ? " (" + entry.type + ")" : "");
            titleBanner.textContent = label;
            titleBanner.style.display = "block";

            var p = entry.props || {};
            var badgeColor = TYPE_COLOURS[entry.type] || "#555";
            var rows = "";

            if (entry.kind === "ch") {
                rows += "<div><b>Project Area:</b> " + (p.Project_Ar || "N/A") + "</div>";
                rows += "<div><b>Ethnicity:</b> " + (p.Ethnicity || "N/A") + "</div>";
                rows += "<div><b>Language Group:</b> " + (p.LanguageGr || "N/A") + "</div>";
                rows += "<div><b>Total Area:</b> " + formatArea(p.AreaHA) + "</div>";
            } else {
                rows += "<div><b>Designation:</b> " + (p.DESIG || "N/A") + "</div>";
                rows += "<div><b>Status:</b> " + (p.STATUS || "N/A") + "</div>";
                rows += "<div><b>Total Area:</b> " + formatArea(p.Area_Ha) + "</div>";
            }

            infoCard.innerHTML =
                '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px;">' +
                '<span style="font-weight:bold;font-size:15px;color:#222;">' + entry.name + '</span>' +
                '<span style="font-size:11px;color:white;background:' + badgeColor + ';padding:2px 6px;border-radius:3px;margin-left:8px;">' + (entry.type || "Protected Area") + '</span>' +
                '</div>' +
                '<div style="font-size:13px;line-height:1.5;color:#333;">' + rows + '</div>';
            infoCard.style.display = "block";
        } else {
            titleBanner.textContent = "";
            titleBanner.style.display = "none";
            infoCard.innerHTML = "";
            infoCard.style.display = "none";
        }
    }

    function select(key, zoom) {
        var entry = index[key];
        if (!entry) { return; }
        activeKey = key;

        allLayers.forEach(function (item) {
            item.group.resetStyle(item.layer);
            if (item.key === key) {
                item.layer.setStyle(HILITE);
                item.layer.bringToFront();
            } else {
                item.layer.setStyle(GREY);
            }
        });

        if (entry.name) {
            input.value = entry.name;
        }
        updateTitleAndCard(entry);
        list.style.display = "none";

        if (zoom) {
            var bounds = L.featureGroup(entry.layers).getBounds();
            map.fitBounds(bounds, {padding: [40, 40], maxZoom: 11});
        }
    }

    function reset() {
        activeKey = null;
        allLayers.forEach(function (item) {
            item.group.resetStyle(item.layer);
        });
        input.value = "";
        updateTitleAndCard(null);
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
    map.on("click", reset);


    // STACKING ORDER: parks above chiefdoms, also after toggling layers back on
    stackLayers();
    map.on("overlayadd", stackLayers);

    // MAP LABELS (zoom dependent, respect layer toggles)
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
            var show = layerOn && z >= LABEL_MIN_ZOOM[item.type];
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
            head.textContent = (open ? "\u25BE " : "\u25B8 ") + "Layers";
            lst.style.display = open ? "block" : "none";
            setTimeout(layoutLeftControls, 0);
        }
        head.addEventListener("click", function (ev) {
            ev.stopPropagation();
            open = !open;
            paint();
        });
        lc.insertBefore(head, lc.firstChild);
        paint();
    })();


    // HOME VIEW: fit the whole country on small screens, keep the original view on big ones
    function homeView() {
        if (window.innerWidth < 700) {
            map.fitBounds(zamLayer.getBounds(), {padding: [12, 12]});
        } else {
            map.setView(DEFAULT_CENTER, DEFAULT_ZOOM);
        }
    }
    homeView();

    // COLLAPSIBLE LEGEND (starts collapsed on phones)
    (function () {
        var lg = document.getElementById("map-legend");
        var head = lg && lg.querySelector(".legend-head");
        if (!lg || !head) { return; }
        function paint(collapsed) {
            lg.classList.toggle("legend-collapsed", collapsed);
            head.textContent = (collapsed ? "\u25B8 " : "\u25BE ") + "Legend";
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

    // POSITION LAYER CONTROL & EXPORT BUTTON CLEANLY ON THE LEFT BELOW ZOOM + RESET
    function layoutLeftControls() {
        var zoomCtrl = document.querySelector(".leaflet-control-zoom");
        var layerCtrl = document.querySelector(".leaflet-control-layers");
        var exportBtn = document.getElementById("export-map-btn");

        if (resetViewBtn && zoomCtrl) {
            var zRect = zoomCtrl.getBoundingClientRect();
            resetViewBtn.style.top = (zRect.bottom + 6) + "px";
        }
        if (layerCtrl && resetViewBtn) {
            var rRect = resetViewBtn.getBoundingClientRect();
            layerCtrl.style.position = "fixed";
            layerCtrl.style.top = (rRect.bottom + 8) + "px";
            layerCtrl.style.left = "10px";
            layerCtrl.style.margin = "0";
        }
        if (exportBtn && layerCtrl) {
            var lRect = layerCtrl.getBoundingClientRect();
            exportBtn.style.top = (lRect.bottom + 8) + "px";
        }
    }

    setTimeout(layoutLeftControls, 150);
    window.addEventListener("resize", layoutLeftControls);

    // DYNAMIC LEGEND SYNC (only show checked layers in the legend)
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
            legendBox.style.display = (zbOn || paOn || chOn || roadsOn || riversOn) ? "block" : "none";
        }
        setTimeout(layoutLeftControls, 50);
    }

    map.on("overlayadd overlayremove baselayerchange", syncLegend);
    syncLegend();

    // EXPORT PNG BUTTON
    var exportBtn = document.getElementById("export-map-btn");
    if (exportBtn) {
        exportBtn.addEventListener("click", function () {
            syncLegend();

            // Temporarily hide interactive UI widgets so the exported map looks like a clean layout
            var searchBox = document.getElementById("search-container");
            var layerCtrl = document.querySelector(".leaflet-control-layers");
            var zoomCtrl = document.querySelector(".leaflet-control-zoom");
            var miniMapCtrl = document.querySelector(".leaflet-control-minimap");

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
            if (miniMapCtrl) { miniMapCtrl.style.display = "none"; }

            function restoreUI() {
                if (staticTitle) { staticTitle.style.display = "none"; }
                if (legendBox && legendWasCollapsed) { legendBox.classList.add("legend-collapsed"); }
                exportBtn.style.display = "block";
                if (resetViewBtn) { resetViewBtn.style.display = "block"; }
                if (searchBox) { searchBox.style.display = "block"; }
                if (layerCtrl) { layerCtrl.style.display = "block"; }
                if (zoomCtrl) { zoomCtrl.style.display = "block"; }
                if (miniMapCtrl) { miniMapCtrl.style.display = "block"; }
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
def load_layer(stem: str) -> dict:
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
    sys.exit(f"Missing data file: put {stem}.geojson (or {stem}.shp) in {DATA_DIR}")


def hex_to_rgba(hex_colour: str, alpha: float) -> str:
    h = hex_colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def build() -> None:
    zambia = load_layer(DATA_FILES["zambia"])
    protected = load_layer(DATA_FILES["protected"])
    chiefdoms = load_layer(DATA_FILES["chiefdoms"])
    roads = load_layer(DATA_FILES["roads"])
    rivers = load_layer(DATA_FILES["rivers"])

    # --- map and basemaps (Light Gray is the default; none need an API key) ---
    m = folium.Map(
        location=MAP_CENTER, zoom_start=MAP_ZOOM, tiles=None,
        prefer_canvas=True, control_scale=False, attributionControl=False,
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

    # --- data layers ---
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
        style_function=lambda f: {"color": CHIEF_LINE, "fillColor": CHIEF_FILL, "fillOpacity": 0.45, "weight": 1},
        tooltip=folium.GeoJsonTooltip(fields=["Name", "Project_Ar"],
                                      aliases=["Chiefdom:", "Project Area:"], sticky=True),
        popup=folium.GeoJsonPopup(fields=["Name", "Project_Ar", "Ethnicity", "LanguageGr", "AreaHA"],
                                  aliases=["Chiefdom:", "Project Area:", "Ethnicity:",
                                           "Language Group:", "Area (Ha):"]),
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

    MiniMap(
        tile_layer=folium.TileLayer(tiles=light_gray_url, attr="Tiles &copy; Esri",
                                    max_zoom=16, min_zoom=0),
        position="bottomleft", width=140, height=140,
        collapsed_width=25, collapsed_height=25, zoom_level_offset=-4,
        center_fixed=False, zoom_animation=False, toggle_display=True,
        auto_toggle_display=False, minimized=False,
    ).add_to(m)

    # --- turn folium's output into the final page ---
    html = m.get_root().render()

    placeholders = {
        "__MAP__": m.get_name(),
        "__ZAM__": zam_layer.get_name(),
        "__PA__": pa_layer.get_name(),
        "__CH__": ch_layer.get_name(),
        "__ROADS__": roads_layer.get_name(),
        "__RIVERS__": rivers_layer.get_name(),
        "__PARK_FILL__": PARK_FILL, "__PARK_LINE__": PARK_LINE,
        "__CCA_FILL__": CCA_FILL, "__CCA_LINE__": CCA_LINE,
        "__CHIEF_LINE__": CHIEF_LINE, "__CHIEF_BADGE__": CHIEF_BADGE,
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

    # Start the minimap folded on phones
    if '"minimized": false' in html:
        html = html.replace('"minimized": false', '"minimized": window.innerWidth < 700')

    html = insert_before(html, "</head>", fill(BASE_CSS) + fill(CUSTOM_CSS))
    html = insert_before(html, "</body>", fill(CUSTOM_BODY_HTML), last=True)
    html = insert_before(html, "</html>", "<script>\n" + fill(CUSTOM_JS) + "\n</script>\n", last=True)

    # Page title, language
    if "<html>" in html:
        html = html.replace("<html>", '<html lang="en">', 1)
    html = insert_before(html, "</head>", f"<title>{PAGE_TITLE}</title>\n")

    OUTPUT_FILE.write_text(html, encoding="utf-8")
    size_mb = OUTPUT_FILE.stat().st_size / 1e6
    print(f"Done. Wrote {OUTPUT_FILE.name} ({size_mb:.1f} MB). Open it in your browser.")


if __name__ == "__main__":
    build()
