import fcntl
import io
import json
import os
import re
import sys
import tarfile
import tempfile
import time
import zlib
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import yaml

REPOSITORY = "https://github.com/ccfddl/ccf-deadlines"
ARCHIVE_URL = "https://codeload.github.com/ccfddl/ccf-deadlines/tar.gz/refs/heads/main"
PLUGIN_PATH = Path(os.environ.get("CCFDDL_PLUGIN_PATH") or __file__).absolute()
STATE_DIR = Path(os.environ.get("CCFDDL_STATE_DIR") or PLUGIN_PATH.parent / ".ccfddl")
WATCHLIST = STATE_DIR / "watchlist.txt"
SNAPSHOT = STATE_DIR / "deadlines.json"
SNAPSHOT_VERSION = 2
SYNC_INTERVAL = 6 * 60 * 60
RETRY_INTERVAL = 15 * 60
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
YAML_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)

DEADLINE_TYPES = {"abstract_deadline": "摘要", "deadline": "投稿"}
CATEGORY_NAMES = {
    "AI": "人工智能",
    "DS": "体系结构、并行计算与存储",
    "NW": "计算机网络",
    "SC": "网络与信息安全",
    "SE": "软件工程、系统软件与程序设计语言",
    "DB": "数据库、数据挖掘与内容检索",
    "CT": "计算机科学理论",
    "CG": "计算机图形学与多媒体",
    "HI": "人机交互与普适计算",
    "MX": "交叉、综合与新兴领域",
}
CCF_RANK_NAMES = {"A": "CCF A", "B": "CCF B", "C": "CCF C", "N": "未评级"}
PLUGIN_ACTION = f'bash="{PLUGIN_PATH}" terminal=false refresh=true'
# SwiftBar patches changed titles in place. A color keeps their submenus enabled.
SUBMENU_COLOR = "color=#1d1d1f,#f5f5f7"


def conference_timezone(label):
    if label == "AoE":
        return timezone(timedelta(hours=-12))
    if label == "PT":
        return ZoneInfo("America/Los_Angeles")
    if label == "UTC":
        return timezone.utc
    if isinstance(label, str):
        offset = re.fullmatch(r"UTC([+-]\d{1,2})", label)
        if offset and abs(int(offset[1])) <= 23:
            return timezone(timedelta(hours=int(offset[1])))
        try:
            return ZoneInfo(label)
        except (ZoneInfoNotFoundError, ValueError):
            pass
    return None


def parse_deadline(value, zone):
    if isinstance(value, str) and len(value) >= 16:
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    return value.astimezone(zone) if value.tzinfo is not None else value.replace(tzinfo=zone)


def mappings(value):
    if isinstance(value, list):
        yield from (row for row in value if isinstance(row, dict))


def latest_submission_pending(editions):
    latest_year = max((str(edition.get("year") or "") for edition in editions), default="")
    for edition in editions:
        if str(edition.get("year") or "") != latest_year:
            continue
        zone = conference_timezone(edition.get("timezone"))
        rounds = list(mappings(edition.get("timeline")))
        if zone is None or not rounds or any(parse_deadline(round_.get("deadline"), zone) is None for round_ in rounds):
            return True
    return False


def conference_records(editions, entry):
    for edition in editions:
        zone_label = edition.get("timezone")
        zone = conference_timezone(zone_label)
        if zone is None:
            continue
        for timeline in mappings(edition.get("timeline")):
            for field, kind in DEADLINE_TYPES.items():
                deadline = parse_deadline(timeline.get(field), zone)
                if deadline is None:
                    continue
                yield {
                    "key": entry["key"],
                    "slug": entry["slug"],
                    "title": entry["title"],
                    "year": str(edition.get("year") or ""),
                    "kind": kind,
                    "cutoff": deadline.timestamp(),
                    "source_time": f"{deadline:%Y-%m-%d %H:%M:%S} {zone_label}",
                    "comment": str(timeline.get("comment") or ""),
                    "url": str(edition.get("link") or ""),
                }


