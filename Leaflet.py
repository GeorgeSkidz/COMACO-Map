import os
import folium
from folium.plugins import MiniMap
from branca.element import MacroElement, Template

# Resolve paths relative to this script's folder so VS Code's working directory never breaks it
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "Spatial Data - Copy")

# MAP STYLE


def zambia_style(feature):
    """Style for Zambia national boundary."""

    return {
        "color": "#404040",
        "weight": 2,
        "fillOpacity": 0
    }


def protected_area_style(feature):
    """Style protected areas according to designation."""

    designation = feature["properties"].get("DESIG", "")

    if designation == "National Park":

        return {
            "fillColor": "#0B6E04",
            "color": "#0B6E04",
            "weight": 1,
            "fillOpacity": 0.75
        }

    elif designation == "Community Conservation Area":

        return {
            "fillColor": "#B8F5C2",
            "color": "#4CAF50",
            "weight": 1,
            "fillOpacity": 0.75
        }

    else:

        return {
            "fillColor": "#D9D9D9",
            "color": "#808080",
            "weight": 1,
            "fillOpacity": 0.75
        }


def chiefdom_style(feature):
    """Style COMACO chiefdoms."""

    return {
        "fillColor": "#727226",
        "color": "#F0B96E",
        "weight": 1,
        "fillOpacity": 0.55
    }


def road_style(feature):
    """Style for roads."""

    return {
        "color": "#D95F02",
        "weight": 1.5,
        "opacity": 0.55
    }


def river_style(feature):
    """Style for rivers."""

    return {
        "color": "#1F78B4",
        "weight": 1.5,
        "opacity": 0.55
    }


# SEARCH + HIGHLIGHT + SUMMARY CARD + DYNAMIC LEGEND + EXPORT BEHAVIOUR

class MapUIController(MacroElement):
    """Injects JavaScript that powers:
    - Search bar, hover effects, and click/search highlighting
    - Map title banner and Summary Info Card when a Chiefdom / Protected Area is chosen
    - Reset View (Home) button
    - Dynamic legend that hides unchecked layers (and hides them during export)
    - Clean PNG export (hiding interactive buttons while capturing)
    """

    _template = Template(
        "{% macro script(this, kwargs) %}{{ this.js }}{% endmacro %}"
    )

    def __init__(self, js):
        super().__init__()
        self._name = "MapUIController"
        self.js = js


UI_JS = """
(function () {
    var map = __MAP__;
    var paLayer = __PA__;
    var chLayer = __CH__;
    var roadsLayer = __ROADS__;
    var riversLayer = __RIVERS__;

    var DEFAULT_CENTER = [-13.1339, 27.8493];
    var DEFAULT_ZOOM = 6;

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
        "National Park": "#0B6E04",
        "Community Conservation Area": "#4CAF50",
        "Chiefdom": "#727226"
    };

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

    // RESET VIEW (HOME) BUTTON
    var resetViewBtn = document.getElementById("reset-view-btn");
    if (resetViewBtn) {
        resetViewBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            reset();
            map.setView(DEFAULT_CENTER, DEFAULT_ZOOM);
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
        var paOn = map.hasLayer(paLayer);
        var chOn = map.hasLayer(chLayer);
        var roadsOn = map.hasLayer(roadsLayer);
        var riversOn = map.hasLayer(riversLayer);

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
            legendBox.style.display = (paOn || chOn || roadsOn || riversOn) ? "block" : "none";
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

            exportBtn.style.display = "none";
            if (resetViewBtn) { resetViewBtn.style.display = "none"; }
            if (searchBox) { searchBox.style.display = "none"; }
            if (layerCtrl) { layerCtrl.style.display = "none"; }
            if (zoomCtrl) { zoomCtrl.style.display = "none"; }
            if (miniMapCtrl) { miniMapCtrl.style.display = "none"; }

            function restoreUI() {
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
})();
"""


# CREATE MAP

map_object = folium.Map(
    location=[-13.1339, 27.8493],
    zoom_start=6,
    control_scale=True,
    attribution_control=False,
    tiles=None,
    prefer_canvas=True
)

# MULTIPLE BASEMAPS (All free & keyless: CartoDB Positron, OpenStreetMap, Esri Satellite)
folium.TileLayer(
    tiles="CartoDB positron",
    name="Light Gray Basemap",
    control=True
).add_to(map_object)

folium.TileLayer(
    tiles="OpenStreetMap",
    name="OpenStreetMap",
    control=True
).add_to(map_object)

folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Tiles &copy; Esri",
    name="Satellite Imagery",
    control=True
).add_to(map_object)

# OVERVIEW MINI-MAP INSET (uses OpenStreetMap TileLayer so no API key watermark appears)
MiniMap(
    tile_layer=folium.TileLayer("OpenStreetMap"),
    position="bottomleft",
    width=140,
    height=140,
    zoom_level_offset=-4,
    toggle_display=True
).add_to(map_object)

# NORTH ARROW (flush top-right corner)
north_arrow = """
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
"""

map_object.get_root().html.add_child(
    folium.Element(north_arrow)
)

# SELECTED CHIEFDOM / AREA TITLE BANNER (appears at top when a chiefdom or area is chosen)
title_html = """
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
"""

map_object.get_root().html.add_child(
    folium.Element(title_html)
)

# SUMMARY INFO CARD (shows key Chiefdom / Park details on screen & in PNG exports)
info_card_html = """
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
"""

