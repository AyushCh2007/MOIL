import os
import sys
import json
import urllib.request
import urllib.parse
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.session import SessionLocal
from sqlalchemy import text

db = SessionLocal()

print("==================== STEP 1.3: POSTGRES DB QUERY COUNTS ====================")
tables = [
    "mines",
    "mine_cells",
    "production_records",
    "equipment_records",
    "blasting_records",
    "geology_features",
    "boreholes",
    "predictions",
    "recommendations"
]

for t in tables:
    r = db.execute(text(f"SELECT count(*) FROM {t};"))
    count = r.scalar()
    print(f"Table '{t}': {count} rows")

print("\n==================== MINES TABLE ENTRIES ====================")
r_mines = db.execute(text("SELECT mine_id, name, region, status FROM mines;"))
for m in r_mines.fetchall():
    print(f'mine_id: "{m[0]}" | name: "{m[1]}" | region: "{m[2]}" | status: {m[3]}')

print("\n==================== MINE_ID BREAKDOWN BY TABLE ====================")
for t in ["mine_cells", "production_records", "equipment_records", "blasting_records", "predictions"]:
    r_mids = db.execute(text(f"SELECT mine_id, count(*) FROM {t} GROUP BY mine_id;"))
    print(f"{t}: {r_mids.fetchall()}")
r_recs = db.execute(text("SELECT scenario_id, count(*) FROM recommendations GROUP BY scenario_id;"))
print(f"recommendations (scenario_id): {r_recs.fetchall()}")

print("\n==================== GEOLOGY & PREDICTION STATS ====================")
r_scores = db.execute(text("""
    SELECT count(*), avg(score), min(score), max(score), avg(confidence)
    FROM predictions
    WHERE prediction_type = 'prospectivity';
"""))
row = r_scores.fetchone()
print(f"Prospectivity predictions: count={row[0]}, avg_score={row[1]}, min={row[2]}, max={row[3]}, avg_conf={row[4]}")

db.close()

print("\n==================== STEP 1.1 & 1.2: API ENDPOINT CALLS ====================")
base_url = "http://localhost:8000"

def make_request(method, path, data=None, headers=None):
    url = f"{base_url}{path}"
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(url, data=body, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")
    except Exception as e:
        return 500, str(e)

# Login
status, res_body = make_request("POST", "/api/v1/auth/login", {"username": "admin_user", "password": "password123"})
print(f"POST /api/v1/auth/login -> Status: {status}")
token_data = json.loads(res_body) if status == 200 else {}
token = token_data.get("access_token")
headers = {"Authorization": f"Bearer {token}"} if token else {}

# Call wrong endpoint /api/v1/exploration/map/balaghat
status_exp_bad, body_exp_bad = make_request("GET", "/api/v1/exploration/map/balaghat", headers=headers)
print(f"\n1. GET /api/v1/exploration/map/balaghat -> Status: {status_exp_bad}")
print(f"Body: {body_exp_bad}")

# Call wrong endpoint /api/v1/production/forecast/balaghat
status_prod_bad, body_prod_bad = make_request("GET", "/api/v1/production/forecast/balaghat", headers=headers)
print(f"\n2. GET /api/v1/production/forecast/balaghat -> Status: {status_prod_bad}")
print(f"Body: {body_prod_bad}")

# Call correct endpoint /api/v1/exploration/map/balaghat_mine
status_exp_good, body_exp_good = make_request("GET", "/api/v1/exploration/map/balaghat_mine", headers=headers)
print(f"\n3. GET /api/v1/exploration/map/balaghat_mine -> Status: {status_exp_good}")
if status_exp_good == 200:
    data_exp = json.loads(body_exp_good)
    print("Metadata:", json.dumps(data_exp.get("metadata"), indent=2))
    print("Feature count:", len(data_exp.get("features", [])))
    if data_exp.get("features"):
        print("Sample Feature Properties:", json.dumps(data_exp["features"][0].get("properties"), indent=2))

# Call correct endpoint /api/v1/production/forecast/balaghat_mine
status_prod_good, body_prod_good = make_request("GET", "/api/v1/production/forecast/balaghat_mine", headers=headers)
print(f"\n4. GET /api/v1/production/forecast/balaghat_mine -> Status: {status_prod_good}")
if status_prod_good == 200:
    print("Forecast Body:", json.dumps(json.loads(body_prod_good), indent=2))

# Call correct endpoint /api/v1/production/trends/balaghat_mine
status_trends, body_trends = make_request("GET", "/api/v1/production/trends/balaghat_mine", headers=headers)
print(f"\n5. GET /api/v1/production/trends/balaghat_mine -> Status: {status_trends}")
if status_trends == 200:
    trends = json.loads(body_trends)
    print("Trends Response keys/body:", json.dumps(trends, indent=2))

# Call recommendations endpoint /api/v1/recommendations/balaghat_demo_scenario
status_rec, body_rec = make_request("GET", "/api/v1/recommendations/balaghat_demo_scenario", headers=headers)
print(f"\n6. GET /api/v1/recommendations/balaghat_demo_scenario -> Status: {status_rec}")
if status_rec == 200:
    print("Recommendations Body:", json.dumps(json.loads(body_rec), indent=2))