def parse_archive(data):
    catalog = {}
    records = []
    # Only read conference YAML members. Never extract paths or execute repository files.
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive:
            path = PurePosixPath(member.name)
            if not (member.isfile() and len(path.parts) == 4 and path.parts[1] == "conference"):
                continue
            if path.suffix not in (".yaml", ".yml"):
                continue
            with archive.extractfile(member) as source:
                document = yaml.load(source, Loader=YAML_LOADER)
            category_folder = path.parts[2]
            for conference in mappings(document):
                title = conference.get("title")
                if not isinstance(title, str) or not title.strip():
                    continue
                key = f"{category_folder}/{path.stem}".casefold()
                if key in catalog:
                    key = f"{key}/{title.strip().casefold()}"
                ranks = conference.get("rank")
                editions = list(mappings(conference.get("confs")))
                entry = {
                    "key": key,
                    "slug": path.stem,
                    "title": title.strip(),
                    "category": str(conference.get("sub") or category_folder).upper(),
                    "rank": str(ranks.get("ccf") or "") if isinstance(ranks, dict) else "",
                    "submission_pending": latest_submission_pending(editions),
                }
                catalog[key] = entry
                records.extend(conference_records(editions, entry))
    if not catalog:
        raise ValueError("会议 YAML 中没有可解析的会议")
    return catalog, records


def snapshot_is_current(state):
    return state.get("version") == SNAPSHOT_VERSION and bool(state.get("catalog"))


def fetch_snapshot(state):
    headers = {"User-Agent": "CCFDDL-SwiftBar"}
    etag = state.get("etag") if snapshot_is_current(state) else None
    if etag:
        headers["If-None-Match"] = etag
    request = Request(ARCHIVE_URL, headers=headers)
    try:
        with urlopen(request, timeout=10) as response:
            data = response.read(MAX_ARCHIVE_BYTES + 1)
            etag = response.headers.get("ETag")
    except HTTPError as error:
        if error.code != 304 or not etag:
            raise
        error.close()
        catalog, records = state["catalog"], state["records"]
    else:
        if len(data) > MAX_ARCHIVE_BYTES:
            raise ValueError("会议数据超出下载大小限制")
        catalog, records = parse_archive(data)
    return {"version": SNAPSHOT_VERSION, "catalog": catalog, "records": records, "etag": etag}


def read_snapshot():
    try:
        state = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if isinstance(state, dict) and isinstance(state.get("records"), list):
        return state
    return {}


def write_state_file(path, content):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        temporary_path = Path(file.name)
        try:
            file.write(content)
            file.flush()
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)


def sync_due(state):
    if not snapshot_is_current(state) and not state.get("error"):
        return True
    interval = RETRY_INTERVAL if state.get("error") else SYNC_INTERVAL
    return not 0 <= time.time() - state.get("checked_at", 0) < interval


def update_snapshot(state, force):
    if not force and not sync_due(state):
        return state
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with (STATE_DIR / "sync.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return read_snapshot() or state
            state = read_snapshot()
            if not force and not sync_due(state):
                return state
            try:
                state = fetch_snapshot(state)
                state["synced_at"] = time.time()
            except (OSError, HTTPException, EOFError, ValueError, tarfile.TarError, yaml.YAMLError, zlib.error) as error:
                state = {**state, "records": state.get("records", []), "error": str(error) or type(error).__name__}
            state["checked_at"] = time.time()
            write_state_file(SNAPSHOT, json.dumps(state, ensure_ascii=False, separators=(",", ":")))
    except OSError as error:
        state = {**state, "error": str(error)}
    return state


def watchlist_entry(line):
    return line.split("#", 1)[0].strip().casefold()


def watchlist_entries(lines):
    return {watchlist_entry(line) for line in lines} - {""}


def read_watchlist():
    try:
        entries = WATCHLIST.read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError):
        return set()
    return watchlist_entries(entries)


def matching_entries(conference, watchlist):
    return watchlist.intersection(
        (conference.get("key"), conference["slug"].casefold(), conference["title"].casefold())
    )


def watchlist_deadline_status(conference, *, has_upcoming, has_deadlines):
    if has_upcoming:
        return "upcoming"
    pending = conference.get("submission_pending")
    if pending is True or not has_deadlines:
        return "pending"
    return "closed" if pending is False else "unsynced"


