from flask import Flask, render_template, request
import os
import requests
app = Flask(__name__)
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
    phone = request.form.get("phone")
    amount = request.form.get("amount")

    if service not in ["Airtime", "Data"]:
        return "Invalid service"

    if network not in ["MTN", "Airtel", "Glo", "9mobile"]:
        return "Invalid network"

    if not phone.isdigit() or len(phone) != 11:
        return "Invalid phone number"

    return "Demo order received! No purchase made."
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
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
