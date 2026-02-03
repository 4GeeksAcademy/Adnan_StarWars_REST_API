import os
from flask import Flask, request, jsonify
from flask_migrate import Migrate
from flask_cors import CORS

from utils import APIException, generate_sitemap
from admin import setup_admin
from models import db, User, Planet, People, Favorite

app = Flask(__name__)
app.url_map.strict_slashes = False

# DB config

db_url = os.getenv("DATABASE_URL")
if db_url:
   
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url.replace("postgres://", "postgresql://")
else:
    # fallback
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:////tmp/test.db"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.getenv("FLASK_APP_KEY", "any key works")

Migrate(app, db)
db.init_app(app)
CORS(app)
setup_admin(app)


# Errors + Sitemap

@app.errorhandler(APIException)
def handle_invalid_usage(error):
    return jsonify(error.to_dict()), error.status_code


@app.route("/")
def sitemap():
    return generate_sitemap(app)



# Helpers

def get_current_user_id() -> int:
    """
    No auth yet. Frontend sends X-User-Id header.
    If missing or invalid, defaults to 1.
    """
    header_val = request.headers.get("X-User-Id", "1")
    try:
        return int(header_val)
    except ValueError:
        return 1


def require_user(user_id: int):
    """
    Project note: users are created via Flask Admin (no auth yet).
    So we DO NOT auto-create users here.
    """
    user = User.query.get(user_id)
    if not user:
        return None
    return user


def upsert_planet(uid: str, name: str | None):
    planet = Planet.query.filter_by(uid=str(uid)).first()
    if not planet:
        planet = Planet(uid=str(uid), name=name)
        db.session.add(planet)
        db.session.flush()  # assigns planet.id
    else:
        if (not planet.name) and name:
            planet.name = name
            db.session.flush()
    return planet


def upsert_people(uid: str, name: str | None):
    person = People.query.filter_by(uid=str(uid)).first()
    if not person:
        person = People(uid=str(uid), name=name)
        db.session.add(person)
        db.session.flush()
    else:
        if (not person.name) and name:
            person.name = name
            db.session.flush()
    return person



# Favorites endpoints (for Reading List integration)

@app.route("/users/favorites", methods=["GET"])
def get_my_favorites():
    user_id = get_current_user_id()
    user = require_user(user_id)
    if not user:
        return jsonify({"msg": "User not found. Create a user in Flask Admin first.", "user_id": user_id}), 404

    favorites = Favorite.query.filter_by(user_id=user_id).order_by(Favorite.created_at.desc()).all()
    return jsonify([f.serialize() for f in favorites]), 200


@app.route("/favorite/planet/<string:uid>", methods=["POST"])
def add_favorite_planet(uid):
    user_id = get_current_user_id()
    user = require_user(user_id)
    if not user:
        return jsonify({"msg": "User not found. Create a user in Flask Admin first.", "user_id": user_id}), 404

    body = request.get_json(silent=True) or {}
    name = body.get("name")

    planet = upsert_planet(uid, name)

    existing = Favorite.query.filter_by(user_id=user_id, planet_id=planet.id).first()
    if existing:
        return jsonify(existing.serialize()), 200

    fav = Favorite(user_id=user_id, planet_id=planet.id)
    db.session.add(fav)
    db.session.commit()
    return jsonify(fav.serialize()), 201


@app.route("/favorite/planet/<string:uid>", methods=["DELETE"])
def delete_favorite_planet(uid):
    user_id = get_current_user_id()
    user = require_user(user_id)
    if not user:
        return jsonify({"msg": "User not found. Create a user in Flask Admin first.", "user_id": user_id}), 404

    planet = Planet.query.filter_by(uid=str(uid)).first()
    if not planet:
        return jsonify({"msg": "Planet not found"}), 404

    fav = Favorite.query.filter_by(user_id=user_id, planet_id=planet.id).first()
    if not fav:
        return jsonify({"msg": "Favorite not found"}), 404

    db.session.delete(fav)
    db.session.commit()
    return jsonify({"msg": "Deleted"}), 200


@app.route("/favorite/people/<string:uid>", methods=["POST"])
def add_favorite_people(uid):
    user_id = get_current_user_id()
    user = require_user(user_id)
    if not user:
        return jsonify({"msg": "User not found. Create a user in Flask Admin first.", "user_id": user_id}), 404

    body = request.get_json(silent=True) or {}
    name = body.get("name")

    person = upsert_people(uid, name)

    existing = Favorite.query.filter_by(user_id=user_id, people_id=person.id).first()
    if existing:
        return jsonify(existing.serialize()), 200

    fav = Favorite(user_id=user_id, people_id=person.id)
    db.session.add(fav)
    db.session.commit()
    return jsonify(fav.serialize()), 201


