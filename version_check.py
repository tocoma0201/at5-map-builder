"""公開mainのVERSIONを、地図作成やUI起動とは独立して確認する。"""
import json
import re
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

VERSION_URL = "https://raw.githubusercontent.com/tocoma0201/at5-map-builder/main/VERSION"
SUCCESS_TTL = 24 * 60 * 60
FAILURE_TTL = 6 * 60 * 60
NETWORK_TIMEOUT = 3
MAX_VERSION_BYTES = 64
_VERSION = re.compile(r"(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})\.(0|[1-9][0-9]{0,8})")


def parse_version(value):
    """VERSIONファイルの安定版番号のみを数値タプルとして比較する。"""
    if not isinstance(value, str):
        return None
    match = _VERSION.fullmatch(value.strip())
    return tuple(map(int, match.groups())) if match else None


def fetch_latest_version():
    request = urllib.request.Request(VERSION_URL, headers={
        "User-Agent": "AT5MapBuilder-VersionCheck",
        "Accept": "text/plain",
    })
    with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT) as response:
        data = response.read(MAX_VERSION_BYTES + 1)
    if len(data) > MAX_VERSION_BYTES:
        return None
    version = data.decode("ascii").strip()
    return version if parse_version(version) is not None else None


def cached_version(cache_file, now):
    """キャッシュ有効なら(確認済み, 版番号またはNone)を返す。"""
    try:
        with cache_file.open("rb") as stream:
            data = json.loads(stream.read(2049))
        age = now - float(data["checked_at"])
        latest = data["latest"]
        if latest is not None and parse_version(latest) is None:
            return False, None
        ttl = FAILURE_TTL if latest is None else SUCCESS_TTL
        if 0 <= age < ttl:
            return True, latest
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        pass
    return False, None


def save_cache(cache_file, now, latest):
    temp = None
    try:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                         dir=cache_file.parent, delete=False) as stream:
            temp = Path(stream.name)
            json.dump({"checked_at": now, "latest": latest}, stream)
        temp.replace(cache_file)
    except OSError:
        # 設定保存先が利用できなくても、版番号の確認は本体に影響させない。
        pass
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass


class VersionCheck:
    def __init__(self, current, cache_file):
        self.current = parse_version(current)
        self.cache_file = Path(cache_file)
        self.newer = None
        self.done = threading.Event()
        self.started = False

    def start(self):
        """起動処理を待たせず、1プロセスにつき1回だけ開始する。"""
        if self.started:
            return
        self.started = True
        try:
            threading.Thread(target=self._run, name="version-check", daemon=True).start()
        except RuntimeError:
            self.done.set()

    def _run(self):
        try:
            if self.current is None:
                return
            now = time.time()
            fresh, latest = cached_version(self.cache_file, now)
            if not fresh:
                try:
                    latest = fetch_latest_version()
                except Exception:
                    # オフライン・DNS・HTTP・TLSの失敗などは通知しない。
                    latest = None
                save_cache(self.cache_file, time.time(), latest)
            parsed = parse_version(latest)
            if parsed is not None and parsed > self.current:
                self.newer = latest
        except Exception:
            # バージョン確認は任意機能。キャッシュ等の予期しない障害も隔離する。
            pass
        finally:
            self.done.set()

    def wait(self, timeout=6):
        """任意のローカルHTTP要求だけが短時間待機する。本体は待たない。"""
        self.done.wait(timeout)
        return self.newer

# パッケージ版はmainのVERSIONではなく、正式Releaseの対象OS用資材で判定する。
RELEASE_API = "https://api.github.com/repos/tocoma0201/at5-map-builder/releases/latest"
RELEASE_ROOT = "https://github.com/tocoma0201/at5-map-builder/releases"
MAX_RELEASE_BYTES = 1024 * 1024
MAX_PACKAGE_BYTES = 768 * 1024 * 1024


def package_name(platform, version):
    """Actionsと同じ公開ファイル名。外部からパスを指定させない。"""
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise ValueError("Invalid release version")
    if platform == "windows":
        return f"AT5MapBuilder-{version}-Windows-x64-Setup.exe"
    if platform == "android":
        return f"AT5MapBuilder-Android-v{version}.apk"
    raise ValueError("Unknown platform")


