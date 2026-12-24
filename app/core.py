# -*- coding: utf-8 -*-
"""Shared foundation: paths, version, logging and the error log, settings store, disk cache, secrets."""
import hmac
import secrets
import base64
import bisect
import calendar
import csv
import datetime as dt
import http.cookiejar
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# The packaged macOS app carries its own OpenSSL, which cannot see the Mac's certificate store, so
# every HTTPS request would fail certificate checks. Use certifi's bundle when the system has none.
try:
    import ssl as _ssl
    import certifi as _certifi
    _paths = _ssl.get_default_verify_paths()
    if not os.environ.get("SSL_CERT_FILE") and (sys.platform == "darwin" or not (
            (_paths.cafile and os.path.exists(_paths.cafile)) or (_paths.capath and os.path.isdir(_paths.capath)))):
        os.environ["SSL_CERT_FILE"] = _certifi.where()
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import funds  # noqa: E402  Egyptian mutual funds (Mubasher)
import tvdata  # noqa: E402  TradingView data feed and account session
import ai_providers
import sharia  # noqa: E402  Saudi (Argaam) and Egyptian Sharia lists

APP_NAME = "Mo Stocks"
APP_TITLE = "Mo Stocks"
HOST = "127.0.0.1"
PREFERRED_PORT = 47821  # fixed so the page's saved state keeps the same origin between runs
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
TROY_OUNCE_G = 31.1034768
DEFAULT_UPDATE_REPO = "mhassoun500/mo-stocks"


# ================================================================ paths & version
def resource_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def read_version():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(resource_dir(), "VERSION"), os.path.join(here, "..", "VERSION")):
        try:
            with open(p, encoding="utf-8") as f:
                return f.read().strip()
        except OSError:
            pass
    return "dev"


def data_dir():
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = os.path.join(base, "StockZones")
    os.makedirs(os.path.join(path, "cache"), exist_ok=True)
    return path


VERSION = read_version()
DATA_DIR = data_dir()
CACHE_DIR = os.path.join(DATA_DIR, "cache")
STORE_FILE = os.path.join(DATA_DIR, "store.json")
FROZEN = bool(getattr(sys, "frozen", False))


def log(*a):
    try:
        print(*a)
    except Exception:
        pass


# ---------------------------------------------------------------- error log (shown in Settings)
ERROR_LOG = os.path.join(DATA_DIR, "errors.log")
ERROR_LOCK = threading.Lock()
ERROR_MAX = 512 * 1024


_RECENT = {}


def record(level, where, msg, tb=None):
    """Append one entry to errors.log; keeps one older file when it grows past 512 KB.
    The same message from the same place is written once a minute, so a broken source cannot flood the log."""
    sig = (level, where, str(msg)[:200])
    now = time.time()
    if now - _RECENT.get(sig, 0) < 60:
        return
    if len(_RECENT) > 500:
        _RECENT.clear()
    _RECENT[sig] = now
    line = "%s [%s] %s: %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), level, where, str(msg).replace("\n", " ")[:2000])
    if tb:
        line += "".join("    " + x + "\n" for x in tb.rstrip().splitlines()[-25:])
    try:
        with ERROR_LOCK:
            if os.path.exists(ERROR_LOG) and os.path.getsize(ERROR_LOG) > ERROR_MAX:
                os.replace(ERROR_LOG, ERROR_LOG + ".1")
            with open(ERROR_LOG, "a", encoding="utf-8") as f:
                f.write(line)
    except OSError:
        pass


def warn(msg, where="server"):
    log(msg)
    record("WARN", where, str(msg).strip())


def errors_text(limit=64 * 1024):
    try:
        with open(ERROR_LOG, encoding="utf-8", errors="replace") as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - limit))
            text = f.read()
        if size > limit:
            text = text[text.find("\n") + 1:]
        return text
    except OSError:
        return ""


# ================================================================ persistent store (prefs, watchlist, journal...)
class StoreBusy(OSError):
    """The settings file exists but cannot be read right now (locked by an antivirus or a sync program)."""


