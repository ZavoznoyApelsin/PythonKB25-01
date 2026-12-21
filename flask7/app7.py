
import json
import os
import re
import secrets
from datetime import datetime
from functools import wraps

from flask import (
    Flask, flash, redirect, render_template_string,
    session, url_for, abort
)

from flask_wtf import FlaskForm
from werkzeug.security import (
    check_password_hash, generate_password_hash
)

from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, ValidationError


# ==========================================
# CONFIGURATION
# ==========================================

app = Flask(__name__)

os.makedirs(app.instance_path, exist_ok=True)

SECRET_FILE = os.path.join(app.instance_path, "secret_key")
DATA_FILE = os.path.join(app.root_path, "users.json")

# Автоматическая генерация секретного ключа
if not os.path.exists(SECRET_FILE):
    with open(SECRET_FILE, "w", encoding="utf-8") as f:
        f.write(secrets.token_hex(32))

with open(SECRET_FILE, "r", encoding="utf-8") as f:
    app.config["SECRET_KEY"] = f.read().strip()

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ==========================================
# JSON DATABASE
# ==========================================

def load_users():

    if not os.path.exists(DATA_FILE):

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        default_data = {
            "admin": {
                "password_hash": generate_password_hash("Admin123!"),
                "role": "admin",
                "created_at": now,
                "last_login": None
            }
        }

        save_users(default_data)
        return default_data

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_users(users_data):

    temp_file = DATA_FILE + ".tmp"

    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(users_data, f, ensure_ascii=False, indent=4)

    os.replace(temp_file, DATA_FILE)

# ==========================================
# AUTHORIZATION
# ==========================================

def login_required(f):

    @wraps(f)
    def decorated_function(*args, **kwargs):

        if "username" not in session:
            flash(
                "Пожалуйста, авторизуйтесь для доступа к этой странице.",
                "warning"
            )
            return redirect(url_for("login"))

        return f(*args, **kwargs)

    return decorated_function


def admin_required(f):

    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):

        users = load_users()
        username = session["username"]
        user = users.get(username)

        if not user or user.get("role") != "admin":
            abort(403)

        return f(*args, **kwargs)

    return decorated_function


# ==========================================
# VALIDATORS
# ==========================================

def strong_password_check(form, field):

    pwd = field.data

    if len(pwd) < 8:
        raise ValidationError(
            "Пароль должен содержать минимум 8 символов."
        )

    if not re.search(r"[A-ZА-Я]", pwd):
        raise ValidationError(
            "Нужна хотя бы одна заглавная буква."
        )

    if not re.search(r"[a-zа-я]", pwd):
        raise ValidationError(
            "Нужна хотя бы одна строчная буква."
        )

    if not re.search(r"\d", pwd):
        raise ValidationError(
            "Нужна хотя бы одна цифра."
        )

    if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-+=]", pwd):
        raise ValidationError(
            "Нужен хотя бы один специальный символ."
        )


def unique_username_check(form, field):

    users = load_users()

    if field.data.strip() in users:
        raise ValidationError(
            "Пользователь с таким username уже существует."
        )


# ==========================================
# FORMS
# ==========================================

class LoginForm(FlaskForm):

    username = StringField(
        "Имя пользователя",
        validators=[
            DataRequired(message="Введите логин")
        ]
    )

    password = PasswordField(
        "Пароль",
        validators=[
            DataRequired(message="Введите пароль")
        ]
    )

    submit = SubmitField("Войти")


class RegisterUserForm(FlaskForm):

    username = StringField(
        "Новый Username",
        validators=[
            DataRequired(message="Введите username"),
            Length(
                min=3,
                max=30,
                message="Длина от 3 до 30 символов"
            ),
            unique_username_check
        ]
    )

    password = PasswordField(
        "Пароль",
        validators=[
            DataRequired(message="Введите пароль"),
            strong_password_check
        ]
    )

    submit = SubmitField("Зарегистрировать пользователя")

# ==========================================
# BASE HTML
# ==========================================