@app.route("/favorite/people/<string:uid>", methods=["DELETE"])
def delete_favorite_people(uid):
    user_id = get_current_user_id()
    user = require_user(user_id)
    if not user:
        return jsonify({"msg": "User not found. Create a user in Flask Admin first.", "user_id": user_id}), 404

    person = People.query.filter_by(uid=str(uid)).first()
    if not person:
        return jsonify({"msg": "People not found"}), 404

    fav = Favorite.query.filter_by(user_id=user_id, people_id=person.id).first()
    if not fav:
        return jsonify({"msg": "Favorite not found"}), 404

    db.session.delete(fav)
    db.session.commit()
    return jsonify({"msg": "Deleted"}), 200


# CRUD for Planets

@app.route("/planets", methods=["GET"])
def list_planets():
    planets = Planet.query.order_by(Planet.id.asc()).all()
    return jsonify([p.serialize() for p in planets]), 200


@app.route("/planets/<string:uid>", methods=["GET"])
def get_planet(uid):
    planet = Planet.query.filter_by(uid=str(uid)).first()
    if not planet:
        return jsonify({"msg": "Planet not found"}), 404
    return jsonify(planet.serialize()), 200


@app.route("/planets", methods=["POST"])
def create_planet():
    body = request.get_json(silent=True) or {}
    uid = body.get("uid")
    name = body.get("name")

    if not uid:
        return jsonify({"msg": "Missing uid"}), 400

    existing = Planet.query.filter_by(uid=str(uid)).first()
    if existing:
        return jsonify({"msg": "Planet with this uid already exists"}), 409

    planet = Planet(uid=str(uid), name=name)
    db.session.add(planet)
    db.session.commit()
    return jsonify(planet.serialize()), 201


@app.route("/planets/<string:uid>", methods=["PUT"])
def update_planet(uid):
    body = request.get_json(silent=True) or {}
    planet = Planet.query.filter_by(uid=str(uid)).first()
    if not planet:
        return jsonify({"msg": "Planet not found"}), 404

    if "name" in body:
        planet.name = body["name"]

    db.session.commit()
    return jsonify(planet.serialize()), 200


@app.route("/planets/<string:uid>", methods=["DELETE"])
def delete_planet(uid):
    planet = Planet.query.filter_by(uid=str(uid)).first()
    if not planet:
        return jsonify({"msg": "Planet not found"}), 404

    # Remove related favorites first (FK safety)
    Favorite.query.filter_by(planet_id=planet.id).delete(synchronize_session=False)

    db.session.delete(planet)
    db.session.commit()
    return jsonify({"msg": "Deleted"}), 200



# CRUD for People

@app.route("/people", methods=["GET"])
def list_people():
    people = People.query.order_by(People.id.asc()).all()
    return jsonify([p.serialize() for p in people]), 200


@app.route("/people/<string:uid>", methods=["GET"])
def get_person(uid):
    person = People.query.filter_by(uid=str(uid)).first()
    if not person:
        return jsonify({"msg": "People not found"}), 404
    return jsonify(person.serialize()), 200


@app.route("/people", methods=["POST"])
def create_person():
    body = request.get_json(silent=True) or {}
    uid = body.get("uid")
    name = body.get("name")

    if not uid:
        return jsonify({"msg": "Missing uid"}), 400

    existing = People.query.filter_by(uid=str(uid)).first()
    if existing:
        return jsonify({"msg": "People with this uid already exists"}), 409

    person = People(uid=str(uid), name=name)
    db.session.add(person)
    db.session.commit()
    return jsonify(person.serialize()), 201


@app.route("/people/<string:uid>", methods=["PUT"])
def update_person(uid):
    body = request.get_json(silent=True) or {}
    person = People.query.filter_by(uid=str(uid)).first()
    if not person:
        return jsonify({"msg": "People not found"}), 404

    if "name" in body:
        person.name = body["name"]

    db.session.commit()
    return jsonify(person.serialize()), 200


@app.route("/people/<string:uid>", methods=["DELETE"])
def delete_person(uid):
    person = People.query.filter_by(uid=str(uid)).first()
    if not person:
        return jsonify({"msg": "People not found"}), 404

    Favorite.query.filter_by(people_id=person.id).delete(synchronize_session=False)

    db.session.delete(person)
    db.session.commit()
    return jsonify({"msg": "Deleted"}), 200


if __name__ == "__main__":
   
    app.run(host="0.0.0.0", port=3000, debug=True)


# -------------------------
# Generate ER diagram
# -------------------------
if __name__ == "__main__":
    import os
    from eralchemy2 import render_er

    # always output to repo root (even if you run the file from /src)
    ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_path = os.path.join(ROOT_DIR, "diagram.png")

    try:
        render_er(db.Model, out_path)
        print(f"✅ diagram generated at: {out_path}")
    except Exception as e:
        print("❌ diagram generation failed:", e)
