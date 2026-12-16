from flask import Flask, render_template, jsonify, request

app = Flask(__name__)

buses = [
    {"id": 1, "number": "KA09-1001", "route": "Mysuru - Bengaluru", "status": "On Time", "crowd": "Low"},
    {"id": 2, "number": "KA09-1002", "route": "Mysuru - Mandya", "status": "Delayed", "crowd": "High"},
    {"id": 3, "number": "KA09-1003", "route": "Mysuru - Nanjangud", "status": "On Time", "crowd": "Medium"}
]

@app.route("/")
def home():
    return render_template("index.html", buses=buses)

@app.route("/api/buses")
def get_buses():
    return jsonify(buses)

@app.route("/api/buses/<int:bus_id>", methods=["PUT"])
def update_bus(bus_id):
    bus = next((b for b in buses if b["id"] == bus_id), None)

    if bus is None:
        return jsonify({"error": "Bus not found"}), 404

    data = request.get_json(silent=True) or {}

    if "status" in data:
        if data["status"] not in ["On Time", "Delayed"]:
            return jsonify({"error": "Invalid status"}), 400
        bus["status"] = data["status"]

    if "crowd" in data:
        if data["crowd"] not in ["Low", "Medium", "High"]:
            return jsonify({"error": "Invalid crowd level"}), 400
        bus["crowd"] = data["crowd"]

    return jsonify(bus)

if __name__ == "__main__":
    app.run(debug=True)