BASE_HTML = """
<!DOCTYPE html>
<html lang="ru">

<head>
    <meta charset="UTF-8">
    <meta name="viewport"
          content="width=device-width, initial-scale=1">

    <title>{% block title %}User Manager{% endblock %}</title>

    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
          rel="stylesheet">
</head>

<body class="bg-light">

<nav class="navbar navbar-dark bg-dark shadow-sm">
    <div class="container">

        <a class="navbar-brand fw-bold"
           href="{{ url_for('dashboard') if session.get('username') else url_for('login') }}">
            User Manager
        </a>

        {% if session.get('username') %}
            <div class="d-flex align-items-center gap-3">

                <span class="text-white">
                    {{ session.get('username') }}
                </span>

                <a href="{{ url_for('logout') }}"
                   class="btn btn-outline-light btn-sm">
                    Выйти
                </a>

            </div>
        {% endif %}

    </div>
</nav>

<main class="container py-4" style="max-width: 850px;">

    {% with messages = get_flashed_messages(with_categories=true) %}
        {% for category, message in messages %}
            <div class="alert alert-{{ category }} alert-dismissible fade show"
                 role="alert">

                {{ message }}

                <button type="button"
                        class="btn-close"
                        data-bs-dismiss="alert">
                </button>

            </div>
        {% endfor %}
    {% endwith %}

    {% block content %}{% endblock %}

</main>

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js">
</script>

</body>
</html>
"""


# ==========================================
# LOGIN TEMPLATE
# ==========================================

LOGIN_TEMPLATE = BASE_HTML.replace(
    "{% block content %}{% endblock %}",
    """
<div class="row justify-content-center mt-5">

    <div class="col-md-6">

        <div class="card border-0 shadow-sm">

            <div class="card-body p-4">

                <h3 class="text-center mb-4">
                    Авторизация в системе
                </h3>

                <form method="POST">

                    {{ form.hidden_tag() }}

                    <div class="mb-3">

                        {{ form.username.label(class="form-label") }}

                        {{ form.username(
                            class="form-control",
                            placeholder="Введите логин",
                            spellcheck="false",
                            autocomplete="username"
                        ) }}

                        {% for error in form.username.errors %}
                            <div class="text-danger small">
                                {{ error }}
                            </div>
                        {% endfor %}

                    </div>

                    <div class="mb-3">

                        {{ form.password.label(class="form-label") }}

                        {{ form.password(
                            class="form-control",
                            placeholder="Введите пароль",
                            autocomplete="current-password"
                        ) }}

                        {% for error in form.password.errors %}
                            <div class="text-danger small">
                                {{ error }}
                            </div>
                        {% endfor %}

                    </div>

                    {{ form.submit(class="btn btn-primary w-100") }}

                </form>

            </div>

        </div>

    </div>

</div>
"""
)

# ==========================================
# DASHBOARD TEMPLATE
# ==========================================

DASHBOARD_TEMPLATE = BASE_HTML.replace(
    "{% block content %}{% endblock %}",
    """
<div class="d-flex justify-content-between align-items-center mb-4">

    <div>
        <h3 class="mb-1">Панель управления</h3>

        <span class="text-muted">
            Добро пожаловать, {{ current_user }}
        </span>
    </div>

    {% if is_admin %}
        <span class="badge bg-primary fs-6">
            Администратор
        </span>
    {% else %}
        <span class="badge bg-secondary fs-6">
            Пользователь
        </span>
    {% endif %}

</div>

{% if is_admin %}

<div class="card border-0 shadow-sm mb-4">

    <div class="card-body p-4">

        <h5 class="mb-3">Регистрация нового пользователя</h5>

        <form method="POST">

            {{ form.hidden_tag() }}

            <div class="mb-3">

                {{ form.username.label(class="form-label") }}

                {{ form.username(
                    class="form-control",
                    placeholder="Новый Username",
                    autocomplete="off"
                ) }}

                {% for error in form.username.errors %}
                    <div class="text-danger small">{{ error }}</div>
                {% endfor %}

            </div>

            <div class="mb-3">

                {{ form.password.label(class="form-label") }}

                {{ form.password(
                    class="form-control",
                    placeholder="Новый пароль"
                ) }}

                <div class="form-text">
                    Минимум 8 символов, заглавная и строчная буквы,
                    цифра и специальный символ.
                </div>

                {% for error in form.password.errors %}
                    <div class="text-danger small">{{ error }}</div>
                {% endfor %}

            </div>

            {{ form.submit(class="btn btn-primary") }}

        </form>

    </div>

</div>

<div class="card border-0 shadow-sm">

    <div class="card-body p-4">

        <h5 class="mb-3">Зарегистрированные пользователи</h5>

        <div class="table-responsive">

            <table class="table table-hover align-middle">

                <thead class="table-light">
                    <tr>
                        <th>Username</th>
                        <th>Роль</th>
                        <th>Дата регистрации</th>
                        <th>Последняя авторизация</th>
                    </tr>
                </thead>

                <tbody>

                    {% for uname, info in users.items() %}

                    <tr>
                        <td>{{ uname }}</td>

                        <td>
                            {% if info.get('role') == 'admin' %}
                                <span class="badge bg-primary">
                                    Администратор
                                </span>
                            {% else %}
                                <span class="badge bg-secondary">
                                    Пользователь
                                </span>
                            {% endif %}
                        </td>

                        <td>{{ info.get('created_at', '-') }}</td>

                        <td>
                            {{ info.get('last_login') or 'Не входил' }}
                        </td>
                    </tr>

                    {% endfor %}

                </tbody>

            </table>

        </div>

    </div>

</div>

{% else %}

<div class="card border-0 shadow-sm">

    <div class="card-body p-4">

        <h5 class="mb-3">Ваш профиль</h5>

        <p>
            <strong>Логин:</strong> {{ current_user }}
        </p>

        <p>
            <strong>Дата регистрации:</strong>
            {{ user_info.get('created_at', '-') }}
        </p>

        <p class="mb-0">
            <strong>Последний вход:</strong>
            {{ user_info.get('last_login') or 'Не входил' }}
        </p>

    </div>

</div>

{% endif %}
"""
)


