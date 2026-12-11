from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

import pypdfium2 as pdfium
from flask import Blueprint, abort, current_app, redirect, send_file, url_for
from PIL import Image
from psycopg2.errors import UndefinedTable

from .db import fetch_one, transaction
from .forms import now


bp = Blueprint("dottie_journal", __name__)
pdfium_lock = Lock()
PAGE_SIZES = {"thumb": 250, "reading": 1920}


@dataclass(frozen=True)
class Issue:
    slug: str
    title: str
    date: str
    filename: str

    @property
    def cover_asset(self):
        return f"dottie/journal-covers/{self.slug}.jpg"


issues = {
    issue.slug: issue for issue in (
        Issue("w-magazine", "W Magazine", "Ноябрь 2026", "wmagazine_november_2026.bookmagspace.pdf"),
        Issue("vogue-uk", "Vogue UK", "Декабрь 2026", "vogueuk_december_2026.bookmagspace.pdf"),
        Issue("dazed", "Dazed", "Зима 2026", "dazed_winter_2026.bookmagspace.pdf"),
        Issue("vogue-italia", "Vogue Italia", "Декабрь 2026", "vogueitalia_december_2026.bookmagspace.pdf"),
        Issue("numero", "Numéro", "Октябрь 2026", "numero_october_2026.bookmagspace.pdf"),
        Issue("vogue-france-winter", "Vogue France", "Зима 2026", "voguefrance_winter_2026.bookmagspace.pdf"),
        Issue("harpers-bazaar-spain", "Harper’s Bazaar España", "Сентябрь 2026", "harpersbazaarspain_september_2026.bookmagspace.pdf"),
        Issue("vogue-usa", "Vogue USA", "Октябрь 2026", "vogueusa_october_2026.bookmagspace.pdf"),
        Issue("vogue-latin-america", "Vogue Latinoamérica", "Октябрь 2026", "voguelatinoamerica_october_2026.bookmagspace.pdf"),
        Issue("harpers-bazaar-italia", "Harper’s Bazaar Italia", "Сентябрь 2026", "harpersbazaaritalia_september_2026.bookmagspace.pdf"),
        Issue("vogue-france-november", "Vogue France", "Ноябрь 2026", "voguefrance_november_2026.bookmagspace.pdf"),
    )
}


def featured_issue(month):
    try:
        result = fetch_one(
            """
            SELECT issue_slug FROM journal_issue_views
            WHERE month = %s AND issue_slug = ANY(%s)
            ORDER BY views DESC, issue_slug
            LIMIT 1
            """,
            (month, list(issues)),
        )
    except UndefinedTable:
        result = None
    return (issues[result[0]], True) if result else (issues["w-magazine"], False)


def issue_source(slug):
    issue = issues.get(slug)
    if issue is None:
        abort(404)
    path = Path(current_app.config["DOTTIE_JOURNAL_DIRECTORY"]) / issue.filename
    try:
        version = path.stat().st_mtime_ns
    except FileNotFoundError:
        version = None
    return issue, path, version


@lru_cache(maxsize=32)
def cover_ratio(path):
    with Image.open(path) as cover:
        return round(cover.width / cover.height, 5)


@lru_cache(maxsize=32)
def page_ratios(path, version):
    with pdfium_lock, pdfium.PdfDocument(path) as document:
        dimensions = [document.get_page_size(index) for index in range(len(document))]
    return [round(width / height, 5) for width, height in dimensions]


def page_image(slug, path, version, number, size):
    destination = Path(current_app.config["DOTTIE_JOURNAL_CACHE"]) / slug / str(version)
    image = destination / f"{size}-{number}.jpg"

    with pdfium_lock:
        if not image.is_file():
            destination.mkdir(parents=True, exist_ok=True)
            with pdfium.PdfDocument(path) as document:
                page = document[number - 1]
                scale = PAGE_SIZES[size] / max(page.get_size())
                bitmap = page.render(scale=scale)
                try:
                    with NamedTemporaryFile(dir=destination, delete_on_close=False) as pending:
                        bitmap.to_pil().convert("RGB").save(
                            pending, "JPEG", quality=89 if size == "reading" else 84,
                        )
                        pending.close()
                        Path(pending.name).replace(image)
                finally:
                    bitmap.close()
                    page.close()
    return send_file(image, mimetype="image/jpeg", conditional=True)


@bp.get("/journal/issues/<slug>")
def edition(slug):
    issue, path, version = issue_source(slug)
    cover_url = url_for("static", filename=issue.cover_asset)
    if version is None:
        ratio = cover_ratio(Path(current_app.static_folder) / issue.cover_asset)
        return {"pages": [{"ratio": ratio, "image": cover_url, "thumb": cover_url}], "cover_only": True}

    return {
        "view_url": url_for(".record_view", slug=slug),
        "pages": [
            {
                "ratio": ratio,
                "image": url_for(".page", slug=slug, number=number, size="reading"),
                "thumb": (
                    cover_url if number == 1
                    else url_for(".page", slug=slug, number=number, size="thumb")
                ),
            }
            for number, ratio in enumerate(page_ratios(path, version), start=1)
        ],
    }


@bp.post("/journal/issues/<slug>/views")
def record_view(slug):
    _, _, version = issue_source(slug)
    if version is None:
        return "", 204

    month = now().date().replace(day=1)
    try:
        with transaction() as connection, connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO journal_issue_views (month, issue_slug, views)
                VALUES (%s, %s, 1)
                ON CONFLICT (month, issue_slug) DO UPDATE
                SET views = journal_issue_views.views + 1
                """,
                (month, slug),
            )
    except UndefinedTable:
        pass
    return "", 204


@bp.get("/journal/issues/<slug>/pages/<int:number>/<size>.jpg")
def page(slug, number, size):
    _, path, version = issue_source(slug)
    if version is None or size not in PAGE_SIZES or not 1 <= number <= len(page_ratios(path, version)):
        abort(404)
    return page_image(slug, path, version, number, size)


@bp.get("/journal/issues/<slug>/original.pdf")
def original(slug):
    issue, path, version = issue_source(slug)
    if version is None:
        return redirect(url_for("static", filename=issue.cover_asset))
    return send_file(path, mimetype="application/pdf", conditional=True, download_name=path.name)
