from flask import Flask, jsonify
from flask_cors import CORS

from config import Config
from db import DBConnectionError, get_db_connection
from routes import register_blueprints

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    app.secret_key = "super-secret-key"
    CORS(app, supports_credentials=True)



    # Required order: config → init (DB is lazy) → blueprints
    register_blueprints(app)

    @app.get("/")
    def root():
        return jsonify({"success": True, "message": "AI Based Agriculture System Backend"}), 200

    @app.get("/test-db")
    def test_db():
        try:
            conn = get_db_connection()
            if conn is None:
                raise DBConnectionError("DB connection is None (unexpected)")
            with conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok")
                row = cur.fetchone()
            return jsonify({"success": True, "message": "DB connected", "data": row}), 200
        except DBConnectionError as e:
            print(f"[DB] Connection failed: {e}")
            return jsonify({"success": False, "message": "DB connection failed", "detail": str(e)}), 500
        except Exception as e:
            print(f"[DB] Unexpected error: {e}")
            return jsonify({"success": False, "message": "Unexpected error", "detail": str(e)}), 500

    @app.errorhandler(404)
    def not_found(_e):
        return jsonify({"success": False, "message": "Not found"}), 404

    @app.errorhandler(405)
    def method_not_allowed(_e):
        return jsonify({"success": False, "message": "Method not allowed"}), 405

    @app.errorhandler(500)
    def internal_error(_e):
        return jsonify({"success": False, "message": "Internal server error"}), 500

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="127.0.0.1", port=5000, debug=True)

