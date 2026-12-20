"""Generate a portable static site from a project directory."""
import hashlib
import json
import re
import shutil
from datetime import datetime
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from zipfile import ZipFile, ZIP_DEFLATED

if __package__:
    from .data_manager import ROOT_DIR, DataManager, atomic_write
else:
    from data_manager import ROOT_DIR, DataManager, atomic_write

APP = ROOT_DIR
WEB = APP / "web"
THEMES = {
    "mechanical": ("Механічний", "#222325", "#262729", "#303134", "#37383b", "#39ff14"),
    "classic": ("Класичний", "#11111b", "#181825", "#1e1e2e", "#313244", "#a6e3a1"),
    "aurora": ("Аврора", "#080e20", "#101932", "#172643", "#24395a", "#5eead4"),
}
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def write_json(path, value):
    atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def create_project(root):
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("Для нового сайту виберіть порожню теку.")
    for folder in ("logos", "headers"):
        (root / "icons" / folder).mkdir(parents=True)
    write_json(root / "data.json", [])
    write_json(root / "site.json", {
        "team": root.name, "title": "", "description": "", "logo": "",
        "theme": "mechanical", "accent": "#00f0ff", "links": [],
    })


def check_link(link):
    require_text(link, ("label", "url"))
    url = urlsplit(link["url"])
    if not link["label"].strip() or url.scheme not in ("https", "http") or not url.hostname:
        raise ValueError("Укажіть назву посилання й повну адресу http:// або https://")


def require_text(obj, fields):
    if not isinstance(obj, dict) or any(not isinstance(obj.get(k, ""), str) for k in fields):
        raise ValueError("Неправильний формат текстових полів проєкту.")


def validate_site(site):
    require_text(site, ("team", "title", "description", "logo", "theme", "accent"))
    if not isinstance(site["links"], list):
        raise ValueError("Неправильний формат посилань.")
    if not site["team"].strip():
        raise ValueError("Укажіть назву спілки.")
    if site["theme"] not in THEMES or not re.fullmatch("#[0-9a-fA-F]{6}", site["accent"]):
        raise ValueError("Виберіть тему й колір у форматі #RRGGBB.")
    for key in ("title", "description", "logo"):
        if key not in site:
            raise ValueError(f"Відсутнє поле {key} у site.json.")
    for link in site["links"]:
        check_link(link)


def read_site(root):
    site = json.loads((root / "site.json").read_text(encoding="utf-8"))
    validate_site(site)
    return site


def image_path(root, relative):
    if Path(relative).is_absolute() or ".." in Path(relative).parts or "\\" in relative:
        raise ValueError(f"Виберіть зображення знову: {relative}")
    path = (root / relative).resolve()
    if (path.suffix.lower() not in IMAGE_TYPES or (root / "icons").resolve() not in path.parents
            or root not in path.parents or path != root / relative or not path.is_file()):
        raise ValueError(f"Виберіть зображення знову: {relative}")
    return path


def import_image(root, source, folder):
    source = Path(source).resolve()
    suffix = source.suffix.lower()
    if suffix not in IMAGE_TYPES:
        raise ValueError("Непідтримуваний формат зображення.")
    content = source.read_bytes()
    name = hashlib.sha256(content).hexdigest()[:24] + suffix
    dest = root / "icons" / folder / name
    if root not in dest.resolve().parents or dest.is_symlink():
        raise ValueError("Недоступна тека зображень.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        with dest.open("xb") as file:
            file.write(content)
    elif dest.read_bytes() != content:
        raise ValueError("Зображення з цією назвою вже змінено.")
    return "./" + dest.relative_to(root).as_posix()


def render(site, data):
    team = site["team"]
    title = site["title"] or f"Поступ перекладу спілки «{team}»"
    header = []
    if site["logo"]:
        header.append(f'<img class="site-logo" alt="" src="{escape(site["logo"])}">')
    if site["title"] and team not in title:
        header.append(f'<div>{escape(team)}</div>')
    header.append(f'<h1>{escape(title)}</h1>')
    if site["description"]:
        header.append(f'<p class="site-description">{escape(site["description"])}</p>')
    icons = {"github": "github", "телеграм": "telegram", "telegram": "telegram",
             "discord": "discord", "дискорд": "discord", "підтримати спілку": "support"}
    links = []
    for link in site["links"]:
        icon = icons.get(link["label"].lower())
        svg = (WEB / f"{icon}.svg").read_text(encoding="utf-8") if icon else ""
        css = "header-pill mono" if icon == "support" else "header-pill"
        links.append(f'<a href="{escape(link["url"])}" class="{css}" target="_blank" '
                     f'rel="noopener">{svg}<span>{escape(link["label"])}</span></a>')
    if links:
        header.append('<div class="header-links">' + "\n".join(links) + '</div>')
    _, deep, surface, card, hover, approved = THEMES[site["theme"]]
    accent = site["accent"]
    values = {
        "TITLE": escape(title), "DESCRIPTION": escape(site["description"]),
        "HEADER": "\n      ".join(header),
        "PALETTE": f"--bg-deep:{deep}; --bg-surface:{surface}; --bg-card:{card}; "
                   f"--bg-card-hover:{hover}; --accent-approved:{approved}; "
                   f"--accent-approved-glow:{approved}66; --accent-translated:{accent}; "
                   f"--accent-translated-glow:{accent}66; "
                   f"--gradient-hero:linear-gradient(135deg,{accent},#9885ff,{approved});",
        "DATE": datetime.now().strftime("%d.%m.%Y"),
        "DATA": json.dumps(data, ensure_ascii=False, indent=2).replace("<", "\\u003c").replace("\n", "\n      "),
    }
    template = (WEB / "template.html").read_text(encoding="utf-8")
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda m: values[m[1]], template)


