"""End-to-end smoke test.

  python scripts/smoke_test.py                 # in-process, temp SQLite DB (safe)
  python scripts/smoke_test.py --url http://127.0.0.1:8000   # live server (RESETS its data)
"""
import argparse
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

ap = argparse.ArgumentParser()
ap.add_argument("--url")
args = ap.parse_args()

if args.url:
    class Client:
        def request(self, method, path, body=None):
            req = urllib.request.Request(args.url + path, method=method,
                                         data=json.dumps(body).encode() if body is not None else None,
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    return r.status, json.loads(r.read() or b"{}")
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read() or b"{}")
    client = Client()
else:
    tmp = Path(tempfile.mkdtemp()) / "smoke.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp.as_posix()}"
    from fastapi.testclient import TestClient
    from app.main import app
    _tc = TestClient(app)
    _tc.__enter__()  # run lifespan (create tables + seed)

    class Client:
        def request(self, method, path, body=None):
            r = _tc.request(method, path, json=body)
            return r.status_code, r.json()
    client = Client()

passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name} {extra}")


def call(method, path, body=None):
    return client.request(method, path, body)


print("VisionKhata smoke test")
s, d = call("GET", "/health")
check("health", s == 200 and d.get("status") == "ok")
if not args.url and (ROOT / "mobile_app" / "dist" / "index.html").is_file():
    response = _tc.get("/")
    check("production frontend served at root",
          response.status_code == 200 and '<div id="root"></div>' in response.text)

s, d = call("POST", "/api/demo/reset")
check("demo reset", s == 200)
s, d = call("GET", "/api/products")
check("seed: 10 products", s == 200 and len(d) == 10, len(d))
s, d = call("GET", "/api/families")
check("seed: 2 families", s == 200 and len(d) == 2)
if not args.url:
    from app.database import SessionLocal
    from app.seed import seed
    with SessionLocal() as db:
        again = seed(db)
    check("seeding idempotent", sum(again.values()) == 0, again)
s, d = call("GET", "/api/products?q=salt")
check("product search", s == 200 and len(d) == 1 and d[0]["name"].startswith("Tata Salt"))

code = "9" + uuid.uuid4().hex[:9].translate(str.maketrans("abcdef", "123456"))
s, p1 = call("POST", "/api/products", {"label_or_barcode": code, "name": "Test Biscuit", "category": "Snacks", "price": 20, "stock": 10})
check("add product with barcode", s == 201 and p1["label_or_barcode"] == code and not p1["is_local"])
s, d = call("POST", "/api/products", {"label_or_barcode": code, "name": "Dup", "price": 5})
check("duplicate barcode -> 409 JSON", s == 409 and "message" in d)
s, p2 = call("POST", "/api/products/local", {"name": "Loose Jaggery (per kg)", "category": "Loose", "price": 60, "stock": 20})
check("add local product (no barcode)", s == 201 and p2["label_or_barcode"] is None and p2["is_local"])
s, d = call("GET", f"/api/products/barcode/{code}")
check("barcode lookup hit", s == 200 and d["id"] == p1["id"])
s, d = call("GET", "/api/products/barcode/0000000")
check("barcode lookup miss -> clean 404", s == 404 and "message" in d)
s, d = call("POST", "/api/vision/scan-product", {"code": code})
check("scan-product by code", s == 200 and d["found"] and d["matches"][0]["id"] == p1["id"])
s, d = call("POST", "/api/vision/scan-product", {"frame": "not-an-image"})
check("scan-product bad frame graceful", s == 200 and d["found"] is False)

# faces
s, d = call("POST", "/api/face/identify", {"demo": "rajesh,sunita,stranger1"})
faces = d.get("faces", [])
check("identify: 3 faces", s == 200 and len(faces) == 3, d)
matched = [f for f in faces if f["status"] == "matched"]
check("identify: 2 matched with family udhaar", len(matched) == 2 and matched[0]["family"]["total_udhaar"] == 450.0)
unknown = [f for f in faces if f["status"] == "unknown"]
check("identify: 1 unknown with token", len(unknown) == 1 and unknown[0]["face_token"].startswith("tok_"))
s, d = call("POST", "/api/face/identify", {"frame": "garbage"})
check("identify: blurry/garbage -> no_face", s == 200 and d["status"] == "no_face" and d["faces"] == [])
s, d = call("POST", "/api/face/register", {"name": "Neha Gupta", "relation": "Mother", "family_name": "Gupta Family",
                                          "phone": "9000000000", "face_token": unknown[0]["face_token"]})