def _read_store(path):
    """The saved data as a dict. ValueError when the file is damaged, OSError when it cannot be opened."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if not isinstance(d, dict):
        raise ValueError("not a settings file")
    return d


class Store:
    """Everything the user saved, in one JSON file.

    A file that cannot be read is never treated as empty: writing over it would erase the trades, the watchlist and the
    settings. A locked file is retried and then refused; a damaged one is set aside and the previous copy is used."""
    lock = threading.Lock()
    TRIES = 6
    WAIT = 0.15
    recovered = ""       # where the data came from after a damaged file: shown once in the page

    @classmethod
    def _load(cls):
        bak = STORE_FILE + ".bak"
        for attempt in range(cls.TRIES):
            try:
                return _read_store(STORE_FILE)
            except FileNotFoundError:
                if not os.path.exists(bak):
                    return {}
                break                      # stopped between the two renames of a save: the copy is the newest
            except ValueError:
                break
            except OSError as e:
                if attempt == cls.TRIES - 1:
                    raise StoreBusy("تعذّر فتح ملف بيانات البرنامج الآن، ولم يُكتب فوقه شيء. أغلق أي برنامج يستخدمه ثم أعد المحاولة. (%s)" % e)
                time.sleep(cls.WAIT)
        return cls._recover(bak)

    @classmethod
    def _recover(cls, bak):
        if os.path.exists(STORE_FILE):
            aside = os.path.join(DATA_DIR, "store-damaged-%s.json" % time.strftime("%Y%m%d-%H%M%S"))
            try:
                os.replace(STORE_FILE, aside)
            except OSError:
                pass
            record("ERROR", "store", "the settings file was damaged; kept as %s" % aside)
        found = [(bak, "bak")]
        folder = os.path.join(DATA_DIR, "backups")
        try:
            found += [(os.path.join(folder, n), "backup") for n in sorted(
                (n for n in os.listdir(folder) if re.match(r"^mostocks-backup-.*\.json$", n)),
                key=lambda n: -os.path.getmtime(os.path.join(folder, n)))]
        except OSError:
            pass
        for path, kind in found:
            try:
                d = _read_store(path)
            except (OSError, ValueError):
                continue
            if kind == "backup":
                d = d.get("data")
                if not isinstance(d, dict):
                    continue
            cls.recovered = os.path.basename(path)
            record("WARN", "store", "data recovered from %s" % path)
            cls._write(d, keep=False)
            return d
        return {}

    @classmethod
    def _write(cls, d, keep=True):
        """Written beside the file, flushed to the disk, then swapped in; the version before it stays as .bak."""
        tmp = STORE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(cls.TRIES):
            try:
                if keep and os.path.exists(STORE_FILE):
                    os.replace(STORE_FILE, STORE_FILE + ".bak")
                os.replace(tmp, STORE_FILE)
                return
            except PermissionError:         # Windows: another program is reading it
                if attempt == cls.TRIES - 1:
                    raise
                time.sleep(cls.WAIT)

    @classmethod
    def read(cls, key, default=None):
        """Like get, but a file that cannot be read raises instead of looking like "nothing saved"."""
        with cls.lock:
            return cls._load().get(key, default)

    @classmethod
    def replace_all(cls, data):
        with cls.lock:
            cls._write(dict(data))

    @classmethod
    def get(cls, key, default=None):
        try:
            return cls.read(key, default)
        except StoreBusy as e:
            record("WARN", "store.get", e)
            return default

    @classmethod
    def set(cls, key, value):
        if key == "prefs" and isinstance(value, dict) and isinstance(value.get("telegram"), dict):
            value = dict(value, telegram=dict(value["telegram"]))
            tok = value["telegram"].pop("token", "")  # secrets never go into the plain settings file
            if tok:
                try:
                    tg_save(tok)
                except Exception as e:
                    warn("telegram token not saved: %s" % e)
        with cls.lock:
            d = cls._load()
            if key in d and d[key] == value:
                return                       # nothing changed: the previous copy stays useful
            d[key] = value
            cls._write(d)


def pref(path, default=None):
    cur = Store.get("prefs", {}) or {}
    for part in path.split("."):
        if not isinstance(cur, dict):
            return default
        cur = cur.get(part)
    return default if cur is None else cur


# ================================================================ disk cache
def _cache_path(key):
    safe = re.sub(r"[^A-Za-z0-9_.=-]+", "_", key)[:150]
    return os.path.join(CACHE_DIR, safe + ".json")


def cache_put(key, obj):
    try:
        with open(_cache_path(key), "w", encoding="utf-8") as f:
            json.dump({"t": time.time(), "v": obj}, f, ensure_ascii=False)
    except OSError:
        pass


def cache_get(key, max_age=None):
    try:
        with open(_cache_path(key), encoding="utf-8") as f:
            d = json.load(f)
        if max_age is not None and time.time() - d["t"] > max_age:
            return None, d["t"]
        return d["v"], d["t"]
    except (OSError, ValueError, KeyError):
        return None, None





# ---------------------------------------------------------------- state shared by several modules
US_EXCH = {}            # US ticker -> TradingView exchange, filled from the US market list
LAST_PING = [time.time()]  # last request from the page; the app quits a while after the page is gone
WINDOW = [None]         # the app window, when running in one
QUIT = threading.Event()


# ---------------------------------------------------------------- Telegram bot token (kept encrypted, never in the settings file)
TG_SECRET = os.path.join(DATA_DIR, "telegram_token.bin")
TG_KEYCHAIN = "StockZones Telegram"


def tg_token():
    return tvdata.secret_load(TG_SECRET, TG_KEYCHAIN) or ""


def tg_save(token):
    token = (token or "").strip()
    if token and token != tg_token():
        tvdata.secret_save(TG_SECRET, token, TG_KEYCHAIN)


def tg_status():
    t = tg_token()
    return {"ok": True, "hasToken": bool(t), "hint": ("…" + t[-4:]) if len(t) > 8 else "",
            "storage": tvdata.secret_kind(TG_SECRET) if t else ""}


def tg_migrate():
    """Older versions kept the bot token in plain text inside the settings file: move it to encrypted storage."""
    prefs = Store.get("prefs", {}) or {}
    tg = prefs.get("telegram") if isinstance(prefs, dict) else None
    if isinstance(tg, dict) and tg.get("token"):
        Store.set("prefs", prefs)  # Store.set moves the token out
