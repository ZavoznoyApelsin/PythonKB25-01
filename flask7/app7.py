import json
import os
import re
from datetime import datetime
from functools import wraps

from flask import Flask, flash, redirect, render_template_string, session, url_for
from flask_wtf import FlaskForm
from werkzeug.security import check_password_hash, generate_password_hash
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, ValidationError

app = Flask(__name__)
app.config['SECRET_KEY'] = 'super-secret-key-change-in-production'
DATA_FILE = 'users.json'


# --- Работа с единым JSON-файлом ---

def load_users():
    """Загружает пользователей из JSON. Если файла нет — создает дефолтного админа."""
    if not os.path.exists(DATA_FILE):
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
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

    with open(DATA_FILE, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_users(users_data):
    """Сохраняет словарь пользователей в JSON-файл."""
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(users_data, f, ensure_ascii=False, indent=4)


# --- Декоратор проверки авторизации ---

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('Пожалуйста, авторизуйтесь для доступа к этой странице.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


# --- Валидаторы и Формы Flask-WTF ---

def strong_password_check(form, field):
    """Проверка сложности пароля."""
    pwd = field.data
    if len(pwd) < 8:
        raise ValidationError('Пароль должен содержать минимум 8 символов.')
    if not re.search(r'[A-ZА-Я]', pwd):
        raise ValidationError('Пароль должен содержать хотя бы одну заглавную букву.')
    if not re.search(r'[a-zа-я]', pwd):
        raise ValidationError('Пароль должен содержать хотя бы одну строчную букву.')
    if not re.search(r'\d', pwd):
        raise ValidationError('Пароль должен содержать хотя бы одну цифру.')
    if not re.search(r'[!@#$%^&*(),.?":{}|<>_\-+=]', pwd):
        raise ValidationError('Пароль должен содержать хотя бы один спецсимвол (!@#$% и т.д.).')


def unique_username_check(form, field):
    """Проверка уникальности имени пользователя."""
    users = load_users()
    if field.data.strip() in users:
        raise ValidationError('Пользователь с таким username уже существует.')


class LoginForm(FlaskForm):
    username = StringField('Имя пользователя', validators=[DataRequired(message='Введите логин')])
    password = PasswordField('Пароль', validators=[DataRequired(message='Введите пароль')])
    submit = SubmitField('Войти')


class RegisterUserForm(FlaskForm):
    username = StringField(
        'Новый Username',
        validators=[
            DataRequired(message='Введите username'),
            Length(min=3, max=30, message='Длина от 3 до 30 символов'),
            unique_username_check
        ]
    )
    password = PasswordField(
        'Пароль',
        validators=[
            DataRequired(message='Введите пароль'),
            strong_password_check
        ]
    )
    submit = SubmitField('Зарегистрировать пользователя')


# --- Встроенные HTML-шаблоны ---

BASE_HTML = """
<!doctype html>
<html lang="ru">
<head>
    <meta charset="utf-8">
    <title>Управление пользователями</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 700px; margin: 40px auto; padding: 0 20px; background: #f9f9f9; }
        .card { background: white; padding: 25px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); margin-bottom: 20px; }
        .form-group { margin-bottom: 15px; }
        label { display: block; margin-bottom: 5px; font-weight: bold; }
        input[type="text"], input[type="password"] { width: 100%; padding: 8px; box-sizing: border-box; border: 1px solid #ccc; border-radius: 4px; }
        input[type="submit"] { background: #0056b3; color: white; border: none; padding: 10px 15px; border-radius: 4px; cursor: pointer; }
        input[type="submit"]:hover { background: #004494; }
        .error { color: #d9534f; font-size: 0.9em; margin-top: 4px; }
        .flash { padding: 10px; border-radius: 4px; margin-bottom: 15px; }
        .flash.success { background: #dff0d8; color: #3c763d; }
        .flash.danger { background: #f2dede; color: #a94442; }
        .flash.warning { background: #fcf8e3; color: #8a6d3b; }
        table { width: 100%; border-collapse: collapse; margin-top: 15px; }
        th, td { border: 1px solid #ddd; padding: 8px; text-align: left; font-size: 0.9em; }
        th { background-color: #f2f2f2; }
        .header-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        .badge-admin { background: #0056b3; color: white; padding: 2px 6px; border-radius: 4px; font-size: 0.8em; }
    </style>
</head>
<body>
    {% with messages = get_flashed_messages(with_categories=true) %}
        {% if messages %}
            {% for category, message in messages %}
                <div class="flash {{ category }}">{{ message }}</div>
            {% endfor %}
        {% endif %}
    {% endwith %}
    {% block content %}{% endblock %}
</body>
</html>
"""

LOGIN_TEMPLATE = BASE_HTML.replace("{% block content %}{% endblock %}", """
<div class="card">
    <h2>Авторизация в системе</h2>
    
    <form method="POST">
        {{ form.hidden_tag() }}
        <div class="form-group">
            {{ form.username.label }}
            {{ form.username(spellcheck="false", autocomplete="off") }}
            {% for error in form.username.errors %}<div class="error">{{ error }}</div>{% endfor %}
        </div>
        <div class="form-group">
            {{ form.password.label }}
            {{ form.password() }}
            {% for error in form.password.errors %}<div class="error">{{ error }}</div>{% endfor %}
        </div>
        {{ form.submit() }}
    </form>
</div>
""")

DASHBOARD_TEMPLATE = BASE_HTML.replace("{% block content %}{% endblock %}", """
<div class="header-bar">
    <span>
        Вы вошли как: <b>{{ current_user }}</b>
        {% if is_admin %}<span class="badge-admin">Администратор</span>{% endif %}
    </span>
    <a href="{{ url_for('logout') }}">Выйти</a>
</div>

<div class="card">
    <h2>Регистрация нового пользователя</h2>
    <form method="POST">
        {{ form.hidden_tag() }}
        <div class="form-group">
            {{ form.username.label }}
            {{ form.username(spellcheck="false", autocomplete="off") }}
            {% for error in form.username.errors %}<div class="error">{{ error }}</div>{% endfor %}
        </div>
        <div class="form-group">
            {{ form.password.label }}
            {{ form.password() }}
            <small style="color: #666;">Минимум 8 символов, заглавная и строчная буквы, цифра и спецсимвол.</small>
            {% for error in form.password.errors %}<div class="error">{{ error }}</div>{% endfor %}
        </div>
        {{ form.submit() }}
    </form>
</div>

{% if is_admin %}
<div class="card">
    <h3>Зарегистрированные пользователи (только для администратора)</h3>
    <table>
        <tr>
            <th>Username</th>
            <th>Роль</th>
            <th>Дата регистрации</th>
            <th>Последняя авторизация</th>
        </tr>
        {% for uname, info in users.items() %}
        <tr>
            <td>{{ uname }}</td>
            <td>{{ info.get('role', 'user') }}</td>
            <td>{{ info.created_at }}</td>
            <td>{{ info.last_login or 'Не входил' }}</td>
        </tr>
        {% endfor %}
    </table>
</div>
{% else %}
<div class="card">
    <h3>Ваш профиль</h3>
    <p><b>Логин:</b> {{ current_user }}</p>
    <p><b>Дата регистрации:</b> {{ user_info.created_at }}</p>
    <p><b>Текущий вход:</b> {{ user_info.last_login }}</p>
</div>
{% endif %}
""")


# --- Маршруты (Routes) ---

@app.route('/', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('dashboard'))

    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        password = form.password.data
        users = load_users()

        user = users.get(username)
        if user and check_password_hash(user['password_hash'], password):
            users[username]['last_login'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            save_users(users)

            session['username'] = username
            flash(f'Добро пожаловать, {username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Неверное имя пользователя или пароль.', 'danger')

    return render_template_string(LOGIN_TEMPLATE, form=form)


@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    form = RegisterUserForm()
    users = load_users()
    current_user = session['username']
    user_info = users.get(current_user, {})
    is_admin = (current_user == 'admin' or user_info.get('role') == 'admin')

    if form.validate_on_submit():
        new_username = form.username.data.strip()
        hashed_pw = generate_password_hash(form.password.data)
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        users[new_username] = {
            "password_hash": hashed_pw,
            "role": "user",
            "created_at": now,
            "last_login": None
        }
        save_users(users)
        flash(f'Пользователь «{new_username}» успешно создан!', 'success')
        return redirect(url_for('dashboard'))

    return render_template_string(
        DASHBOARD_TEMPLATE,
        form=form,
        users=users if is_admin else {},
        current_user=current_user,
        user_info=user_info,
        is_admin=is_admin
    )
@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('Вы вышли из системы.', 'success')
    return redirect(url_for('login'))

if __name__ == '__main__':
    load_users()
    app.run(debug=True)