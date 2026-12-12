"""UI string catalogue: German is the default, English the alternative (pure)."""

DEFAULT_LANG = "de"
LANGUAGES = {"de": "Deutsch", "en": "English"}  # GUI languages, in toggle order

STRINGS: dict[str, dict[str, str]] = {
    "app_title": {"de": "KI-Tabellen", "en": "AI Tables"},
    # sign-in
    "sign_in_hint": {"de": "Zum Fortfahren anmelden", "en": "Sign in to continue"},
    "username": {"de": "Benutzername", "en": "Username"},
    "password": {"de": "Passwort", "en": "Password"},
    "sign_in": {"de": "Anmelden", "en": "Sign in"},
    "bad_credentials": {
        "de": "Benutzername oder Passwort ist ungültig.",
        "en": "Invalid username or password.",
    },
    "seed_missing": {
        "de": "Keine Start-Passwörter gefunden. Bitte {vars} in .env setzen (siehe .env.example).",
        "en": "No seed passwords found. Set {vars} in .env (see .env.example).",
    },
    # sidebar
    "model": {"de": "Modell", "en": "Model"},
    "model_2b": {"de": "Genau (2B)", "en": "Accurate (2B)"},
    "model_500m": {"de": "Schnell (500M)", "en": "Fast (500M)"},
    "signed_in_as": {"de": "Angemeldet als {user}", "en": "Signed in as {user}"},
    "logout": {"de": "Abmelden", "en": "Sign out"},
    "exit": {"de": "App beenden", "en": "Stop app"},
    "exit_help": {"de": "Beendet die App für alle Nutzer", "en": "Stops the app for all users"},
    "exit_confirm": {"de": "App wirklich beenden?", "en": "Really stop the app?"},
    "yes": {"de": "Ja", "en": "Yes"},
    "no": {"de": "Nein", "en": "No"},
    "model_working": {"de": "KI-Modell arbeitet …", "en": "AI model is working …"},
    # main
    "upload_header": {"de": "Dokument hochladen", "en": "Upload document"},
    "upload_label": {
        "de": "Dokument: PDF, Bild (PNG, JPG, TIFF), DOCX, XLSX, PPTX oder HTML",
        "en": "Document: PDF, image (PNG, JPG, TIFF), DOCX, XLSX, PPTX or HTML",
    },
    "extract": {"de": "Tabellen extrahieren", "en": "Extract tables"},
    "waiting_gpu": {"de": "Warte auf die GPU …", "en": "Waiting for the GPU …"},
    "page_progress": {"de": "Seite {done}/{total}", "en": "Page {done}/{total}"},
    "tables_found": {"de": "{n} Tabellen gefunden", "en": "{n} tables found"},
    "table_found": {"de": "1 Tabelle gefunden", "en": "1 table found"},
    "no_tables": {"de": "Keine Tabellen gefunden", "en": "No tables found"},
    "no_model": {"de": "ohne KI-Modell", "en": "without AI model"},
    "tab_tables": {"de": "Tabellen", "en": "Tables"},
    "table_line": {
        "de": "**{page}Tab.{index}** · {rows} Zeilen, {cols} Spalten{caption}",
        "en": "**{page}Table {index}** · {rows} rows, {cols} columns{caption}",
    },
    "page_prefix": {"de": "S.{page} ", "en": "p.{page} "},
    # errors
    "err_model_missing": {
        "de": "Modell {model} ist nicht lokal vorhanden und kann nicht geladen werden.",
        "en": "Model {model} is not available locally and cannot be loaded.",
    },
    "err_unreadable": {
        "de": "Die Datei lässt sich nicht als {kind} lesen (beschädigt, verschlüsselt oder falscher"
        " Dateityp).",
        "en": "The file cannot be read as {kind} (corrupt, encrypted or wrong file type).",
    },
    "err_failed": {"de": "Die Verarbeitung ist fehlgeschlagen.", "en": "Processing failed."},
}


def t(key: str, lang: str, **fmt: object) -> str:
    """The string for ``key`` in ``lang`` (German fallback), with ``str.format`` applied."""
    entry = STRINGS[key]
    return entry.get(lang, entry[DEFAULT_LANG]).format(**fmt)
