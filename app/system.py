# -*- coding: utf-8 -*-
"""Desktop integration: notifications and Telegram, start with the computer, updates, files, backup and restore."""
import hashlib
import tempfile
from core import *  # noqa: F401,F403
from prices import *  # noqa: F401,F403
from markets import *  # noqa: F401,F403
# ================================================================ notifications
def notify_desktop(title, body):
    try:
        if sys.platform == "win32":
            ps = (
                "$ErrorActionPreference='Stop';"
                "[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null;"
                "$x=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
                "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                "$n=$x.GetElementsByTagName('text');"
                "$n.Item(0).AppendChild($x.CreateTextNode($env:SZ_TITLE))|Out-Null;"
                "$n.Item(1).AppendChild($x.CreateTextNode($env:SZ_BODY))|Out-Null;"
                "$id='{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe';"
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show("
                "[Windows.UI.Notifications.ToastNotification]::new($x))"
            )
            env = dict(os.environ, SZ_TITLE=title, SZ_BODY=body)
            subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                             env=env, creationflags=0x08000000)
        elif sys.platform == "darwin":
            script = 'on run argv\ndisplay notification (item 2 of argv) with title (item 1 of argv)\nend run'
            subprocess.Popen(["osascript", "-e", script, title, body])
        else:
            subprocess.Popen(["notify-send", title, body])
        return True
    except Exception as _e:
        record("WARN", "system.notify_desktop", _e)
        return False


def telegram_call(method, params=None, token=None):
    token = token or tg_token()
    if not token:
        raise ValueError("أدخل رمز بوت تيليجرام أولًا في الإعدادات.")
    url = "https://api.telegram.org/bot%s/%s" % (token.strip(), method)
    data = urllib.parse.urlencode(params or {}).encode() if params else None
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            desc = json.loads(e.read().decode("utf-8")).get("description", "")
        except Exception as _e:
            record("WARN", "system.telegram_call", _e)
            desc = ""
        raise ValueError("رفض تيليجرام الطلب: %s" % (desc or e.code))


def telegram_send(text, token=None, chat=None):
    chat = chat or pref("telegram.chatId", "")
    if not chat:
        raise ValueError("أدخل معرّف المحادثة أو اضغط «اكتشاف المعرّف».")
    for i in range(0, len(text), 3900):
        telegram_call("sendMessage", {"chat_id": chat, "text": text[i:i + 3900],
                                      "disable_web_page_preview": "true"}, token)
    return True


def telegram_detect(token=None):
    r = telegram_call("getUpdates", None, token)
    chats = []
    for u in r.get("result") or []:
        m = u.get("message") or u.get("channel_post") or {}
        c = m.get("chat") or {}
        if c.get("id") is not None:
            chats.append({"id": c["id"], "name": c.get("title") or c.get("first_name") or c.get("username") or ""})
    if not chats:
        raise ValueError("لم أجد رسائل. أرسل أي رسالة للبوت من تيليجرام ثم أعد المحاولة.")
    return chats[-1]


# ================================================================ autostart, update, files
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
LAUNCH_AGENT = os.path.expanduser("~/Library/LaunchAgents/com.mhassoun.stockzones.plist")


def autostart_state():
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                winreg.QueryValueEx(k, "StockZones")
                return True
        except OSError:
            return False
    if sys.platform == "darwin":
        return os.path.exists(LAUNCH_AGENT)
    return False


def autostart_set(enabled):
    if not FROZEN:
        raise ValueError("التشغيل مع بدء الجهاز متاح في النسخة المثبتة من البرنامج فقط.")
    exe = sys.executable
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                winreg.SetValueEx(k, "StockZones", 0, winreg.REG_SZ, '"%s" --minimized' % exe)
            else:
                try:
                    winreg.DeleteValue(k, "StockZones")
                except OSError:
                    pass
    elif sys.platform == "darwin":
        if enabled:
            os.makedirs(os.path.dirname(LAUNCH_AGENT), exist_ok=True)
            plist = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                     '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict>'
                     '<key>Label</key><string>com.mhassoun.stockzones</string>'
                     '<key>ProgramArguments</key><array><string>%s</string><string>--minimized</string></array>'
                     '<key>RunAtLoad</key><true/></dict></plist>\n' % exe)
            with open(LAUNCH_AGENT, "w", encoding="utf-8") as f:
                f.write(plist)
        elif os.path.exists(LAUNCH_AGENT):
            os.remove(LAUNCH_AGENT)
    else:
        raise ValueError("غير مدعوم على هذا النظام.")
    return autostart_state()


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3]) or (0,)


