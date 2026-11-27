"""Expose the frontend basemap to the Python map viewers as GeoJSON."""

import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_display_map(graph, buildings):
    source = PROJECT_ROOT / "frontend/src/lib/campus-base.json"
    base = json.loads(source.read_text(encoding="utf-8"))
    outline = base["outline"]
    features = [{
        "type": "Feature",
        "properties": {"layer": "boundary"},
        "geometry": {"type": "Polygon", "coordinates": [[*outline, outline[0]]]},
    }]
    features.extend({
        "type": "Feature",
        "properties": {"layer": "path", "osm_id": edge["id"], "highway": "footway"},
        "geometry": edge["geometry"],
    } for edge in graph["edges"])
    for index, (bid, name, ring) in enumerate(base["buildings"]):
        osm_id = buildings.get(bid, {}).get("osmId", f"background/{index}")
        features.append({
            "type": "Feature",
            "properties": {"layer": "building", "osm_id": osm_id, "name": name or ""},
            "geometry": {"type": "Polygon", "coordinates": [ring]},
        })
    return {"type": "FeatureCollection", "mapVersion": graph["mapVersion"], "bbox": base["bbox"],
            "attribution": base["attribution"], "features": features}
