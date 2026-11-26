import csv
import io
import json
import os
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from flask import Flask, Response, jsonify, render_template, request

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LEADS_FILE = os.path.join(BASE_DIR, "buyer_leads.json")

PRODUCE_LINES = [
    {
        "id": 1,
        "title": "Uganda Highland Arabica & Robusta Green Coffee",
        "category": "coffee",
        "origin": "Uganda (Mount Elgon, Rwenzori & Central)",
        "supply_window": "Harvest & Export Lots",
        "moq": "500 kg+",
        "highlights": ["Arabica & Robusta", "Sample & Bulk Lots", "Origin Traceability"],
        "summary": "Green coffee lots for roasters, importers, and trade buyers seeking reliable volume and origin character."
    },
    {
        "id": 2,
        "title": "Single-Origin & Specialty African Coffee Lots",
        "category": "coffee",
        "origin": "Ethiopia, Kenya & Rwanda",
        "supply_window": "Seasonal Export Windows",
        "moq": "300 kg+",
        "highlights": ["Washed & Natural", "Cupping Samples", "Specialty Grade"],
        "summary": "Distinctive East African coffee offerings tailored for specialty coffee buyers and distributors."
    },
    {
        "id": 3,
        "title": "Organic Fresh Avocados & Tropical Fruits",
        "category": "organic fresh food",
        "origin": "Uganda & Kenya",
        "supply_window": "Scheduled Harvest Cycles",
        "moq": "1,000 kg+",
        "highlights": ["Hass & Fuerte Avocados", "Pineapples & Mangoes", "Wholesale Ready"],
        "summary": "Fresh organic fruits for food importers, wholesalers, and market buyers looking for consistent supply."
    },
    {
        "id": 4,
        "title": "Organic Fresh Ginger & Root Produce",
        "category": "organic fresh food",
        "origin": "Uganda & East/West Africa",
        "supply_window": "Regular Supply",
        "moq": "800 kg+",
        "highlights": ["Fresh Ginger", "Sample & Bulk Orders", "Farm-Direct Sourcing"],
        "summary": "Organic ginger and fresh food staples for culinary, beverage, and food trade buyers."
    }
]

BUYER_DEMAND_SEED = [
    {
        "id": 501,
        "created_at": "Active Buyer Request",
        "buyer_name": "Nordic Craft Roasters",
        "company": "Nordic Craft Roasters",
        "email": "sourcing@example.com",
        "destination_market": "Sweden / EU",
        "category": "coffee",
        "produce_interest": "Washed Arabica Green Coffee Beans",
        "estimated_volume": "2 Metric Tons / Quarter",
        "source": "Buyer Demand Board",
        "notes": "Looking for traceable East African Arabica lots with cupping samples before placing bulk orders."
    },
    {
        "id": 502,
        "created_at": "Active Buyer Request",
        "buyer_name": "SunHarvest Market Group",
        "company": "SunHarvest Market Group",
        "email": "produce@example.com",
        "destination_market": "United Kingdom",
        "category": "organic fresh food",
        "produce_interest": "Organic Avocados & Fresh Ginger",
        "estimated_volume": "1.5 Metric Tons / Shipment",
        "source": "Buyer Demand Board",
        "notes": "Seeking consistent organic fresh produce shipments and clear delivery schedules."
    },
    {
        "id": 503,
        "created_at": "Active Buyer Request",
        "buyer_name": "Gulf Specialty Foods",
        "company": "Gulf Specialty Foods",
        "email": "procurement@example.com",
        "destination_market": "UAE",
        "category": "coffee",
        "produce_interest": "Ugandan Robusta & Arabica Coffee",
        "estimated_volume": "5+ Metric Tons",
        "source": "Buyer Demand Board",
        "notes": "Interested in competitive bulk pricing and sample lots for regional distribution."
    },
    {
        "id": 504,
        "created_at": "Active Buyer Request",
        "buyer_name": "GreenBasket Organics",
        "company": "GreenBasket Organics",
        "email": "buying@example.com",
        "destination_market": "Germany / EU",
        "category": "organic fresh food",
        "produce_interest": "Organic Pineapples & Fresh Mangoes",
        "estimated_volume": "1 Metric Ton",
        "source": "Buyer Demand Board",
        "notes": "Looking for reliable organic tropical fruit partners for trial and recurring orders."
    }
]