def check_update():
    repo = (pref("updateRepo", DEFAULT_UPDATE_REPO) or DEFAULT_UPDATE_REPO).strip()
    if repo == "mhassoun500/stock-zones":  # the program's old name
        repo = DEFAULT_UPDATE_REPO
    try:
        r = json.loads(urllib.request.urlopen(urllib.request.Request(
            "https://api.github.com/repos/%s/releases/latest" % repo,
            headers={"User-Agent": UA, "Accept": "application/vnd.github+json"}), timeout=15).read().decode())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            try:  # tell "no release published yet" apart from "repository missing or private"
                urllib.request.urlopen(urllib.request.Request("https://api.github.com/repos/%s" % repo, headers={
                    "User-Agent": UA, "Accept": "application/vnd.github+json"}), timeout=15).read()
                return {"ok": False, "error": "لا يوجد إصدار منشور بعد في المستودع %s. أنشئ إصدارًا من صفحة Releases." % repo}
            except Exception as _e:
                record("WARN", "system.check_update", _e)
                pass
            return {"ok": False, "error": "لم أجد إصدارات منشورة في %s. يجب أن يكون المستودع عامًا ليعمل فحص التحديث." % repo}
        return {"ok": False, "error": "تعذّر فحص التحديثات (HTTP %s)." % e.code}
    except Exception as _e:
        record("WARN", "system.check_update", _e)
        return {"ok": False, "error": "تعذّر فحص التحديثات. تحقق من الاتصال."}
    tag = r.get("tag_name") or ""
    assets = {a.get("name", ""): a.get("browser_download_url") for a in r.get("assets") or []}
    want = ".exe" if sys.platform == "win32" else (".dmg" if sys.platform == "darwin" else "")
    dl, file = "", ""
    for name, link in assets.items():
        if want and name.endswith(want) and ("intel" in name) == (sys.platform == "darwin" and os.uname().machine == "x86_64"):
            dl, file = link, name
    return {"ok": True, "current": VERSION, "latest": tag.lstrip("v"),
            "newer": version_tuple(tag) > version_tuple(VERSION), "url": dl or r.get("html_url"),
            "file": file, "sums": assets.get("SHA256SUMS.txt") or "", "page": r.get("html_url") or "",
            "notes": (r.get("body") or "")[:800]}


# ---------------------------------------------------------------- one-click update (Phase 6)
UPD = {"state": "idle", "done": 0, "total": 0, "message": "", "path": "", "mode": ""}
UPD_LOCK = threading.Lock()


def _release_url(url, repo):
    """Only files of this program's own releases on GitHub are fetched."""
    return isinstance(url, str) and url.startswith("https://github.com/%s/releases/download/" % repo)


def sums_for(text, name):
    """The SHA-256 written next to a file name in SHA256SUMS.txt ("<hash>  <name>"), or None."""
    for line in (text or "").splitlines():
        m = re.match(r"^\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$", line)
        if m and os.path.basename(m.group(2)) == name:
            return m.group(1).lower()
    return None


def _writable_dir(d):
    """True when a file can be created in this folder (the installed program can replace itself there)."""
    try:
        with tempfile.NamedTemporaryFile(dir=d):
            return True
    except OSError:
        return False


def win_install_cmd(installer, app_dir):
    """The command that installs the new version silently over the current one, in the same folder."""
    return '"%s" /SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /DIR="%s"' % (installer, app_dir)


MAC_UPDATE_SH = r"""#!/bin/bash
# Mo Stocks self-update (macOS): wait for the app to quit, copy the new app out of the disk image over the old one,
# put the old one back if anything fails, then open the program again.
DMG="$1"; APP="$2"; PID="$3"
for i in $(seq 1 80); do kill -0 "$PID" 2>/dev/null || break; sleep 0.5; done
MNT=$(mktemp -d /tmp/mostocks-update.XXXXXX)
OK=0
if hdiutil attach "$DMG" -nobrowse -readonly -mountpoint "$MNT" >/dev/null 2>&1; then
  SRC=$(ls -d "$MNT"/*.app 2>/dev/null | head -1)
  NEW="$APP.new"; OLD="$APP.old"
  rm -rf "$NEW" "$OLD"
  if [ -n "$SRC" ] && ditto "$SRC" "$NEW"; then
    xattr -dr com.apple.quarantine "$NEW" 2>/dev/null
    if mv "$APP" "$OLD"; then
      if mv "$NEW" "$APP"; then OK=1; else mv "$OLD" "$APP"; fi
    fi
  fi
  rm -rf "$NEW"
  hdiutil detach "$MNT" -quiet >/dev/null 2>&1 || hdiutil detach "$MNT" -force -quiet >/dev/null 2>&1
  [ "$OK" = 1 ] && rm -rf "$OLD"
fi
rmdir "$MNT" 2>/dev/null
open "$APP"
"""