def toggle_watchlist(key):
    if not STATE_DIR.is_dir():
        return
    with (STATE_DIR / "watchlist.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        snapshot = read_snapshot()
        catalog = snapshot.get("catalog", {})
        conference = catalog.get(key)
        if conference is None:
            return
        # A menu opened before the cutoff can still contain the old action.
        now = time.time()
        deadlines = [record["cutoff"] for record in snapshot["records"] if record.get("key") == key]
        status = watchlist_deadline_status(
            conference, has_upcoming=any(cutoff > now for cutoff in deadlines), has_deadlines=bool(deadlines)
        )
        if status == "closed":
            return
        try:
            lines = WATCHLIST.read_text(encoding="utf-8-sig").splitlines()
        except FileNotFoundError:
            lines = ["# 每行一个会议简称或领域代码/文件名。留空时显示全部未来截稿。"]
        entries = watchlist_entries(lines)
        matches = matching_entries(conference, entries)
        if matches:
            lines = [line for line in lines if watchlist_entry(line) not in matches]
            remaining = entries - matches
            # A legacy acronym can refer to conferences in different categories.
            for other_key, other in catalog.items():
                if other_key != key and matching_entries(other, matches) and not matching_entries(other, remaining):
                    lines.append(other_key)
        else:
            lines.append(key)
        write_state_file(WATCHLIST, "\n".join(lines) + "\n")


def menu_text(value):
    return " ".join(str(value).replace("|", "｜").split())


def countdown(seconds):
    minutes = int(seconds) // 60
    if minutes == 0:
        return "<1m"
    days, hours = divmod(minutes // 60, 24)
    return f"{days}d {hours}h" if days else f"{hours}h {minutes % 60}m"


def countdown_hours(seconds):
    days, hours = divmod(int(seconds) // 3600, 24)
    return f"{days}d {hours}h" if days or hours else "<1h"


def render_deadline(record, now, indent=""):
    title = menu_text(f"{record['title']} {record['year'] or ''}")
    local = datetime.fromtimestamp(record["cutoff"], timezone.utc).astimezone()
    remains = countdown(record["cutoff"] - now)
    print(f"{indent}{title} · {record['kind']} · {local:%m-%d %H:%M} · {remains} | {SUBMENU_COLOR}")
    child = indent + "-- "
    print(f"{child}本机时间 · {local:%Y-%m-%d %H:%M:%S %Z}")
    print(f"{child}原始时间 · {menu_text(record['source_time'])}")
    if record["comment"]:
        print(f"{child}备注 · {menu_text(record['comment'])}")
    url = record["url"]
    if re.fullmatch(r'https?://[^\s|"\'\x00-\x1f]+', url):
        print(f"{child}会议官网 | href={url}")


def watchlist_deadline_label(status, next_deadline, now):
    if status == "upcoming":
        remains = countdown_hours(next_deadline["cutoff"] - now)
        return f"{next_deadline['kind']} · {remains}"
    return {"pending": "截稿待公布", "unsynced": "截稿状态待同步", "closed": "已截稿"}[status]


def render_watchlist_menu(catalog, watchlist, records, upcoming, now):
    next_deadlines = {}
    for record in upcoming:
        next_deadlines.setdefault(record.get("key"), record)
    dated_keys = {record.get("key") for record in records}

    def deadline_order(conference):
        deadline = next_deadlines.get(conference["key"])
        return (deadline["cutoff"] if deadline else float("inf"), conference["title"].casefold())

    groups = {}
    for conference in catalog.values():
        rank = str(conference.get("rank") or "").strip().upper()
        category_groups = groups.setdefault(conference["category"], {})
        category_groups.setdefault(rank if rank in CCF_RANK_NAMES else "N", []).append(conference)
    selected = {key for key, conference in catalog.items() if matching_entries(conference, watchlist)}
    print(f"选择关注会议（{len(selected)}） | {SUBMENU_COLOR}")
    if not groups:
        print("-- 会议目录待同步")
        return
    for category in dict.fromkeys([*CATEGORY_NAMES, *sorted(groups)]):
        if category not in groups:
            continue
        category_groups = groups[category]
        count = sum(
            conference["key"] in selected
            for entries in category_groups.values()
            for conference in entries
        )
        suffix = f" · 已关注 {count}" if count else ""
        print(f"-- {CATEGORY_NAMES.get(category, menu_text(category))}{suffix} | {SUBMENU_COLOR}")
        for rank, rank_name in CCF_RANK_NAMES.items():
            entries = category_groups.get(rank)
            if not entries:
                continue
            print(f"---- {rank_name}")
            for conference in sorted(entries, key=deadline_order):
                key = conference["key"]
                next_deadline = next_deadlines.get(key)
                status = watchlist_deadline_status(
                    conference, has_upcoming=next_deadline is not None, has_deadlines=key in dated_keys
                )
                deadline_label = watchlist_deadline_label(status, next_deadline, now)
                label = f"{menu_text(conference['title'])} · {deadline_label}"
                parameters = []
                # SwiftBar uses native disabled gray for rows without an action or custom color.
                if status != "closed":
                    token = key.encode("utf-8").hex()
                    parameters.append(f"{PLUGIN_ACTION} param1=--toggle param2={token}")
                if key in selected:
                    parameters.append("checked=true")
                suffix = " | " + " ".join(parameters) if parameters else ""
                print(f"------ {label}{suffix}")


def render_menu(state, watchlist, now):
    records = state.get("records", [])
    upcoming = sorted(
        (record for record in records if record["cutoff"] > now),
        key=lambda record: (record["cutoff"], record["title"], record["kind"]),
    )
    watched = [record for record in upcoming if matching_entries(record, watchlist)]
    next_deadline = next(iter(watched or upcoming), None)
    if next_deadline:
        title = menu_text(next_deadline["title"])
        print(f"{title}: {countdown(next_deadline['cutoff'] - now)} | dropdown=false")
    else:
        print("CCF DDL | dropdown=false")
    print("---")
    render_watchlist_menu(state.get("catalog", {}), watchlist, records, upcoming, now)
    print("---")

    if not state.get("synced_at"):
        print("暂无本地数据" if state.get("error") else "等待首次同步")
    elif not upcoming:
        print("暂无已公布的未来截稿")
    elif watchlist and not watched:
        print("关注的会议暂无已公布的未来截稿")
    for record in watched if watchlist else upcoming:
        render_deadline(record, now)
    if watchlist and upcoming:
        print(f"全部截稿（{len(upcoming)}） | {SUBMENU_COLOR}")
        for record in upcoming:
            render_deadline(record, now, indent="--")

    print("---")
    print(f"立即同步 | {PLUGIN_ACTION} param1=--sync")
    if state.get("error"):
        print("同步失败 · 显示上次同步的数据" if state.get("synced_at") else "同步失败")
        print(f"-- {menu_text(state['error'])}")
    if state.get("synced_at"):
        synced = datetime.fromtimestamp(state["synced_at"])
        print(f"上次同步 · {synced:%m-%d %H:%M}")
    print("打开")
    print(f'-- 编辑关注列表 | bash=/usr/bin/open param1=-e param2="{WATCHLIST}" terminal=false')
    print("-- CCF Deadlines | href=https://ccfddl.com")
    print(f"-- 会议 YAML | href={REPOSITORY}/tree/main/conference")


def main():
    arguments = sys.argv[1:]
    if arguments == ["--sync"]:
        update_snapshot(read_snapshot(), force=True)
        return
    if len(arguments) == 2 and arguments[0] == "--toggle":
        toggle_watchlist(bytes.fromhex(arguments[1]).decode("utf-8"))
        return
    reason = os.environ.get("SWIFTBAR_PLUGIN_REFRESH_REASON", "")
    force = reason in {"URLScheme", "RefreshAllMenu", "RefreshAllURLScheme"}
    snapshot = update_snapshot(read_snapshot(), force)
    render_menu(snapshot, read_watchlist(), time.time())


if __name__ == "__main__":
    main()