map_object.get_root().html.add_child(
    folium.Element(info_card_html)
)

# CARTOGRAPHIC METADATA & SOURCE FOOTER (stays visible in exported PNG)
metadata_footer = """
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
<b>CRS:</b> WGS 84 (EPSG:4326) &nbsp;|&nbsp; <b>Sources:</b> COMACO, DNPW Zambia, OpenStreetMap
</div>
"""

map_object.get_root().html.add_child(
    folium.Element(metadata_footer)
)

# LEGEND (automatically hides unchecked layers; shifted down cleanly since attribution is hidden)

legend_html = """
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

<b>Legend</b><br><br>

<div class="legend-pa" style="margin-bottom:4px;">
<span style="
display:inline-block;
width:15px;
height:15px;
background:#0B6E04;
vertical-align:middle;
margin-right:6px;"></span>
National Park
</div>

<div class="legend-pa" style="margin-bottom:4px;">
<span style="
display:inline-block;
width:15px;
height:15px;
background:#B8F5C2;
vertical-align:middle;
margin-right:6px;"></span>
Community Conservation Area
</div>

<div class="legend-ch" style="margin-bottom:4px;">
<span style="
display:inline-block;
width:15px;
height:15px;
background:#727226;
vertical-align:middle;
margin-right:6px;"></span>
COMACO Chiefdoms
</div>

<div class="legend-roads" style="display:none; margin-bottom:4px;">
<span style="
display:inline-block;
width:15px;
height:3px;
background:#D95F02;
vertical-align:middle;
margin-right:6px;"></span>
Roads
</div>

<div class="legend-rivers" style="display:none;">
<span style="
display:inline-block;
width:15px;
height:3px;
background:#1F78B4;
vertical-align:middle;
margin-right:6px;"></span>
Rivers
</div>

</div>
"""

map_object.get_root().html.add_child(
    folium.Element(legend_html)
)

# SEARCH BAR (top centre)

search_html = """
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
"""

map_object.get_root().html.add_child(
    folium.Element(search_html)
)

# ZAMBIA BOUNDARY

zambia_layer = folium.GeoJson(
    os.path.join(DATA_DIR, "Zambia.geojson"),
    name="Zambia Boundary",
    style_function=zambia_style
)

zambia_layer.add_to(map_object)

# PROTECTED AREAS (with hover tooltip + click popup including Area_Ha)

protected_areas_layer = folium.GeoJson(
    os.path.join(DATA_DIR, "Protected Areas.geojson"),
    name="Protected Areas",
    style_function=protected_area_style,

    tooltip=folium.GeoJsonTooltip(
        fields=["NAME", "DESIG"],
        aliases=["Protected Area:", "Type:"],
        sticky=True
    ),

    popup=folium.GeoJsonPopup(
        fields=[
            "NAME",
            "DESIG",
            "STATUS",
            "Area_Ha"
        ],
        aliases=[
            "Protected Area:",
            "Designation:",
            "Status:",
            "Area (Ha):"
        ]
    )
)

protected_areas_layer.add_to(map_object)

# COMACO CHIEFDOMS (with hover tooltip + click popup)

chiefdoms_layer = folium.GeoJson(
    os.path.join(DATA_DIR, "COMACO Chiefdoms.geojson"),
    name="COMACO Chiefdoms",
    style_function=chiefdom_style,

    tooltip=folium.GeoJsonTooltip(
        fields=["Name", "Project_Ar"],
        aliases=["Chiefdom:", "Project Area:"],
        sticky=True
    ),

    popup=folium.GeoJsonPopup(
        fields=[
            "Name",
            "Project_Ar",
            "Ethnicity",
            "LanguageGr",
            "AreaHA"
        ],
        aliases=[
            "Chiefdom:",
            "Project Area:",
            "Ethnicity:",
            "Language Group:",
            "Area (Ha):"
        ]
    )
)

chiefdoms_layer.add_to(map_object)

# ROADS (Toggleable - off by default)

roads_layer = folium.GeoJson(
    os.path.join(DATA_DIR, "Roads.geojson"),
    name="Roads",
    style_function=road_style,
    show=False
)

roads_layer.add_to(map_object)

# RIVERS (Toggleable - off by default)

rivers_layer = folium.GeoJson(
    os.path.join(DATA_DIR, "Rivers.geojson"),
    name="Rivers",
    style_function=river_style,
    show=False
)

rivers_layer.add_to(map_object)

# LAYER CONTROL (placed on the top-left directly below the zoom + reset controls)

folium.LayerControl(
    position="topleft",
    collapsed=False
).add_to(map_object)

# RESET VIEW (HOME) BUTTON + EXPORT MAP BUTTON (auto-aligned below Zoom & Layer Control)
left_buttons_widget = """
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
"""

map_object.get_root().html.add_child(
    folium.Element(left_buttons_widget)
)

# UI + SEARCH + DYNAMIC LEGEND + EXPORT LOGIC (must be added after the layers)

js = (
    UI_JS
    .replace("__MAP__", map_object.get_name())
    .replace("__PA__", protected_areas_layer.get_name())
    .replace("__CH__", chiefdoms_layer.get_name())
    .replace("__ROADS__", roads_layer.get_name())
    .replace("__RIVERS__", rivers_layer.get_name())
)

map_object.add_child(MapUIController(js))


# SAVE MAP

output_path = os.path.join(BASE_DIR, "comaco_map.html")
map_object.save(output_path)

print(f"Map successfully created at: {output_path}")