def _mac_bundle():
    """The .app folder this program runs from, or None (running from source, or not a normal bundle)."""
    m = re.match(r"^(.*\.app)/Contents/MacOS/[^/]+$", os.path.realpath(sys.executable))
    return m.group(1) if m else None


def _open_installer(path):
    """Install the downloaded update by itself when this is an installed copy that can replace itself; otherwise open
    the file for the user as before. Returns True when the app must quit now (the installer or the script takes over)."""
    UPD["mode"] = "manual"
    if sys.platform == "win32":
        app_dir = os.path.dirname(os.path.realpath(sys.executable))
        if FROZEN and path.lower().endswith(".exe") and _writable_dir(app_dir):
            subprocess.Popen(win_install_cmd(path, app_dir), creationflags=0x00000008 | 0x00000200, close_fds=True)
            UPD["mode"] = "auto"
        else:
            os.startfile(path)  # noqa
        return True
    if sys.platform == "darwin":
        bundle = _mac_bundle() if FROZEN else None
        if bundle and path.endswith(".dmg") and _writable_dir(os.path.dirname(bundle)) and os.access(bundle, os.W_OK):
            fd, sh = tempfile.mkstemp(prefix="mostocks-update-", suffix=".sh")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(MAC_UPDATE_SH)
            subprocess.Popen(["/bin/bash", sh, path, bundle, str(os.getpid())], start_new_session=True, close_fds=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            UPD["mode"] = "auto"
            return True
        subprocess.Popen(["open", path])
        return False
    subprocess.Popen(["xdg-open", os.path.dirname(path)])
    return False


def download_update(url, name, sums_url, opener=None, fetch=None):
    """Download the installer, check its SHA-256 against the release's SHA256SUMS.txt, and open it.
    A file whose fingerprint does not match is deleted and never opened."""
    repo = (pref("updateRepo", DEFAULT_UPDATE_REPO) or DEFAULT_UPDATE_REPO).strip()
    name = os.path.basename(name or "")
    if not (_release_url(url, repo) and _release_url(sums_url, repo) and name and url.endswith("/" + name)):
        return {"ok": False, "error": "رابط التحديث ليس من إصدارات البرنامج على GitHub."}
    fetch = fetch or (lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=60))
    with UPD_LOCK:
        if UPD["state"] == "downloading":
            return {"ok": False, "error": "التنزيل جارٍ بالفعل."}
        UPD.update(state="downloading", done=0, total=0, message="", path="", mode="")
    path = os.path.join(downloads_dir(), name)
    try:
        with fetch(sums_url) as r:
            want = sums_for(r.read().decode("utf-8", "replace"), name)
        if not want:
            raise ValueError("لا توجد بصمة لهذا الملف في الإصدار، فلن يُفتح.")
        h = hashlib.sha256()
        with fetch(url) as r, open(path + ".part", "wb") as f:
            UPD["total"] = int(r.headers.get("Content-Length") or 0)
            while True:
                b = r.read(256 * 1024)
                if not b:
                    break
                f.write(b)
                h.update(b)
                UPD["done"] += len(b)
        if h.hexdigest() != want:
            os.remove(path + ".part")
            raise ValueError("بصمة الملف لا تطابق المنشورة مع الإصدار، فحُذف ولم يُفتح. حاول مرة أخرى.")
        os.replace(path + ".part", path)
        quits = (opener or _open_installer)(path)
        UPD.update(state="done", path=path, message="")
        return {"ok": True, "path": path, "sha256": want, "quits": bool(quits)}
    except Exception as e:
        record("WARN", "system.download_update", e)
        try:
            if os.path.exists(path + ".part"):
                os.remove(path + ".part")
        except OSError:
            pass
        msg = str(e) if isinstance(e, ValueError) else "تعذّر تنزيل التحديث. تحقق من الاتصال."
        UPD.update(state="error", message=msg)
        return {"ok": False, "error": msg}


