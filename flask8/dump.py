import json
from functools import wraps

from flask import (
    Blueprint,
    jsonify,
    request,
    flash,
    redirect,
    url_for,
    abort
)

from flask_login import login_required, current_user

from extensions import db
from models import Post, Category, Tag


def admin_required(func):

    @wraps(func)
    @login_required
    def decorated_function(*args, **kwargs):

        if not current_user.is_admin:
            abort(403)

        return func(*args, **kwargs)

    return decorated_function

dump_bp = Blueprint("dump", __name__)


# -------------------------
# Экспорт
# -------------------------

@dump_bp.route("/export")
@login_required
def export_posts():

    posts = Post.query.filter_by(
        user_id=current_user.id
    ).all()

    data = [
        post.to_dict()
        for post in posts
    ]

    return jsonify({
        "format": "blog_dump",
        "version": 1,
        "posts": data
    })


# -------------------------
# Импорт
# -------------------------

@dump_bp.route("/import", methods=["POST"])
@login_required
def import_posts():

    if "file" not in request.files:
        flash("Файл не выбран")
        return redirect(url_for("main.index"))

    file = request.files["file"]

    if not file.filename:
        flash("Выберите JSON-файл")
        return redirect(url_for("main.index"))

    try:
        data = json.load(file)

        if (
            not isinstance(data, dict)
            or data.get("format") != "blog_dump"
            or data.get("version") != 1
            or not isinstance(data.get("posts"), list)
        ):
            raise ValueError("Неверный формат дампа")

        if len(data["posts"]) > 1000:
            raise ValueError("Слишком много записей")

        for item in data["posts"]:

            if not isinstance(item, dict):
                raise ValueError("Некорректная запись")

            title = item.get("title")
            content = item.get("content")
            category_name = item.get("category")
            tag_names = item.get("tags", [])

            if not all(
                isinstance(value, str) and value.strip()
                for value in (title, content, category_name)
            ):
                raise ValueError("Не заполнены обязательные поля")

            if not isinstance(tag_names, list):
                raise ValueError("Некорректный список тегов")

            if len(tag_names) > 100:
                raise ValueError("Слишком много тегов")

            if any(
                not isinstance(name, str) or not name.strip()
                for name in tag_names
            ):
                raise ValueError("Некорректное название тега")

            if len(title) > 200 or len(category_name) > 100:
                raise ValueError("Превышена допустимая длина поля")

            if any(len(name) > 50 for name in tag_names):
                raise ValueError("Слишком длинное название тега")

            category = Category.query.filter_by(
                name=category_name.strip(),
                user_id=current_user.id
            ).first()

            if not category:
                category = Category(
                    name=category_name.strip(),
                    user_id=current_user.id
                )
                db.session.add(category)
                db.session.flush()

            post = Post(
                title=title.strip(),
                content=content,
                is_private=bool(item.get("is_private", False)),
                user_id=current_user.id,
                category_id=category.id
            )

            for tag_name in set(name.strip() for name in tag_names):

                tag = Tag.query.filter_by(
                    name=tag_name,
                    user_id=current_user.id
                ).first()

                if not tag:
                    tag = Tag(
                        name=tag_name,
                        user_id=current_user.id
                    )
                    db.session.add(tag)
                    db.session.flush()

                post.tags.append(tag)

            db.session.add(post)

        db.session.commit()

        flash("Импорт успешно завершён")

    except (ValueError, TypeError, json.JSONDecodeError) as error:
        db.session.rollback()
        flash(f"Ошибка импорта: {error}")

    except Exception:
        db.session.rollback()
        flash("Не удалось импортировать данные")

    return redirect(url_for("main.index"))