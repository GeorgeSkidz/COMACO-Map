import json

with open("Spatial Data - Copy/COMACO Chiefdoms.geojson") as f:
    data = json.load(f)

print(data["features"][0]["properties"])
