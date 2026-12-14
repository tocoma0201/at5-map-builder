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
