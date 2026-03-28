from flask import Flask, render_template, jsonify
import random
import requests
import math

app = Flask(__name__)

# --- Generate bins near Koppuravuru ---
# Define simple water polygons (lakes/ponds) as list of [lat,lng] points
# These are approximate and can be adjusted. If you have an actual shapefile or geojson,
# prefer loading that instead.
WATER_POLYGONS = [
    # Example small pond to the north-east of center (coordinates are approximate)
    [(16.3822,80.5040),(16.3830,80.5030),(16.3826,80.5022),(16.3818,80.5032)],
]

def point_in_poly(lat, lng, poly):
    """Ray-casting algorithm for point-in-polygon. poly is list of (lat,lng)."""
    x = lng
    y = lat
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i][1], poly[i][0]
        xj, yj = poly[j][1], poly[j][0]
        intersect = ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi)
        if intersect:
            inside = not inside
        j = i
    return inside

def is_in_water(lat, lng):
    for poly in WATER_POLYGONS:
        if point_in_poly(lat, lng, poly):
            return True
    return False

def sample_near(center_lat, center_lng, delta):
    return center_lat + random.uniform(-delta, delta), center_lng + random.uniform(-delta, delta)

# --- Generate bins near Koppuravuru (avoid water polygons) ---
bins = []
for i in range(1, 26):
    # try a few times to place the bin outside water
    for _ in range(50):
        lat, lng = sample_near(16.37807, 80.50103, 0.005)
        if not is_in_water(lat, lng):
            bins.append({
                "id": f"Bin{i}",
                "lat": lat,
                "lng": lng,
                "type": random.choice(["Plastic","Organic","Metal","Glass"]),
                "status": "alive",
                "fill": random.randint(10,36)
            })
            break
    else:
        # fallback: place at center if all samples fail
        bins.append({
            "id": f"Bin{i}",
            "lat": 16.37807,
            "lng": 80.50103,
            "type": random.choice(["Plastic","Organic","Metal","Glass"]),
            "status": "alive",
            "fill": random.randint(10,36)
        })

# --- 10 Trucks near Koppuravuru ---
collectors = []
for i in range(1,6):
    collectors.append({
        "id": f"Truck{i}",
        "driver": f"Driver{i}",
        "lat": 16.37807 + random.uniform(-0.003,0.003),
        "lng": 80.50103 + random.uniform(-0.003,0.003),
        "status":"alive",
        "collected":0,
        "target": None,
        "route": [],
        "route_index":0
    })

# --- Workers (field workers who repair bins) ---
workers = []
for i in range(1,6):
    workers.append({
        "id": f"Worker{i}",
        "name": f"Worker{i}",
        "lat": 16.37807 + random.uniform(-0.004,0.004),
        "lng": 80.50103 + random.uniform(-0.004,0.004),
        "status": "idle"
    })

# --- Dumpyard location ---
dumpyard = {"lat":16.386447, "lng":80.502770}

log = []

# --- Routing ---
def get_route(start,end):
    url = f"http://router.project-osrm.org/route/v1/driving/{start[1]},{start[0]};{end[1]},{end[0]}?overview=full&geometries=geojson"
    try:
        r = requests.get(url, timeout=5).json()
        coords = r['routes'][0]['geometry']['coordinates']
        return [(lat,lng) for lng,lat in coords]
    except:
        return [start,end]

# --- Truck movement ---
def move_trucks():
    for truck in collectors:
        if truck["route"] and truck["route_index"] < len(truck["route"]):
            truck["lat"], truck["lng"] = truck["route"][truck["route_index"]]
            truck["route_index"] += 1
            if truck["route_index"] >= len(truck["route"]):
                if truck["target"] and truck["target"]!="DUMPYARD":
                    log.append({"time":"Now","truck":truck["id"],"bin":truck["target"]})
                    truck["collected"] += 1
                    for b in bins:
                        if b["id"]==truck["target"]:
                            b["fill"]=0
                            break
                    truck["route"] = get_route((truck["lat"],truck["lng"]),(dumpyard["lat"],dumpyard["lng"]))
                    truck["route_index"]=0
                    truck["target"]="DUMPYARD"
                else:
                    truck["target"]=None
                    truck["route"]= []
        else:
            if not truck["target"]:
                full_bins = [b for b in bins if b["fill"]>=80 and b["status"]=="alive"]
                if full_bins:
                    target_bin=random.choice(full_bins)
                    truck["target"]=target_bin["id"]
                    truck["route"]=get_route((truck["lat"],truck["lng"]),(target_bin["lat"],target_bin["lng"]))
                    truck["route_index"]=0

def move_workers():
    # small random walk for workers so they move on map
    for w in workers:
        w['lat'] += random.uniform(-0.0006, 0.0006)
        w['lng'] += random.uniform(-0.0006, 0.0006)  

# --- Routes ---
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/bins")
def get_bins():
    for b in bins:
        if b["status"]=="alive":
            b["fill"]=min(100,b["fill"]+random.randint(0,5))
            if random.random()<0.01:
                b["status"]="failed"
    return jsonify(bins)

@app.route("/collectors")
def get_collectors():
    move_trucks()
    move_workers()
    return jsonify({"collectors":collectors,"dumpyard":dumpyard,"bins":bins, "workers": workers})

@app.route("/log")
def get_log():
    return jsonify(log)

if __name__=="__main__":
    app.run(debug=True)

# --- Simple worker movement ---

