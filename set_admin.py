from app import app
from models import db, User

with app.app_context():

    email = input("Enter registered email: ")

    user = User.query.filter_by(email=email).first()

    if user:

        user.role = 'admin'

        db.session.commit()

        print("User successfully promoted to admin!")

    else:

        print("User not found. Register first.")