from decimal import Decimal, InvalidOperation
from flask import Flask, render_template, render_template_string, request
import os
import requests
from datetime import datetime
from datetime import timezone, timedelta
import secrets
import sqlite3
try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    psycopg = None
    dict_row = None

def generate_sandbox_request_id():
    nigeria_time = datetime.now(timezone(timedelta(hours=1)))
    time_part = nigeria_time.strftime("%Y%m%d%H%M")
    unique_part = secrets.token_hex(4).upper()
    return time_part + unique_part

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "demo_orders.db")
DATABASE_URL = os.getenv("DATABASE_URL")

def get_connection():
    if DATABASE_URL and psycopg:
        return psycopg.connect(
            DATABASE_URL,
            row_factory=dict_row,
            sslmode="require"
        )
    return sqlite3.connect(DB_PATH)

def get_orders():
    with get_connection() as conn:
        if DATABASE_URL and psycopg:
            rows = conn.execute(
                "SELECT * FROM demo_orders ORDER BY id DESC"
            ).fetchall()
            return [dict(row) for row in rows]
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(
            "SELECT * FROM demo_orders ORDER BY id DESC"
        ).fetchall()]

def init_db():
    with get_connection() as conn:
        if DATABASE_URL and psycopg:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS demo_orders (
                    id BIGSERIAL PRIMARY KEY,
                    order_id TEXT NOT NULL,
                    service TEXT NOT NULL,
                    network TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    bundle TEXT NOT NULL,
                    amount TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
        else:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS demo_orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT NOT NULL,
                    service TEXT NOT NULL,
                    network TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    bundle TEXT NOT NULL,
                    amount TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

init_db()

def get_vtpass_plans(network):
    services = {
        "MTN": "mtn-data",
        "Airtel": "airtel-data",
        "Glo": "glo-data",
        "9mobile": "etisalat-data"
    }

    service_id = services.get(network)
    if not service_id or not VTPASS_API_KEY or not VTPASS_PUBLIC_KEY:
        return None

    try:
        response = requests.get(
            f"{VTPASS_BASE_URL}/service-variations",
            headers={
                "api-key": VTPASS_API_KEY,
                "public-key": VTPASS_PUBLIC_KEY
            },
            params={"serviceID": service_id},
            timeout=20
        )
        response.raise_for_status()
        result = response.json()

        if result.get("response_description") != "000":
            return None

        return result.get("content", {}).get("variations", [])

    except (requests.RequestException, ValueError):
        return None

VTPASS_BASE_URL = "https://sandbox.vtpass.com/api"
VTPASS_API_KEY = os.getenv("VTPASS_API_KEY")
VTPASS_PUBLIC_KEY = os.getenv("VTPASS_PUBLIC_KEY")
VTPASS_SECRET_KEY = os.getenv("VTPASS_SECRET_KEY")

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/order", methods=["POST"])
def order():
    service = request.form.get("service")
    network = request.form.get("network")
    phone = request.form.get("phone", "")
    amount = request.form.get("amount", "")
    data_plan = request.form.get("data_plan", "")

    if service not in ["Airtime", "Data"]:
        return "Invalid service", 400

    if network not in ["MTN", "Airtel", "Glo", "9mobile"]:
        return "Invalid network", 400

    if not phone.isdigit() or len(phone) != 11:
        return "Invalid phone number", 400

    try:
        amount_value = float(amount)
        if amount_value <= 0:
            return "Invalid amount", 400
    except ValueError:
        return "Invalid amount", 400

    if service == "Data" and not data_plan:
        return "Please select a data bundle", 400

    if service == "Data":
        plans = get_vtpass_plans(network)

        if plans is None:
            return "Could not verify data plans. Please try again.", 503

        selected_plan = next(
            (plan for plan in plans
             if plan.get("variation_code") == data_plan),
            None
        )

        if not selected_plan:
            return "Invalid data plan selected", 400

        try:
            plan_amount = Decimal(str(selected_plan["variation_amount"]))
            submitted_amount = Decimal(amount)
        except (InvalidOperation, KeyError, TypeError):
            return "Invalid data plan amount", 400

        if not plan_amount.is_finite() or plan_amount <= 0:
            return "Invalid data plan price", 400

        if submitted_amount != plan_amount:
            return "Data plan amount does not match selected plan", 400

        amount_value = float(plan_amount)

    masked_phone = phone[:3] + "****" + phone[-4:]
    bundle = data_plan if service == "Data" else "Not applicable"

    order_record = {
        "order_id": f"DEMO-{int(datetime.now().timestamp()):010d}",
        "service": service,
        "network": network,
        "phone": masked_phone,
        "bundle": bundle,
        "amount": f"{amount_value:.2f}",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    with get_connection() as conn:
        placeholders = "%s, %s, %s, %s, %s, %s, %s" if DATABASE_URL and psycopg else "?, ?, ?, ?, ?, ?, ?"
        conn.execute(
            "INSERT INTO demo_orders "
            "(order_id, service, network, phone, bundle, amount, created_at) "
            f"VALUES ({placeholders})",
            tuple(order_record.values())
        )

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>HONOR VTU - Demo Confirmation</title>
        <style>
            body { background:#101010; color:#d4af37; font-family:Arial;
                   padding:25px; text-align:center; }
            .box { max-width:420px; margin:40px auto; padding:25px;
                   border:1px solid #d4af37; border-radius:12px; }
            p { color:white; text-align:left; }
            a { color:#d4af37; }
        </style>
    </head>
    <body>
        <div class="box">
            <h2>HONOR DATA & AIRTIME</h2>
            <h3>Demo Order Confirmation</h3>
            <p>Service: {{ service }}</p>
            <p>Network: {{ network }}</p>
            <p>Phone: {{ masked_phone }}</p>
            <p>Data bundle: {{ bundle }}</p>
            <p>Amount: ₦{{ "%.2f"|format(amount_value) }}</p>
            <h3>Demo order received!</h3>
            <p>No payment was made and no purchase was completed.</p>
            <a href="/">Return to Home</a>
        </div>
    </body>
    </html>
    """, service=service, network=network,
       masked_phone=masked_phone, bundle=bundle,
       amount_value=amount_value)


@app.route("/data-plans/<network>")
def data_plans(network):
    services = {
        "mtn": "mtn-data",
        "airtel": "airtel-data",
        "glo": "glo-data",
        "9mobile": "etisalat-data"
    }

    if network not in services:
        return "Invalid network", 400

    if not VTPASS_API_KEY or not VTPASS_PUBLIC_KEY:
        return "VTpass Sandbox credentials are missing", 503

    try:
        response = requests.get(
            f"{VTPASS_BASE_URL}/service-variations",
            headers={
                "api-key": VTPASS_API_KEY,
                "public-key": VTPASS_PUBLIC_KEY
            },
            params={"serviceID": services[network]},
            timeout=20
        )

        return response.text, response.status_code, {
            "Content-Type": "application/json"
        }

    except requests.RequestException:
        return "Could not connect to VTpass Sandbox", 502


@app.route("/dashboard")
def dashboard():
    demo_orders = get_orders()
    recent_orders = demo_orders[:5]
    total_orders = len(demo_orders)
    airtime_orders = sum(1 for order in demo_orders if order["service"] == "Airtime")
    data_orders = sum(1 for order in demo_orders if order["service"] == "Data")
    total_value = sum(float(order["amount"]) for order in demo_orders)
    mtn_orders = sum(1 for order in demo_orders if order["network"] == "MTN")
    airtel_orders = sum(1 for order in demo_orders if order["network"] == "Airtel")
    glo_orders = sum(1 for order in demo_orders if order["network"] == "Glo")
    nine_mobile_orders = sum(1 for order in demo_orders if order["network"] == "9mobile")

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>HONOR VTU - Demo Dashboard</title>
        <style>
            * { box-sizing: border-box; }
            body {
                background: #101010;
                color: #d4af37;
                font-family: Arial, sans-serif;
                padding: 20px;
                margin: 0;
            }
            .box {
                max-width: 650px;
                margin: 25px auto;
                padding: 24px;
                background: #181818;
                border: 1px solid #d4af37;
                border-radius: 16px;
            }
            .header {
                text-align: center;
                padding-bottom: 18px;
                border-bottom: 1px solid #554719;
            }
            .notice {
                color: white;
                background: #292515;
                border: 1px solid #806b25;
                border-radius: 9px;
                padding: 12px;
                line-height: 1.5;
                font-size: 13px;
            }
            .stat {
                background: #202020;
                border: 1px solid #554719;
                border-radius: 12px;
                padding: 20px;
                margin: 15px 0;
                text-align: center;
            }
            .stat h2 {
                font-size: 28px;
                margin: 8px 0;
            }
            .stat p { color: white; margin-bottom: 0; }
            .links a {
                display: block;
                text-align: center;
                padding: 14px;
                margin-top: 15px;
                border-radius: 9px;
                text-decoration: none;
                font-weight: bold;
            }
            .history {
                background: #d4af37;
                color: #101010;
            }
            .home {
                border: 1px solid #d4af37;
                color: #d4af37;
            }
        </style>
    </head>
    <body>
        <div class="box">
            <div class="header">
                <h2>HONOR</h2>
                <p>DATA & AIRTIME</p>
                <h3>DEMO DASHBOARD</h3>
            </div>

            <p class="notice">
                Testing dashboard only. These figures represent temporary
                demo orders, not real sales or payments.
            </p>

            <div class="stat">
                <p>TOTAL DEMO ORDERS</p>
                <h2>{{ total_orders }}</h2>
            </div>

            <div class="stat">
                <p>AIRTIME TEST ORDERS</p>
                <h2>{{ airtime_orders }}</h2>
            </div>

            <div class="stat">
                <p>DATA TEST ORDERS</p>
                <h2>{{ data_orders }}</h2>
            </div>

            <div class="stat">
                <p>TOTAL DEMO ORDER VALUE</p>
                <h2>₦{{ "%.2f"|format(total_value) }}</h2>
            </div>

            <h3 style="text-align:center; margin-top:28px;">NETWORK BREAKDOWN</h3>

            <div class="stat">
                <p>MTN DEMO ORDERS</p>
                <h2>{{ mtn_orders }}</h2>
            </div>
            <div class="stat">
                <p>AIRTEL DEMO ORDERS</p>
                <h2>{{ airtel_orders }}</h2>
            </div>
            <div class="stat">
                <p>GLO DEMO ORDERS</p>
                <h2>{{ glo_orders }}</h2>
            </div>
            <div class="stat">
                <p>9MOBILE DEMO ORDERS</p>
                <h2>{{ nine_mobile_orders }}</h2>
            </div>

            <h3 style="text-align:center; margin-top:28px;">RECENT DEMO ORDERS</h3>

            {% if recent_orders %}
                {% for order in recent_orders %}
                    <div class="stat">
                        <p><strong>{{ order.order_id }}</strong></p>
                        <p>{{ order.service }} - {{ order.network }}</p>
                        <p>Amount: ₦{{ order.amount }}</p>
                        <p>Date: {{ order.created_at }}</p>
                    </div>
                {% endfor %}
            {% else %}
                <div class="stat">
                    <p>No demo orders yet.</p>
                </div>
            {% endif %}

            <div class="links">
                <a class="history" href="/order-history">VIEW DEMO ORDER HISTORY</a>
                <a class="home" href="/">RETURN TO HOME</a>
            </div>
        </div>
    </body>
    </html>
    """, total_orders=total_orders,
         airtime_orders=airtime_orders,
         data_orders=data_orders,
         total_value=total_value,
         mtn_orders=mtn_orders,
         airtel_orders=airtel_orders,
         glo_orders=glo_orders,
         nine_mobile_orders=nine_mobile_orders,
         recent_orders=recent_orders)


@app.route("/order-history")
def order_history():
    all_orders = get_orders()
    search_query = request.args.get("search", "").strip()
    date_query = request.args.get("date", "").strip()
    network_query = request.args.get("network", "").strip()
    service_query = request.args.get("service", "").strip()

    if network_query not in ["", "MTN", "Airtel", "Glo", "9mobile"]:
        network_query = ""

    if service_query not in ["", "Airtime", "Data"]:
        service_query = ""

    demo_orders = [
        order for order in all_orders
        if (not search_query or search_query.lower() in str(order["order_id"]).lower())
        and (not date_query or str(order["created_at"])[:10] == date_query)
        and (not network_query or str(order["network"]).lower() == network_query.lower())
        and (not service_query or str(order["service"]).lower() == service_query.lower())
    ]

    per_page = 5
    total_orders = len(demo_orders)
    total_pages = max(1, (total_orders + per_page - 1) // per_page)

    try:
        page = int(request.args.get("page", 1))
    except ValueError:
        page = 1

    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    orders_page = demo_orders[start:start + per_page]

    showing_from = start + 1 if total_orders > 0 else 0
    showing_to = start + len(orders_page)

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>HONOR VTU - Demo History</title>
        <style>
            * { box-sizing: border-box; }
            body {
                background: #101010;
                color: #d4af37;
                font-family: Arial, sans-serif;
                padding: 20px;
                margin: 0;
            }
            .box {
                max-width: 600px;
                margin: 25px auto;
                padding: 24px;
                border: 1px solid #d4af37;
                border-radius: 16px;
                background: #181818;
                box-shadow: 0 5px 20px rgba(212,175,55,0.12);
            }
            .brand {
                text-align: center;
                border-bottom: 1px solid #554719;
                padding-bottom: 18px;
                margin-bottom: 20px;
            }
            .brand h2 {
                margin: 0 0 8px;
                letter-spacing: 2px;
            }
            .notice {
                color: #fff;
                background: #292515;
                border: 1px solid #806b25;
                border-radius: 9px;
                padding: 12px;
                font-size: 13px;
                line-height: 1.5;
            }
            .order {
                background: #202020;
                border: 1px solid #554719;
                border-radius: 12px;
                padding: 16px;
                margin: 16px 0;
            }
            .order h3 {
                color: #d4af37;
                margin-top: 0;
            }
            .order p {
                color: #fff;
                margin: 10px 0;
                font-size: 14px;
                overflow-wrap: anywhere;
            }
            .amount {
                color: #d4af37 !important;
                font-size: 18px !important;
                font-weight: bold;
            }
            .home-link {
                display: block;
                text-align: center;
                color: #101010;
                background: #d4af37;
                padding: 13px;
                border-radius: 9px;
                text-decoration: none;
                font-weight: bold;
                margin-top: 22px;
            }
            .empty {
                color: white;
                text-align: center;
                padding: 25px 5px;
            }
        </style>
    </head>
    <body>
        <div class="box">
            <div class="brand">
                <h2>HONOR</h2>
                <div>DATA & AIRTIME</div>
                <p>DEMO ORDER HISTORY</p>
            </div>

            <div class="notice">
                Demo records only. No real purchases or payments are made.
                Phone numbers are masked for privacy.
            </div>

            <form method="GET" action="/order-history" style="margin-top:18px;">
                <input type="text" name="search" value="{{ search_query }}"
                       placeholder="Search by Order ID"
                       style="width:100%; padding:13px; border-radius:8px;
                       border:1px solid #d4af37; background:#202020;
                       color:white; box-sizing:border-box;">

                <input type="date" name="date" value="{{ date_query }}"
                       style="width:100%; padding:13px; margin-top:10px;
                       border-radius:8px; border:1px solid #d4af37;
                       background:#202020; color:white; box-sizing:border-box;">

                <select name="network"
                        style="width:100%; padding:13px; margin-top:10px;
                        border-radius:8px; border:1px solid #d4af37;
                        background:#202020; color:white; box-sizing:border-box;">
                    <option value="" {% if not network_query %}selected{% endif %}>
                        All Networks
                    </option>
                    <option value="MTN" {% if network_query == "MTN" %}selected{% endif %}>MTN</option>
                    <option value="Airtel" {% if network_query == "Airtel" %}selected{% endif %}>Airtel</option>
                    <option value="Glo" {% if network_query == "Glo" %}selected{% endif %}>Glo</option>
                    <option value="9mobile" {% if network_query == "9mobile" %}selected{% endif %}>9mobile</option>
                </select>

                <select name="service"
                        style="width:100%; padding:13px; margin-top:10px;
                        border-radius:8px; border:1px solid #d4af37;
                        background:#202020; color:white; box-sizing:border-box;">
                    <option value="" {% if not service_query %}selected{% endif %}>
                        All Services
                    </option>
                    <option value="Airtime" {% if service_query == "Airtime" %}selected{% endif %}>Airtime</option>
                    <option value="Data" {% if service_query == "Data" %}selected{% endif %}>Data</option>
                </select>

                <button type="submit"
                        style="width:100%; padding:13px; margin-top:10px;
                        background:#d4af37; color:#101010; border:0;
                        border-radius:8px; font-weight:bold;">
                    SEARCH ORDERS
                </button>
            </form>

            {% if orders %}
                <p style="color:#fff; text-align:center; font-size:13px;
                          margin:18px 0;">
                    Showing {{ showing_from }}–{{ showing_to }}
                    of {{ total_orders }} orders
                </p>
                {% for order in orders %}
                    <div class="order">
                        <h3>{{ order.order_id }}</h3>
                        <p>Service: {{ order.service }}</p>
                        <p>Network: {{ order.network }}</p>
                        <p>Phone: {{ order.phone }}</p>
                        <p>Bundle: {{ order.bundle }}</p>
                        <p class="amount">Amount: ₦{{ order.amount }}</p>
                        <p>Date: {{ order.created_at }}</p>
                    </div>
                {% endfor %}
            {% else %}
                <div class="empty">
                    {% if search_query or date_query or network_query or service_query %}
                        <h3>No matching orders found</h3>
                        <p>Try changing your search, date, network, or service filter.</p>
                    {% else %}
                        <h3>No demo orders yet</h3>
                        <p>Your test orders will appear here.</p>
                    {% endif %}
                </div>
            {% endif %}

            {% if total_pages > 1 %}
                <div style="display:flex; justify-content:space-between;
                            align-items:center; gap:10px; margin-top:20px;">
                    {% if page > 1 %}
                        <a href="{{ url_for('order_history', page=page-1, search=search_query, date=date_query, network=network_query, service=service_query) }}"
                           style="background:#d4af37; color:#101010; padding:11px;
                           border-radius:8px; text-decoration:none; font-weight:bold;">
                            PREVIOUS
                        </a>
                    {% else %}
                        <span style="color:#777;">PREVIOUS</span>
                    {% endif %}

                    <span style="color:white;">Page {{ page }} of {{ total_pages }}</span>

                    {% if page < total_pages %}
                        <a href="{{ url_for('order_history', page=page+1, search=search_query, date=date_query, network=network_query, service=service_query) }}"
                           style="background:#d4af37; color:#101010; padding:11px;
                           border-radius:8px; text-decoration:none; font-weight:bold;">
                            NEXT
                        </a>
                    {% else %}
                        <span style="color:#777;">NEXT</span>
                    {% endif %}
                </div>
            {% endif %}

            <a class="home-link" href="/">RETURN TO HOME</a>
        </div>
    </body>
    </html>
    """, orders=orders_page, search_query=search_query,
         date_query=date_query, network_query=network_query, service_query=service_query, page=page, total_pages=total_pages,
         showing_from=showing_from, showing_to=showing_to,
         total_orders=total_orders)


@app.route("/sandbox-request-id")
def sandbox_request_id_page():
    request_id = generate_sandbox_request_id()

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>HONOR VTU - Sandbox Request ID</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {
                background: #101010;
                color: white;
                font-family: Arial, sans-serif;
                text-align: center;
                padding: 35px 15px;
            }
            .container {
                max-width: 450px;
                margin: 35px auto;
                padding: 25px;
                border: 1px solid #d4af37;
                border-radius: 12px;
            }
            h2 { color: #d4af37; }
            .request-id {
                background: #292515;
                color: #d4af37;
                padding: 16px;
                border-radius: 8px;
                overflow-wrap: anywhere;
                font-size: 19px;
                font-weight: bold;
            }
            a {
                display: inline-block;
                margin: 12px 5px;
                padding: 12px 18px;
                background: #d4af37;
                color: #101010;
                text-decoration: none;
                border-radius: 7px;
                font-weight: bold;
            }
            .note { color: #bbb; font-size: 13px; }
        </style>
    </head>
    <body>
        <div class="container">
            <h2>HONOR VTU</h2>
            <h3>Sandbox Request ID Generator</h3>
            <p>Your generated reference ID:</p>
            <div class="request-id" id="requestId">{{ request_id }}</div>
            <p>Length: {{ request_id|length }} characters</p>

            <button onclick="copyRequestId()"
                style="background:#d4af37; color:#101010;
                padding:12px 18px; border:0; border-radius:7px;
                font-weight:bold; margin:10px; cursor:pointer;">
                COPY REQUEST ID
            </button>

            <p id="copyMessage" class="note"></p>

            <a href="/sandbox-request-id">GENERATE ANOTHER ID</a>
            <a href="/">RETURN HOME</a>
            <p class="note">
                Sandbox utility only. This page does not submit transactions
                or make purchases.
            </p>
        </div>
        <script>
            function copyRequestId() {
                const requestId = document.getElementById("requestId").textContent.trim();
                const message = document.getElementById("copyMessage");

                navigator.clipboard.writeText(requestId)
                    .then(() => {
                        message.textContent = "COPIED SUCCESSFULLY!";
                    })
                    .catch(() => {
                        message.textContent = "Copy unavailable. Please select and copy the ID manually.";
                    });
            }
        </script>
    </body>
    </html>
    """, request_id=request_id)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