# ==========================================
# ROUTES
# ==========================================

@app.route("/", methods=["GET", "POST"])
def login():

    if "username" in session:
        return redirect(url_for("dashboard"))

    form = LoginForm()

    if form.validate_on_submit():

        username = form.username.data.strip()
        password = form.password.data

        users = load_users()
        user = users.get(username)

        if user and check_password_hash(
            user["password_hash"],
            password
        ):

            users[username]["last_login"] = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            save_users(users)

            session.clear()
            session["username"] = username

            flash(
                f"Добро пожаловать, {username}!",
                "success"
            )

            return redirect(url_for("dashboard"))

        flash(
            "Неверное имя пользователя или пароль.",
            "danger"
        )

    return render_template_string(
        LOGIN_TEMPLATE,
        form=form
    )


@app.route("/dashboard", methods=["GET", "POST"])
@login_required
def dashboard():

    users = load_users()

    current_user = session["username"]
    user_info = users.get(current_user, {})

    if not user_info:
        session.clear()
        return redirect(url_for("login"))

    is_admin = (
        current_user == "admin"
        or user_info.get("role") == "admin"
    )

    form = RegisterUserForm()

    if form.validate_on_submit():

        if not is_admin:
            abort(403)

        new_username = form.username.data.strip()

        if new_username in users:
            flash(
                "Пользователь с таким username уже существует.",
                "danger"
            )
            return redirect(url_for("dashboard"))

        hashed_pw = generate_password_hash(
            form.password.data
        )

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        users[new_username] = {
            "password_hash": hashed_pw,
            "role": "user",
            "created_at": now,
            "last_login": None
        }

        save_users(users)

        flash(
            f"Пользователь «{new_username}» успешно создан!",
            "success"
        )

        return redirect(url_for("dashboard"))

    return render_template_string(
        DASHBOARD_TEMPLATE,
        form=form,
        users=users if is_admin else {},
        current_user=current_user,
        user_info=user_info,
        is_admin=is_admin
    )


@app.route("/logout")
@login_required
def logout():

    session.clear()

    flash("Вы вышли из системы.", "success")

    return redirect(url_for("login"))


# ==========================================
# ERROR HANDLER
# ==========================================

@app.errorhandler(403)
def forbidden(error):

    return render_template_string(
        BASE_HTML.replace(
            "{% block content %}{% endblock %}",
            """
            <div class="card border-0 shadow-sm">
                <div class="card-body p-4 text-center">
                    <h2 class="text-danger">403</h2>
                    <h5>Доступ запрещён</h5>
                    <p class="text-muted">
                        У вас недостаточно прав для этого действия.
                    </p>
                    <a href="{{ url_for('dashboard') }}"
                       class="btn btn-primary">
                        Вернуться
                    </a>
                </div>
            </div>
            """
        )
    ), 403


# ==========================================
# START APPLICATION
# ==========================================

if __name__ == "__main__":

    load_users()

    app.run(debug=True)