def load_json_list(filepath):
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_json_list(filepath, items):
    os.makedirs(BASE_DIR, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix="buyer_leads_", suffix=".json", dir=BASE_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(items, f, indent=2)
        os.replace(tmp_path, filepath)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def infer_goods_category(text):
    lower = text.lower()
    if any(word in lower for word in ["coffee", "arabica", "robusta", "roast", "espresso", "bean"]):
        return "coffee"
    return "organic fresh food"


def normalize_buyer_feed_item(title, summary="", market="", volume="", source="Local Feed"):
    combined_text = f"{title} {summary}".strip()
    return {
        "id": abs(hash(f"{title}-{summary}-{source}")) % 900000 + 1000,
        "created_at": "Pulled Feed",
        "buyer_name": title[:90] or "Goods Buyer",
        "company": title[:90] or "Goods Buyer",
        "email": "via source / inquiry",
        "destination_market": market or "International",
        "category": infer_goods_category(combined_text),
        "produce_interest": title[:110] or "African Coffee & Organic Produce",
        "estimated_volume": volume or "See details",
        "source": source,
        "notes": summary[:240]
    }


def pull_external_goods_buyers(feed_url):
    if not feed_url:
        return []

    try:
        local_path = None
        if feed_url.startswith("file://"):
            local_path = feed_url[7:]
        elif os.path.isabs(feed_url) or os.path.exists(os.path.join(BASE_DIR, feed_url)):
            local_path = feed_url if os.path.isabs(feed_url) else os.path.join(BASE_DIR, feed_url)

        if local_path:
            if not os.path.exists(local_path):
                return []
            with open(local_path, "r", encoding="utf-8") as f:
                raw_text = f.read().strip()
            raw_bytes = raw_text.encode("utf-8")
        else:
            req = urllib.request.Request(
                feed_url,
                headers={"User-Agent": "AfriProduceBuyerPuller/1.0 (+http://127.0.0.1:5000)"}
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                raw_bytes = resp.read()
                raw_text = raw_bytes.decode("utf-8", errors="replace").strip()

        if raw_text.startswith("[") or raw_text.startswith("{"):
            data = json.loads(raw_text)
            rows = data if isinstance(data, list) else data.get("items", [])
            pulled = []
            for row in rows[:15]:
                if isinstance(row, dict):
                    pulled.append(normalize_buyer_feed_item(
                        title=str(row.get("buyer_name") or row.get("title") or "Goods Buyer"),
                        summary=str(row.get("notes") or row.get("summary") or row.get("produce_interest") or ""),
                        market=str(row.get("destination_market") or row.get("market") or "International"),
                        volume=str(row.get("estimated_volume") or row.get("volume") or "See details"),
                        source=str(row.get("source") or "Local Feed")
                    ))
            return pulled

        root = ET.fromstring(raw_bytes)
        pulled = []
        for item in root.findall(".//item")[:15]:
            title = (item.findtext("title") or "").strip()
            desc = (item.findtext("description") or "").strip()
            if title:
                pulled.append(normalize_buyer_feed_item(title=title, summary=desc, source="RSS Feed"))
        return pulled
    except (urllib.error.URLError, TimeoutError, ValueError, ET.ParseError, OSError):
        return []


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/catalog")
def catalog_page():
    return render_template("catalog.html")


@app.route("/inquiry")
def inquiry_page():
    return render_template("inquiry.html")


@app.route("/api/offerings")
def get_offerings():
    q = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "all").strip().lower()

    results = []
    for item in PRODUCE_LINES:
        blob = f"{item['title']} {item['category']} {item['origin']} {item['summary']} {' '.join(item['highlights'])}".lower()
        ok_q = (not q) or (q in blob)
        ok_cat = (category == "all") or (item["category"].lower() == category)
        if ok_q and ok_cat:
            results.append(item)

    return jsonify({"count": len(results), "offerings": results})


@app.route("/api/goods-buyers")
def get_goods_buyers():
    q = request.args.get("q", "").strip().lower()
    category = request.args.get("category", "all").strip().lower()
    feed_url = os.environ.get("BUYER_FEED_URL", "").strip()

    saved_leads = load_json_list(LEADS_FILE)
    pulled_buyers = pull_external_goods_buyers(feed_url)

    combined = []
    for lead in reversed(saved_leads):
        entry = dict(lead)
        entry.setdefault("category", infer_goods_category(f"{entry.get('produce_interest', '')} {entry.get('notes', '')}"))
        entry.setdefault("source", "Submitted on Site")
        combined.append(entry)

    combined.extend(pulled_buyers)
    combined.extend(BUYER_DEMAND_SEED)

    filtered = []
    for buyer in combined:
        blob = (
            f"{buyer.get('buyer_name', '')} {buyer.get('company', '')} "
            f"{buyer.get('produce_interest', '')} {buyer.get('destination_market', '')} "
            f"{buyer.get('estimated_volume', '')} {buyer.get('notes', '')}"
        ).lower()
        ok_q = (not q) or (q in blob)
        ok_cat = (category == "all") or (buyer.get("category", "").lower() == category)
        if ok_q and ok_cat:
            filtered.append(buyer)

    return jsonify({
        "count": len(filtered),
        "feed_configured": bool(feed_url),
        "buyers": filtered
    })


@app.route("/api/buyer-leads", methods=["GET", "POST"])
def buyer_leads():
    leads = load_json_list(LEADS_FILE)

    if request.method == "GET":
        return jsonify({"count": len(leads), "leads": leads})

    payload = request.get_json(silent=True) or {}
    buyer_name = (payload.get("buyer_name") or "").strip()
    company = (payload.get("company") or "").strip()
    email = (payload.get("email") or "").strip()
    destination_market = (payload.get("destination_market") or "").strip()
    produce_interest = (payload.get("produce_interest") or "").strip()
    estimated_volume = (payload.get("estimated_volume") or "").strip()
    notes = (payload.get("notes") or "").strip()

    if not buyer_name or not email or not produce_interest:
        return jsonify({"error": "Please enter your name, email, and the coffee or organic food you want."}), 400

    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "Please enter a valid email address."}), 400

    lead = {
        "id": (leads[-1]["id"] + 1) if leads else 1,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "buyer_name": buyer_name,
        "company": company or "Independent Buyer",
        "email": email,
        "destination_market": destination_market or "Not specified",
        "category": infer_goods_category(f"{produce_interest} {notes}"),
        "produce_interest": produce_interest,
        "estimated_volume": estimated_volume or "To be discussed",
        "source": "Submitted on Site",
        "notes": notes
    }
    leads.append(lead)
    save_json_list(LEADS_FILE, leads)

    return jsonify({"status": "saved", "total_leads": len(leads), "lead": lead}), 201


@app.route("/api/buyer-leads/export.csv")
def export_leads_csv():
    leads = load_json_list(LEADS_FILE)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID", "Created At", "Buyer Name", "Company", "Email",
        "Destination Market", "Category", "Produce Interest", "Estimated Volume", "Notes"
    ])
    for lead in leads:
        writer.writerow([
            lead.get("id", ""),
            lead.get("created_at", ""),
            lead.get("buyer_name", ""),
            lead.get("company", ""),
            lead.get("email", ""),
            lead.get("destination_market", ""),
            lead.get("category", ""),
            lead.get("produce_interest", ""),
            lead.get("estimated_volume", ""),
            lead.get("notes", "")
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=buyer_leads.csv"}
    )


if __name__ == "__main__":
    os.makedirs(os.path.join(BASE_DIR, "templates"), exist_ok=True)
    os.makedirs(os.path.join(BASE_DIR, "static"), exist_ok=True)
    app.run(host="127.0.0.1", port=5000, debug=True)