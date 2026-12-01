from flask import Flask, render_template, request

app = Flask(__name__)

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

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