def downloads_dir():
    d = os.path.join(os.path.expanduser("~"), "Downloads")
    return d if os.path.isdir(d) else os.path.expanduser("~")


def save_file(name, data_url=None, text=None):
    name = re.sub(r'[\\/:*?"<>|]+', "_", name or "file")[:120]
    path = os.path.join(downloads_dir(), name)
    base, ext = os.path.splitext(path)
    i = 1
    while os.path.exists(path):
        path = "%s (%d)%s" % (base, i, ext)
        i += 1
    if data_url:
        payload = data_url.split(",", 1)[1]
        with open(path, "wb") as f:
            f.write(base64.b64decode(payload))
    else:
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write(text or "")
    return path


# ================================================================ backup and restore
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
BACKUP_KEEP = 8           # cloud copies, and safety copies made before a restore
BACKUP_DAYS = 10          # daily copies kept on this computer
BACKUP_WEEKS = 8          # and one copy a week before those
BACKUP_EVERY = 86400


def backup_payload():
    with Store.lock:
        data = Store._load()
    out = {"app": "Mo Stocks", "format": 1, "version": VERSION, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "data": data}
    try:
        with open(SNAP_FILE, encoding="utf-8") as f:
            out["fundPrices"] = json.load(f)
    except (OSError, ValueError):
        pass
    return out


