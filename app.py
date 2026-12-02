
from werkzeug.utils import secure_filename
from PIL import Image
import uuid

from flask import Flask, render_template, redirect, url_for, request, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from forms import LoginForm
from models import db, User, Student
import os

app = Flask(__name__, instance_relative_config=True)

print("APP LOCATION:", app.root_path)
print("TEMPLATE LOCATION:", app.template_folder)
print("TEMPLATE PATH:", app.jinja_loader.searchpath)

app.config['SECRET_KEY'] = 'my-secret-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path, 'app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.route('/')
def home():
    return render_template('home.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')



@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        print("REGISTER BUTTON CLICKED!")


        if not email or not password:
            print("Validation failed.")
            flash("Please fill in all fields.")
            return redirect(url_for('register'))

        print("Form submitted!")

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("Email already registered.")
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(password)

        new_user = User(
    email=email,
    password=hashed_password,
    role='viewer'
    )

        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful!")
        return redirect(url_for('login'))

    return render_template('register.html')



@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()

    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()

        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash("Logged in successfully.")
            return redirect(url_for('students'))
        else:
            flash("Invalid email or password.")


    return render_template('login.html', form=form)



@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for('home'))


@app.route('/students')
@login_required
def students():
    student_list = Student.query.all()

    return render_template(
        'students.html',
        students=student_list
    )


@app.route('/add-student', methods=['POST'])
@login_required
def add_student():

    if current_user.role != 'admin':
        flash('Access denied! Admin only.')
        return redirect(url_for('students'))

    name = request.form['name']
    email = request.form['email']

    existing_student = Student.query.filter_by(
        email=email
    ).first()

    if existing_student:
        flash('Student email already exists.')
        return redirect(url_for('students'))

    student = Student(
        full_name=name,
        email=email
    )

    db.session.add(student)
    db.session.commit()

    flash('Student successfully added!')

    return redirect(url_for('students'))


@app.route('/delete-student/<int:id>')
@login_required
def delete_student(id):

    if current_user.role != 'admin':
        flash('Access denied! Admin only.')
        return redirect(url_for('students'))

    student = Student.query.get_or_404(id)

    db.session.delete(student)
    db.session.commit()

    flash('Student successfully deleted!')

    return redirect(url_for('students'))

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():

    if request.method == 'POST':

        display_name = request.form['display_name']
        image = request.files.get('profile_image')

        if image and image.filename:

            filename = secure_filename(image.filename)

            allowed_extensions = {'jpg', 'jpeg', 'png'}

            if '.' not in filename:
                flash('Invalid image filename.')
                return redirect(url_for('profile'))

            extension = filename.rsplit('.', 1)[-1].lower()

            if extension not in allowed_extensions:
                flash('Only JPG, JPEG, and PNG files are allowed.')
                return redirect(url_for('profile'))

            try:
                image_data = Image.open(image.stream)

                expected_format = {
                    'jpg': 'JPEG',
                    'jpeg': 'JPEG',
                    'png': 'PNG'
                }

                if image_data.format != expected_format[extension]:
                    flash('Invalid image format.')
                    return redirect(url_for('profile'))

                image_data.verify()

            except Exception:
                flash('Uploaded file is not a valid image.')
                return redirect(url_for('profile'))

            image.stream.seek(0)

            new_filename = uuid.uuid4().hex + '.' + extension

            upload_folder = os.path.join(
                app.static_folder,
                'uploads'
            )

            os.makedirs(upload_folder, exist_ok=True)

            image.save(
                os.path.join(upload_folder, new_filename)
            )

            current_user.image_filename = new_filename

        current_user.display_name = display_name

        db.session.commit()

        flash('Profile updated successfully!')

        return redirect(url_for('profile'))

    return render_template(
        'profile.html',
        user=current_user
    )


if __name__ == '__main__':
    os.makedirs(app.instance_path, exist_ok=True)

    with app.app_context():
        db.create_all()

    app.run(debug=True)