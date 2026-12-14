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
@app.route("/vtpass-test")
def vtpass_test():
    if not VTPASS_API_KEY or not VTPASS_PUBLIC_KEY:
        return "Sandbox credentials are missing"

    try:
        response = requests.get(
            VTPASS_BASE_URL + "/service-categories",
            headers={
                "api-key": VTPASS_API_KEY,
                "public-key": VTPASS_PUBLIC_KEY
            },
            timeout=15
        )

        return f"VTpass Sandbox responded. Status: {response.status_code}"

    except requests.RequestException:
        return "Could not connect to VTpass Sandbox"
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
