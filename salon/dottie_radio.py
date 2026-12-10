from pathlib import Path
from tempfile import NamedTemporaryFile

from flask import Blueprint, abort, current_app, flash, redirect, request, send_file, url_for

from .auth import roles


bp = Blueprint("dottie_radio", __name__)
MAX_AUDIO_SIZE = 12 * 1024 * 1024


def track_file():
    return Path(current_app.config["DOTTIE_RADIO_DIRECTORY"]) / "track"


@bp.app_context_processor
def radio_audio():
    try:
        version = track_file().stat().st_mtime_ns
    except FileNotFoundError:
        source = url_for("static", filename="dottie/v25/radio-demo.wav")
    else:
        source = url_for("dottie_radio.track", v=version)
    return {"radio_audio_src": source}


def audio_type(header):
    if header.startswith(b"RIFF") and header[8:12] == b"WAVE":
        return "audio/wav"
    if header.startswith(b"ID3") or (len(header) >= 4 and header[0] == 255 and header[1] & 224 == 224):
        return "audio/mpeg"
    return None


@bp.get("/radio/track")
def track():
    path = track_file()
    try:
        with path.open("rb") as source:
            media_type = audio_type(source.read(12))
    except FileNotFoundError:
        abort(404)
    response = send_file(path, mimetype=media_type, max_age=0)
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@bp.url_value_preprocessor
def audio_upload_limit(endpoint, _values):
    if endpoint == "dottie_radio.update":
        request.max_content_length = MAX_AUDIO_SIZE + 32 * 1024


@bp.post("/manage/radio")
@roles("admin")
def update():
    upload = request.files.get("track")
    audio = upload.read(MAX_AUDIO_SIZE + 1) if upload else b""
    if len(audio) > MAX_AUDIO_SIZE:
        abort(413, "Размер файла не должен превышать 12 МБ.")
    if len(audio) < 44 or not audio_type(audio[:12]):
        abort(400, "Выбери аудиофайл MP3 или WAV.")

    path = track_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as pending:
        pending.write(audio)
        pending.close()
        Path(pending.name).replace(path)

    flash("Музыка сайта обновлена.")
    return redirect(url_for("manage.panel", _anchor="site-music"), code=303)
