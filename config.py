PAGE_TITLE = "COMACO Map | Chiefdoms and Protected Areas, Zambia"
EXPORT_TITLE = "COMACO Operating Areas: Customary Chiefdoms and Protected Areas, Zambia"
SOURCES = "COMACO; DNPW Zambia; Esri; OpenStreetMap"

MAP_CENTER = [-13.1339, 27.8493]
MAP_ZOOM = 6

PARK_FILL, PARK_LINE = "#0B6E04", "#06400A"
CCA_FILL, CCA_LINE = "#1E9C8A", "#0F5F54"
CHIEF_FILL, CHIEF_LINE = "#C99A3E", "#4A3512"
CHIEF_BADGE = "#A8782A"
ROAD_COLOUR, RIVER_COLOUR, BOUNDARY_COLOUR = "#D95F02", "#1F78B4", "#404040"

SHOW_ROADS = False
SHOW_RIVERS = False

EXPORT_PRESETS = {
    "a4-landscape": [3508, 2480],
    "a4-portrait": [2480, 3508],
    "square": [3000, 3000],
    "full-hd": [1920, 1080],
}

DATA_FILES = {
    "zambia": "zambia_boundary",
    "protected": "protected_areas",
    "chiefdoms": "chiefdoms",
    "roads": "roads",
    "rivers": "rivers",
}
