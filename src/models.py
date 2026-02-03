from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.sql import func
from sqlalchemy import CheckConstraint, UniqueConstraint

db = SQLAlchemy()


class User(db.Model):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)

    email = db.Column(db.String(120), unique=True, nullable=False)
    username = db.Column(db.String(60), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    favorites = db.relationship(
        "Favorite",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy=True
    )

    def __repr__(self):
        return f"<User {self.id} {self.email}>"

    def serialize(self):
        return {
            "id": self.id,
            "email": self.email,
            "username": self.username,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class Planet(db.Model):
    __tablename__ = "planet"

    id = db.Column(db.Integer, primary_key=True)

    # SWAPI id as a string (React Reading List uses uid; numeric values still work)
    uid = db.Column(db.String(40), unique=True, nullable=False)

    name = db.Column(db.String(120), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    favorites = db.relationship("Favorite", back_populates="planet", lazy=True)

    def __repr__(self):
        return f"<Planet {self.id} uid={self.uid} name={self.name}>"

    def serialize(self):
        return {"id": self.id, "uid": self.uid, "name": self.name}


class People(db.Model):
    __tablename__ = "people"

    id = db.Column(db.Integer, primary_key=True)
    uid = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    favorites = db.relationship("Favorite", back_populates="people", lazy=True)

    def __repr__(self):
        return f"<People {self.id} uid={self.uid} name={self.name}>"

    def serialize(self):
        return {"id": self.id, "uid": self.uid, "name": self.name}


class Favorite(db.Model):
    """
    A favorite points to exactly ONE target:
    - planet_id OR people_id
    """
    __tablename__ = "favorite"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    user = db.relationship("User", back_populates="favorites")

    planet_id = db.Column(db.Integer, db.ForeignKey("planet.id"), nullable=True)
    planet = db.relationship("Planet", back_populates="favorites")

    people_id = db.Column(db.Integer, db.ForeignKey("people.id"), nullable=True)
    people = db.relationship("People", back_populates="favorites")

    created_at = db.Column(db.DateTime, nullable=False, server_default=func.now())

    __table_args__ = (
        CheckConstraint(
            "(planet_id IS NOT NULL AND people_id IS NULL) OR "
            "(planet_id IS NULL AND people_id IS NOT NULL)",
            name="ck_favorite_exactly_one_target",
        ),
        UniqueConstraint("user_id", "planet_id", name="uq_user_planet_favorite"),
        UniqueConstraint("user_id", "people_id", name="uq_user_people_favorite"),
    )

    def __repr__(self):
        return f"<Favorite {self.id} user_id={self.user_id} planet_id={self.planet_id} people_id={self.people_id}>"

    def serialize(self):
        # Front-end friendly format
        if self.planet_id and self.planet:
            return {"id": self.id, "type": "planet", "uid": self.planet.uid, "name": self.planet.name}
        if self.people_id and self.people:
            return {"id": self.id, "type": "people", "uid": self.people.uid, "name": self.people.name}
        return {"id": self.id, "type": "unknown"}
