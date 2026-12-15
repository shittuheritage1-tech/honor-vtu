from flask import Flask, render_template, render_template_string, request
import os
import requests
from datetime import datetime
app = Flask(__name__)
demo_orders = []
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

    masked_phone = phone[:3] + "****" + phone[-4:]
    bundle = data_plan if service == "Data" else "Not applicable"

    order_record = {
        "order_id": f"DEMO-{len(demo_orders) + 1:04d}",
        "service": service,
        "network": network,
        "phone": masked_phone,
        "bundle": bundle,
        "amount": f"{amount_value:.2f}",
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    demo_orders.insert(0, order_record)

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

@app.route("/order-history")
def order_history():
    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>HONOR VTU - Demo History</title>
        <style>
            body {
                background: #101010;
                color: #d4af37;
                font-family: Arial;
                padding: 20px;
            }
            .box {
                max-width: 600px;
                margin: 20px auto;
                padding: 20px;
                border: 1px solid #d4af37;
                border-radius: 12px;
            }
            .order {
                border-bottom: 1px solid #555;
                padding: 12px 0;
            }
            p { color: white; }
            a { color: #d4af37; }
        </style>
    </head>
    <body>
        <div class="box">
            <h2>HONOR DATA & AIRTIME</h2>
            <h3>Demo Order History</h3>
            <p>No real purchases or payments are recorded here.</p>

            {% if orders %}
                {% for order in orders %}
                    <div class="order">
                        <h3>{{ order.order_id }}</h3>
                        <p>Service: {{ order.service }}</p>
                        <p>Network: {{ order.network }}</p>
                        <p>Phone: {{ order.phone }}</p>
                        <p>Bundle: {{ order.bundle }}</p>
                        <p>Amount: ₦{{ order.amount }}</p>
                        <p>Date: {{ order.created_at }}</p>
                    </div>
                {% endfor %}
            {% else %}
                <p>No demo orders yet.</p>
            {% endif %}

            <a href="/">Return to Home</a>
        </div>
    </body>
    </html>
    """, orders=demo_orders)

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