def release_asset(release, platform):
    """正式版・資材名・URL・サイズ・SHA256がすべて一致した場合だけ受理。"""
    if not isinstance(release, dict) or release.get("draft") is not False or release.get("prerelease") is not False:
        return None
    tag = release.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v") or not _VERSION.fullmatch(tag[1:]):
        return None
    version = tag[1:]
    name = package_name(platform, version)
    url = f"{RELEASE_ROOT}/download/{tag}/{name}"
    assets = release.get("assets")
    if not isinstance(assets, list):
        return None
    matches = [a for a in assets if isinstance(a, dict) and a.get("name") == name]
    if len(matches) != 1:
        return None
    asset = matches[0]
    digest, size = asset.get("digest"), asset.get("size")
    if (asset.get("state") != "uploaded" or asset.get("browser_download_url") != url
            or type(size) is not int or not 0 < size <= MAX_PACKAGE_BYTES
            or not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)):
        return None
    return {"version": version, "name": name, "url": url, "size": size, "digest": digest[7:]}


def fetch_release(platform):
    request = urllib.request.Request(RELEASE_API, headers={
        "User-Agent": "AT5MapBuilder-ReleaseCheck", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(request, timeout=NETWORK_TIMEOUT) as response:
        data = response.read(MAX_RELEASE_BYTES + 1)
    if len(data) > MAX_RELEASE_BYTES:
        raise ValueError("Release metadata is too large")
    return release_asset(json.loads(data), platform)


class ReleaseCheck:
    """本体起動を妨げない、OS別の正式パッケージ確認。"""
    def __init__(self, current, platform):
        self.current = parse_version(current)
        self.platform = platform
        self.done = threading.Event()
        self.asset = None
        self.started = False

    def start(self):
        if self.started:
            return
        self.started = True
        try:
            threading.Thread(target=self._run, name="release-check", daemon=True).start()
        except RuntimeError:
            self.done.set()

    def _run(self):
        try:
            asset = fetch_release(self.platform)
            if asset and self.current is not None and parse_version(asset["version"]) > self.current:
                self.asset = asset
        except Exception:
            # オフライン、未公開版、GitHub制限などは通知を出さない。
            pass
        finally:
            self.done.set()

    def wait(self, timeout=6):
        self.done.wait(timeout)
        return self.asset["version"] if self.asset else None

    def confirm(self, version):
        # ユーザーが確認した版が今も公開中であることを再確認。
        if not self.asset or version != self.asset["version"]:
            raise ValueError("Update is no longer available")
        if fetch_release(self.platform) != self.asset:
            raise ValueError("Release changed; restart the application and try again")
        return dict(self.asset)


def download_package(asset, folder, cancelled=lambda: False):
    """公開資材を専用フォルダーへ保存。サイズとSHA256一致後にのみ利用する。"""
    import hashlib
    import shutil
    from urllib.parse import urlsplit

    class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            u = urlsplit(newurl)
            if u.scheme != "https" or u.hostname not in {
                "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"
            } or u.username or u.password or u.port not in (None, 443):
                raise ValueError("Untrusted download redirect")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    # 旧版更新のダウンロード残骸のみを掃除。地図や設定には一切触れない。
    try:
        for entry in folder.iterdir():
            if (not entry.is_symlink() and entry.is_dir()
                    and re.fullmatch(r"update-[a-z0-9_]{8}",entry.name)
                    and time.time()-entry.stat().st_mtime>7*24*60*60):
                shutil.rmtree(entry,ignore_errors=True)
    except OSError:
        pass
    if shutil.disk_usage(folder).free < asset["size"] + 32 * 1024 * 1024:
        raise OSError("Not enough storage for the update")
    stage = Path(tempfile.mkdtemp(prefix="update-", dir=folder))
    temp, result = stage / "download.part", stage / asset["name"]
    try:
        request = urllib.request.Request(asset["url"], headers={"User-Agent": "AT5MapBuilder-Update"})
        opener = urllib.request.build_opener(ReleaseRedirect())
        total = 0
        digest = hashlib.sha256()
        deadline = time.monotonic() + 30 * 60
        with opener.open(request, timeout=30) as response, temp.open("xb") as out:
            while True:
                if cancelled() or time.monotonic() > deadline:
                    raise InterruptedError("Update download cancelled or timed out")
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > asset["size"]:
                    raise ValueError("Package size mismatch")
                digest.update(chunk)
                out.write(chunk)
        if cancelled():
            raise InterruptedError("Update download cancelled")
        if total != asset["size"] or digest.hexdigest() != asset["digest"]:
            raise ValueError("Package integrity check failed")
        temp.replace(result)
        return result
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise
