from flask_wtf import FlaskForm
from wtforms import (
    StringField,
    PasswordField,
    TextAreaField,
    BooleanField,
    SubmitField
)
from wtforms.validators import (
    DataRequired,
    Email,
    Length,
    EqualTo
)


class LoginForm(FlaskForm):
    username = StringField(
        "Логин",
        validators=[DataRequired()]
    )

    password = PasswordField(
        "Пароль",
        validators=[DataRequired()]
    )

    submit = SubmitField("Войти")


class RegisterForm(FlaskForm):
    username = StringField(
        "Логин",
        validators=[DataRequired(), Length(min=3, max=80)]
    )

    email = StringField(
        "Email",
        validators=[DataRequired(), Email()]
    )

    password = PasswordField(
        "Пароль",
        validators=[DataRequired(), Length(min=6)]
    )

    confirm_password = PasswordField(
        "Повторите пароль",
        validators=[
            DataRequired(),
            EqualTo("password", message="Пароли не совпадают")
        ]
    )

    submit = SubmitField("Зарегистрироваться")


class PostForm(FlaskForm):
    title = StringField(
        "Заголовок",
        validators=[DataRequired(), Length(max=200)]
    )

    content = TextAreaField(
        "Текст публикации",
        validators=[DataRequired()]
    )

    category = StringField(
        "Категория",
        validators=[DataRequired()]
    )

    tags = StringField(
        "Теги через запятую"
    )

    is_private = BooleanField(
        "Приватная публикация"
    )

    submit = SubmitField("Сохранить")


class CategoryForm(FlaskForm):
    name = StringField(
        "Название категории",
        validators=[DataRequired(), Length(max=100)]
    )

    submit = SubmitField("Сохранить")


class TagForm(FlaskForm):
    name = StringField(
        "Название тега",
        validators=[DataRequired(), Length(max=50)]
    )

    submit = SubmitField("Сохранить")