check("register new customer + family", s == 200 and d["family"]["family_name"] == "Gupta Family", d)
neha_id = d["customer"]["id"]
s, d = call("POST", "/api/face/register", {"name": "X", "family_name": "Y"})
check("register without face -> 400", s == 400)
s, d = call("POST", "/api/face/identify", {"demo": "stranger1,rajesh,mohan"})
check("multi-face identify: all 3 matched", sum(1 for f in d["faces"] if f["status"] == "matched") == 3, d)
check("registered stranger now matched", any(f["customer"] and f["customer"]["id"] == neha_id for f in d["faces"]))

# billing
s, prods = call("GET", "/api/products")
atta = next(x for x in prods if x["name"].startswith("Aashirvaad"))
salt = next(x for x in prods if x["name"].startswith("Tata Salt"))
cart = [{"product_id": atta["id"], "quantity": 2}, {"product_id": salt["id"], "quantity": 3}]
s, d = call("POST", "/api/bill/calculate", {"items": cart})
expect = 2 * 265 + 3 * 28
check("bill calculate", s == 200 and d["total_amount"] == expect and d["item_count"] == 5, d)
s, d = call("POST", "/api/bill/calculate", {"items": []})
check("empty cart rejected", s == 400)
s, fams = call("GET", "/api/families")
sharma = next(f for f in fams if f["family_name"] == "Sharma Family")
s, d = call("POST", "/api/checkout", {"items": cart, "family_id": sharma["id"], "payment_mode": "SPLIT",
                                     "cash_paid": 300, "upi_paid": 0, "udhaar_added": 100})
check("invalid split rejected", s == 400 and "message" in d)
s, d = call("POST", "/api/checkout", {"items": cart, "payment_mode": "UDHAAR"})
check("udhaar without family rejected", s == 400)
rajesh = next(f for f in matched if f["customer"]["name"].startswith("Rajesh"))["customer"]
s, d = call("POST", "/api/checkout", {"items": cart, "customer_id": rajesh["id"], "payment_mode": "SPLIT",
                                     "cash_paid": 400, "upi_paid": 0, "udhaar_added": expect - 400})
check("SPLIT checkout (cash + udhaar)", s == 200 and d["payment_status"] == "PARTIAL", d)
check("udhaar incremented", d["family"]["total_udhaar"] == 450 + expect - 400, d.get("family"))
s, prods2 = call("GET", "/api/products")
atta2 = next(x for x in prods2 if x["id"] == atta["id"])
check("stock decremented", atta2["stock"] == atta["stock"] - 2)
s, d = call("GET", f"/api/families/{sharma['id']}/ledger")
check("ledger has udhaar entry", s == 200 and d["entries"] and d["entries"][0]["type"] == "UDHAAR")
s, d = call("POST", f"/api/families/{sharma['id']}/settle-udhaar", {"amount": 100, "mode": "UPI"})
check("partial settle", s == 200 and d["family"]["total_udhaar"] == 450 + expect - 400 - 100, d)
s, d = call("POST", f"/api/families/{sharma['id']}/settle-udhaar", {"amount": 999999})
check("over-settle rejected", s == 400)
s, d = call("POST", f"/api/families/{sharma['id']}/settle-udhaar", {})
check("full settle -> 0", s == 200 and d["family"]["total_udhaar"] == 0)
s, d = call("POST", "/api/checkout", {"items": cart, "payment_mode": "UPI"})
check("UPI checkout w/o customer", s == 200 and d["upi_paid"] == expect and d["payment_status"] == "PAID")
s, d = call("POST", "/api/checkout", {"items": cart, "payment_mode": "CASH"})
check("CASH checkout", s == 200 and d["cash_paid"] == expect and d["payment_status"] == "PAID")
s, d = call("POST", "/api/checkout", {"items": cart, "family_id": sharma["id"], "payment_mode": "UDHAAR"})
check("UDHAAR checkout", s == 200 and d["udhaar_added"] == expect and d["family"]["total_udhaar"] == expect)

# reset
s, d = call("POST", "/api/demo/reset")
s, prods = call("GET", "/api/products")
s, fams = call("GET", "/api/families")
check("demo reset restores seed", len(prods) == 10 and len(fams) == 2 and
      next(f for f in fams if f["family_name"] == "Sharma Family")["total_udhaar"] == 450.0)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
