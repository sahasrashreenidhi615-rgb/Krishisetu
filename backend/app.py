import os

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from dotenv import load_dotenv
from groq import Groq

from config import Config
from db import DBConnectionError, get_db_connection
from routes import register_blueprints
from routes.auth import auth_bp
from routes.recommendation import recommendation_bp

load_dotenv()

_groq_api_key = os.getenv("GROQ_API_KEY")
client = Groq(api_key=_groq_api_key) if _groq_api_key else None


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    app.secret_key = "super-secret-key"
    CORS(app, supports_credentials=True)

    # Register blueprints
    register_blueprints(app)
    if "auth" not in app.blueprints:
        app.register_blueprint(auth_bp, url_prefix="/auth")
    if "recommendation" not in app.blueprints:
        app.register_blueprint(recommendation_bp)

    # =========================
    # CHATBOT API (FULLY FIXED)
    # =========================
    @app.route("/api/chatbot", methods=["POST"])
    def chatbot():
        data = request.json or {}
        user_message = data.get("message")

        try:
            if client is None:
                raise RuntimeError("GROQ_API_KEY not set")

            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are an agriculture expert. "
                            "Give short, clear answers using bullet points."
                        ),
                    },
                    {"role": "user", "content": user_message},
                ],
            )

            reply = response.choices[0].message.content.strip()
            reply = reply.replace("\n", "<br>")

            # ✅ SMART CONFIDENCE
            confidence = "high"

            if any(word in user_message.lower() for word in ["asdf", "random", "test", "qwerty"]):
                confidence = "low"

            if "not sure" in reply.lower() or "provide more details" in reply.lower():
                confidence = "low"

            escalated = False

            # ✅ AUTO ESCALATION
            if confidence == "low":
                conn = get_db_connection()
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO expert_queries (farmer_id,query_text, status) VALUES (%s, %s,'pending')",
                        (1,user_message,)
                    )
                    conn.commit()

                escalated = True
            

            return jsonify({
                "reply": reply,
                "confidence": confidence,
                "escalated": escalated
            })

        except Exception as e:
            return jsonify({
                "success": False,
                "error": str(e)
            }), 500

    # =========================
    # GET EXPERT QUERIES
    # =========================
    @app.route("/api/expert/queries", methods=["GET"])
    def get_queries():
        try:
            conn = get_db_connection()
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM expert_queries ORDER BY created_at DESC")
                data = cur.fetchall()

            return jsonify({"success": True, "data": data})

        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 500

    # =========================
    # EXPERT RESPONSE
    # =========================
    @app.route("/api/expert/respond", methods=["POST"])
    def expert_respond():
        try:
            data = request.json or {}
            query_id = data.get("query_id")
            reply = data.get("reply")

            if not query_id or not reply:
                return jsonify({"success": False, "message": "Missing data"}), 400

            conn = get_db_connection()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE expert_queries
                    SET expert_response = %s,
                        status = 'Answered'
                    WHERE query_id = %s
                    """,
                    (reply, query_id),
                )
                conn.commit()

            return jsonify({
                "success": True,
                "message": "Reply saved successfully"
            })

        except Exception as e:
            return jsonify({
                "success": False,
                "message": str(e)
            }), 500

    # =========================
    # ROOT
    # =========================
    @app.get("/")
    def root():
        return jsonify({"success": True, "message": "Backend running"}), 200

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)