def read_project(root):
    site = read_site(root)
    manager = DataManager(root / "data.json")
    if not manager.data_file.is_file():
        raise ValueError("У теці немає data.json.")
    data = manager.load_data()
    if not isinstance(data, list):
        raise ValueError("У data.json має бути список ігор.")
    for game in data:
        require_text(game, ("game", "icon", "header", "description", "steam_link", "unit", "status", "coauthors"))
        manager.validate_project(game)
        for key in ("sections", "links", "credits"):
            if key in game and not isinstance(game[key], list):
                raise ValueError(f"Очікується список у полі {key}.")
        for sec in game.get("sections", []):
            require_text(sec, ("name", "translated_label", "approved_label"))
            if any(type(sec[k]) is not int for k in ("total", "translated", "approved")):
                raise ValueError("Лічильники секції мають бути цілими числами.")
        for credit in game.get("credits", []):
            require_text(credit, ("name", "role"))
            if "name" not in credit:
                raise ValueError("Відсутнє ім’я учасника.")
        for link in game.get("links", []):
            require_text(link, ("label", "url"))
        for flag in ("frozen", "is_released"):
            if flag in game and not isinstance(game[flag], bool):
                raise ValueError(f"Некоректне значення {flag}.")
    return site, data


def page_files(root):
    site, data = read_project(root)
    files = {"icons/postup.svg": APP / "icons/postup.svg"}
    for path in (APP / "icons/branding").glob("*.png"):
        files["icons/branding/" + path.name] = path
    for game in data:
        for link in game.get("links", []):
            check_link(link)
        if game.get("steam_link"):
            check_link({"label": "Steam", "url": game["steam_link"]})
    pictures = [site["logo"]] + [g.get(k) for g in data for k in ("icon", "header")]
    for relative in filter(None, pictures):
        path = image_path(root, relative)
        files[path.relative_to(root).as_posix()] = path
    return render(site, data), files


def manifest(folder):
    result = {}
    for path in folder.rglob("*"):
        if path.is_symlink():
            raise ValueError("Тека build містить символічне посилання.")
        if path.is_file():
            result[path.relative_to(folder).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def build(root):
    html, files = page_files(root)
    output = root / "build"
    record = root / ".build-manifest.json"
    if record.is_symlink() or (record.exists() and not record.is_file()):
        raise ValueError("Шлях .build-manifest.json зайнято.")
    if output.is_symlink() or (output.exists() and not output.is_dir()):
        raise ValueError("Шлях build зайнято.")
    if output.exists() and any(output.iterdir()):
        if not record.is_file() or manifest(output) != json.loads(record.read_text(encoding="utf-8")):
            raise ValueError("У build є сторонні зміни. Перейменуйте цю теку перед збіркою.")
    with TemporaryDirectory(dir=root) as temp:
        stage = Path(temp) / "new"
        stage.mkdir()
        (stage / "index.html").write_text(html, encoding="utf-8")
        (stage / ".nojekyll").touch()
        for relative, source in files.items():
            dest = stage / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        previous = Path(temp) / "previous"
        if output.exists():
            output.rename(previous)
        try:
            stage.rename(output)
            write_json(record, manifest(output))
        except OSError:
            if output.exists():
                output.rename(stage)
            if previous.exists():
                previous.rename(output)
            raise
    return output


def export_zip(root, destination):
    destination = destination.resolve()
    if destination.suffix.lower() != ".zip" or root / "build" in destination.parents:
        raise ValueError("Збережіть файл .zip поза текою build.")
    output = build(root)
    with TemporaryDirectory(dir=destination.parent) as temp:
        archive = Path(temp) / "site.zip"
        with ZipFile(archive, "w", ZIP_DEFLATED) as z:
            for path in output.rglob("*"):
                if path.is_file():
                    z.write(path, path.relative_to(output).as_posix())
        archive.replace(destination)


def main(root=APP):
    # Keep the original repository directly publishable via GitHub Pages.
    if root == APP:
        html, _ = page_files(root)
        atomic_write(root / "index.html", html)
    else:
        build(root)
    return True


if __name__ == "__main__":
    main()