def backup_write(folder, kind):
    """kind: auto (daily), manual (exported by the user), before-restore (safety copy)."""
    os.makedirs(folder, exist_ok=True)
    name = "mostocks-backup-%s-%s.json" % (kind, time.strftime("%Y-%m-%d-%H%M%S"))
    path = os.path.join(folder, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(backup_payload(), f, ensure_ascii=False)
    os.replace(tmp, path)
    return path


def backup_list(folder=None):
    folder = folder or BACKUP_DIR
    out = []
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for n in names:
        m = re.match(r"^mostocks-backup-(auto|manual|before-restore)-(\d{4}-\d{2}-\d{2})-(\d{2})(\d{2})\d{2}\.json$", n)
        if m:
            p = os.path.join(folder, n)
            out.append({"name": n, "kind": m.group(1), "date": "%s %s:%s" % (m.group(2), m.group(3), m.group(4)),
                        "size": os.path.getsize(p), "t": os.path.getmtime(p)})
    out.sort(key=lambda x: -x["t"])
    return out


# ---------------------------------------------------------------- a copy in a cloud folder (2.18)
# The app never talks to iCloud, Google Drive or OneDrive itself: it writes a file into the folder their own program
# keeps in sync. The folder is found on the disk or chosen by the user.
CLOUD_SUB = "Mo Stocks Backups"
CLOUD_EVERY = 86400


def cloud_dirs(home=None, env=None):
    """Sync folders that exist on this computer: [{kind, path}]."""
    home = home or os.path.expanduser("~")
    env = os.environ if env is None else env
    cand = []
    for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial"):
        if env.get(k):
            cand.append(("onedrive", env[k]))
    cand += [("icloud", os.path.join(home, "iCloudDrive")),
             ("icloud", os.path.join(home, "Library", "Mobile Documents", "com~apple~CloudDocs")),
             ("onedrive", os.path.join(home, "OneDrive")),
             ("gdrive", os.path.join(home, "Google Drive")), ("gdrive", os.path.join(home, "My Drive")),
             ("gdrive", os.path.join(home, "Google Drive", "My Drive")), ("dropbox", os.path.join(home, "Dropbox"))]
    cs = os.path.join(home, "Library", "CloudStorage")      # macOS keeps newer sync folders here
    try:
        for n in sorted(os.listdir(cs)):
            kind = "gdrive" if n.startswith("GoogleDrive") else "onedrive" if n.startswith("OneDrive") else "dropbox" if n.startswith("Dropbox") else None
            if kind:
                sub = os.path.join(cs, n, "My Drive")
                cand.append((kind, sub if os.path.isdir(sub) else os.path.join(cs, n)))
    except OSError:
        pass
    if os.name == "nt":                                      # Google Drive for desktop shows up as its own drive letter
        for d in "DEFGHIJ":
            cand.append(("gdrive", d + ":\\My Drive"))
    out, seen = [], set()
    for kind, pth in cand:
        key = os.path.normcase(os.path.abspath(pth))
        if key not in seen and os.path.isdir(pth):
            seen.add(key)
            out.append({"kind": kind, "path": pth})
    return out


def cloud_target():
    """The subfolder the copies go to, or None when the copy is off or the folder is missing."""
    if not pref("cloudBackup.on", False):
        return None
    base = str(pref("cloudBackup.dir", "") or "").strip()
    if not base or not os.path.isdir(base):
        return None
    return os.path.join(base, CLOUD_SUB)


def backup_cloud(force=False):
    """A daily copy in the cloud folder; the newest 8 automatic ones are kept there."""
    folder = cloud_target()
    if not folder or not os.path.exists(STORE_FILE):
        return None
    autos = [b for b in backup_list(folder) if b["kind"] == "auto"]
    if not force and autos and time.time() - autos[0]["t"] < CLOUD_EVERY:
        return None
    path = backup_write(folder, "auto")
    for b in [x for x in backup_list(folder) if x["kind"] == "auto"][BACKUP_KEEP:]:
        try:
            os.remove(os.path.join(folder, b["name"]))
        except OSError:
            pass
    return path


def backup_extra(autos):
    """The automatic copies that can go: all but the newest ten and the newest of each week for eight weeks before them."""
    out, weeks = [], []
    for b in autos[BACKUP_DAYS:]:
        w = dt.date.fromisoformat(b["date"][:10]).isocalendar()[:2]
        if w in weeks or len(weeks) >= BACKUP_WEEKS:
            out.append(b)
        else:
            weeks.append(w)
    return out


def backup_prune():
    every = backup_list()
    gone = backup_extra([x for x in every if x["kind"] == "auto"])
    gone += [x for x in every if x["kind"] == "before-restore"][BACKUP_KEEP:]
    for b in gone:
        try:
            os.remove(os.path.join(BACKUP_DIR, b["name"]))
        except OSError:
            pass


def backup_auto():
    """One automatic copy a day. Nothing saved yet means nothing to copy, so an empty file never pushes out a good one."""
    if not os.path.exists(STORE_FILE):
        return None
    autos = [b for b in backup_list() if b["kind"] == "auto"]
    if autos and time.time() - autos[0]["t"] < BACKUP_EVERY:
        return None
    if not backup_payload()["data"]:
        return None
    path = backup_write(BACKUP_DIR, "auto")
    backup_prune()
    return path


def backup_validate(obj):
    if not isinstance(obj, dict) or obj.get("app") != "Mo Stocks" or not isinstance(obj.get("data"), dict):
        raise ValueError("هذا الملف ليس نسخة احتياطية من Mo Stocks.")
    return obj


def backup_restore(obj):
    obj = backup_validate(obj)
    backup_write(BACKUP_DIR, "before-restore")  # so a restore can always be undone
    backup_prune()
    data = dict(obj["data"])
    prefs = data.pop("prefs", None)
    Store.replace_all(data)
    if prefs is not None:
        Store.set("prefs", prefs)  # goes through the filter that keeps secrets out of the file
    if isinstance(obj.get("fundPrices"), dict):
        with SNAP_LOCK:
            with open(SNAP_FILE + ".tmp", "w", encoding="utf-8") as f:
                json.dump(obj["fundPrices"], f)
            os.replace(SNAP_FILE + ".tmp", SNAP_FILE)
    with MEM_LOCK:
        for k in [k for k in MEM if k.startswith("h|FUND|")]:
            del MEM[k]
    return {"ok": True, "keys": len(data) + (1 if prefs is not None else 0), "created": obj.get("created"), "version": obj.get("version")}


def backup_refresher():
    while not QUIT.is_set():
        try:
            backup_auto()
        except Exception as e:
            record("WARN", "backup", e)
        try:
            backup_cloud()
        except Exception as e:
            record("WARN", "backup.cloud", e)
        QUIT.wait(3 * 3600)


def open_file(path):
    """Open a file the app just made (the PDF report) with the computer's default program."""
    if not os.path.exists(path):
        return
    if sys.platform == "win32":
        os.startfile(path)  # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def reveal(path):
    if not os.path.exists(path):
        return
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
    else:
        subprocess.Popen(["xdg-open", os.path.dirname(path)])
