from flask import Flask, request, jsonify
from agentic_dpk import run_query

app = Flask(__name__)

@app.route("/")
def home():
    return "AI Agent DPK API is running!"

@app.route("/api/ask", methods=["POST"])
def ask():
    data = request.get_json()
    user_input = data.get("question", "")
    result = run_query(user_input)
    return jsonify({"answer": result})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
