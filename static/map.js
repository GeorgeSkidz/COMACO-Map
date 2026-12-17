(function () {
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
        var exportPanel = document.getElementById("export-panel");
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
        if (exportPanel) {
            exportPanel.style.top = leftTop + "px";
            exportPanel.style.left = edgeGap + "px";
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
    var exportSize = document.getElementById("export-size");
    var exportPanel = document.getElementById("export-panel");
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
            var weatherBox = document.getElementById("wx-box");
            var weatherDisplay = weatherBox ? weatherBox.style.display : "";

            var legendWasCollapsed = legendBox && legendBox.classList.contains("legend-collapsed");
            if (legendBox) { legendBox.classList.remove("legend-collapsed"); }
            var staticTitle = document.getElementById("map-static-title");
            var selectionShown = titleBanner && titleBanner.style.display === "block";
            if (staticTitle && !selectionShown) {
                staticTitle.textContent = "__EXPORT_TITLE__  |  " +
                    new Date().toLocaleDateString("en-GB", {day: "numeric", month: "long", year: "numeric"});
                staticTitle.style.display = "block";
            }

            if (exportPanel) { exportPanel.style.display = "none"; }
            if (resetViewBtn) { resetViewBtn.style.display = "none"; }
            if (searchBox) { searchBox.style.display = "none"; }
            if (layerCtrl) { layerCtrl.style.display = "none"; }
            if (zoomCtrl) { zoomCtrl.style.display = "none"; }
            var miniToggle = miniMapCtrl && miniMapCtrl.querySelector(".leaflet-control-minimap-toggle-display");
            // Keep the locator inset in the export.  Hide only its interactive toggle.
            if (miniMapCtrl) { miniMapCtrl.style.display = "block"; }
            if (miniToggle) { miniToggle.style.display = "none"; }
            if (stylePanel) { stylePanel.style.display = "none"; }
            if (drawPanelEl) { drawPanelEl.style.display = "none"; }
            if (drawHudEl) { drawHudEl.style.display = "none"; }
            if (weatherBox) { weatherBox.style.display = "none"; }

            function restoreUI() {
                if (staticTitle) { staticTitle.style.display = "none"; }
                if (legendBox && legendWasCollapsed) { legendBox.classList.add("legend-collapsed"); }
                if (exportPanel) { exportPanel.style.display = "block"; }
                if (resetViewBtn) { resetViewBtn.style.display = "block"; }
                if (searchBox) { searchBox.style.display = "block"; }
                if (layerCtrl) { layerCtrl.style.display = "block"; }
                if (zoomCtrl) { zoomCtrl.style.display = "block"; }
                if (miniMapCtrl) { miniMapCtrl.style.display = "block"; }
                if (miniToggle) { miniToggle.style.display = ""; }
                if (stylePanel) { stylePanel.style.display = "block"; }
                if (drawPanelEl) { drawPanelEl.style.display = "block"; }
                if (drawHudEl) { drawHudEl.style.display = drawing.active ? "flex" : "none"; }
                if (weatherBox) { weatherBox.style.display = weatherDisplay; }
                layoutControls();
            }

            if (typeof html2canvas !== "function") {
                restoreUI();
                window.print();
                return;
            }

            html2canvas(document.body, { useCORS: true, allowTaint: true }).then(function (canvas) {
                var dimensions = __EXPORT_PRESETS__;
                var preset = exportSize ? exportSize.value : "screen";
                var targetWidth = canvas.width;
                var targetHeight = canvas.height;
                if (dimensions[preset]) {
                    targetWidth = dimensions[preset][0];
                    targetHeight = dimensions[preset][1];
                }

                var outputCanvas = canvas;
                if (targetWidth !== canvas.width || targetHeight !== canvas.height) {
                    outputCanvas = document.createElement("canvas");
                    outputCanvas.width = targetWidth;
                    outputCanvas.height = targetHeight;
                    var ctx = outputCanvas.getContext("2d");
                    ctx.fillStyle = "#ffffff";
                    ctx.fillRect(0, 0, targetWidth, targetHeight);
                    ctx.drawImage(canvas, 0, 0, canvas.width, canvas.height,
                                  0, 0, targetWidth, targetHeight);
                }

                var link = document.createElement("a");
                var titleText = titleBanner && titleBanner.textContent.trim();
                var safeName = titleText
                    ? titleText.toLowerCase().replace(/[^a-z0-9]+/g, "_") + "_map.png"
                    : "comaco_map_export.png";
                link.download = safeName;
                link.href = outputCanvas.toDataURL("image/png");
                link.click();
                restoreUI();
            }).catch(function () {
                restoreUI();
                window.print();
            });
        });
    }
})();
