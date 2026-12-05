# ==============================================================================
# _autoplay.py - Autoplay (Hindi/Shivi bot wala engine)
# ==============================================================================
# Queue khatam hote hi agla gaana apne aap aata hai.
#
#   1) YouTube Mix (RD<vidid>) - YouTube ka apna "related songs" algorithm
#   2) Mix na mile to title se alag-alag searches (py_yt)
#   3) Country/language filter (helpers/_region.py) - Hindi gaane ke baad Hindi
#   4) Country filter hata ke dobara try
#   5) Last resort: sabse purana bajaya hua gaana (taaki autoplay ruke nahi)
#
# Har chat me 12 ghante tak koi gaana (aur uske lyrics/audio/cover versions)
# dobara nahi aata. History cache/autoplay_history.json me save hoti hai.
#
# Public API (call_manager.py aur status_report.py isi ko bulate hain):
#   autoplay.next_track(chat_id, last)   -> Track | None
#   autoplay.current_lang(chat_id)       -> str
#   autoplay.reset(chat_id)
# ==============================================================================

import asyncio
import functools
import glob
import json
import logging
import os
import random
import re
import time

import yt_dlp
from py_yt import VideosSearch

from IstkharMusic.helpers._dataclass import Track
from IstkharMusic.helpers._region import filter_by_region, get_seed_region, region_label

logger = logging.getLogger("IstkharMusic")

# ---------------------------------------------------------------------------
# PER-CHAT PLAY HISTORY - 12 GHANTE TAK NO-REPEAT
# ---------------------------------------------------------------------------
_NO_REPEAT_SECS = 12 * 60 * 60
_MAX_PER_CHAT = 1500
_HIST_FILE = os.path.join("cache", "autoplay_history.json")

_played_history: dict = {}   # chat_id -> {vidid: timestamp}
_played_titles: dict = {}    # chat_id -> {title_key: timestamp}
_played_info: dict = {}      # chat_id -> {vidid: track dict}  (last-resort ke liye)
_last_region: dict = {}      # chat_id -> region (current_lang ke liye)

_NOISE = re.compile(
    r"\(.*?\)|\[.*?\]|"
    r"\b(?:official|video|audio|lyrics?|lyrical|full song|hd|4k|with lyrics|"
    r"songs?|music|slowed|reverb|lofi|lo-fi|cover|remix|version|8d|sped up|"
    r"reprise|unplugged|acoustic|status)\b|"
    r"\bft\b.*|\bfeat\b.*",
    re.IGNORECASE,
)


def _title_key(title) -> str:
    """Same song ke alag-alag uploads (lyrics/official/audio) ko ek hi key do."""
    if not title:
        return ""
    t = _NOISE.sub(" ", str(title).lower())
    t = re.sub(r"[^\w\s]", " ", t)
    return " ".join(t.split())


@functools.lru_cache(maxsize=4096)
def _key_tokens(key: str) -> frozenset:
    return frozenset(w for w in key.split() if len(w) > 1)


# ---------------- persistence ----------------
def _save():
    try:
        os.makedirs(os.path.dirname(_HIST_FILE), exist_ok=True)
        tmp = _HIST_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"h": _played_history, "t": _played_titles, "i": _played_info}, f)
        os.replace(tmp, _HIST_FILE)
    except Exception as e:
        logger.debug(f"[AUTOPLAY HISTORY SAVE] {type(e).__name__}: {e}")


def _load():
    try:
        with open(_HIST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        cutoff = time.time() - _NO_REPEAT_SECS
        for name, store in (("h", _played_history), ("t", _played_titles)):
            for chat, items in (data.get(name) or {}).items():
                items = {k: v for k, v in items.items() if v >= cutoff}
                if items:
                    store[int(chat)] = items
        for chat, items in (data.get("i") or {}).items():
            hist = _played_history.get(int(chat), {})
            items = {k: v for k, v in items.items() if k in hist}
            if items:
                _played_info[int(chat)] = items
    except FileNotFoundError:
        pass
    except Exception as e:
        logger.debug(f"[AUTOPLAY HISTORY LOAD] {type(e).__name__}: {e}")


_load()


def _prune(store: dict, chat_id: int) -> dict:
    """12 ghante se purani entries hatao, chat ka dict return karo."""
    d = store.get(chat_id)
    if not d:
        return {}
    cutoff = time.time() - _NO_REPEAT_SECS
    old = [k for k, ts in d.items() if ts < cutoff]
    for k in old:
        del d[k]
        if store is _played_history:
            _played_info.get(chat_id, {}).pop(k, None)
    return d


def _put(store: dict, chat_id: int, key: str):
    d = store.setdefault(chat_id, {})
    d.pop(key, None)  # re-insert => latest position
    d[key] = time.time()
    while len(d) > _MAX_PER_CHAT:
        d.pop(next(iter(d)))


def remember_played(chat_id: int, vidid: str, title: str = None, track: dict = None):
    if vidid:
        _put(_played_history, chat_id, vidid)
        if track:
            info = _played_info.setdefault(chat_id, {})
            info[vidid] = track
            while len(info) > _MAX_PER_CHAT:
                info.pop(next(iter(info)))
    key = _title_key(title)
    if key:
        _put(_played_titles, chat_id, key)
    _save()


def _history(chat_id: int) -> list:
    return list(_prune(_played_history, chat_id).keys())


def _titles(chat_id: int) -> list:
    return list(_prune(_played_titles, chat_id).keys())


def _title_seen(chat_id: int, key: str) -> bool:
    seen = _prune(_played_titles, chat_id)
    if not seen:
        return False
    if key in seen:
        return True
    tk = _key_tokens(key)
    if len(tk) < 2:
        return False
    for k in seen:
        kt = _key_tokens(k)
        if len(kt) >= 2 and len(tk & kt) / min(len(tk), len(kt)) >= 0.75:
            return True
    return False


def _is_played(chat_id: int, vidid: str, title: str, seed_vidid: str) -> bool:
    if seed_vidid and vidid == seed_vidid:
        return True  # abhi bajne wala/bajaya hua gaana kabhi nahi
    if vidid in _prune(_played_history, chat_id):
        return True
    key = _title_key(title)
    return bool(key) and _title_seen(chat_id, key)


# ---------------------------------------------------------------------------
# CANDIDATES
# ---------------------------------------------------------------------------
def _extract_candidates(results, chat_id: int, seed_vidid: str = None):
    candidates = []
    for video in results:
        vidid = video.get("id")
        title = video.get("title")
        link = video.get("link")
        duration = video.get("duration")
        if not (vidid and title and link and duration):
            continue
        if _is_played(chat_id, vidid, title, seed_vidid):
            continue
        thumbs = video.get("thumbnails") or []
        thumb = thumbs[-1].get("url", "").split("?")[0] if thumbs else None
        ch = video.get("channel") or {}
        channel = ch.get("name", "") if isinstance(ch, dict) else str(ch)
        vc = video.get("viewCount") or {}
        candidates.append(
            {
                "vidid": vidid,
                "title": title,
                "channel": channel,
                "link": link,
                "duration_min": duration,
                "thumb": thumb,
                "views": vc.get("short", "") if isinstance(vc, dict) else "",
            }
        )
    return candidates


def _cookie_file():
    files = glob.glob(os.path.join(os.getcwd(), "cookies", "*.txt"))
    files += glob.glob(os.path.join(os.getcwd(), "cookies.txt"))
    return random.choice(files) if files else None


def _fetch_mix_sync(video_id: str, limit: int = 20) -> list:
    ydl_opts = {
        "quiet": True,
        "extract_flat": True,
        "skip_download": True,
        "playlistend": limit,
        "no_warnings": True,
    }
    cookiefile = _cookie_file()
    if cookiefile:
        ydl_opts["cookiefile"] = cookiefile
    url = f"https://www.youtube.com/watch?v={video_id}&list=RD{video_id}"
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
    return (info or {}).get("entries") or []


def _extract_mix_candidates(entries, chat_id: int, seed_vidid: str = None):
    candidates = []
    for e in entries or []:
        if not e:
            continue
        vidid = e.get("id")
        title = e.get("title")
        if not (vidid and title):
            continue
        if _is_played(chat_id, vidid, title, seed_vidid):
            continue
        duration = e.get("duration")
        if not isinstance(duration, (int, float)) or duration <= 0:
            continue  # live / unknown length -> autoplay ke layak nahi
        m, s = divmod(int(duration), 60)
        h, m = divmod(m, 60)
        duration_min = f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
        candidates.append(
            {
                "vidid": vidid,
                "title": title,
                "channel": e.get("channel") or e.get("uploader") or "",
                "link": f"https://www.youtube.com/watch?v={vidid}",
                "duration_min": duration_min,
                "thumb": e.get("thumbnail") or f"https://i.ytimg.com/vi/{vidid}/hqdefault.jpg",
                "views": "",
            }
        )
    return candidates


async def _fetch_mix_candidates(chat_id: int, seed_vidid: str, region=None) -> list:
    """Seed ka Mix -> country filter. Seed ka Mix khatam ho jaye (sab 12h me
    play ho chuke) to pichhle played songs ko seed bana kar naye Mix fetch karta hai."""
    loop = asyncio.get_running_loop()
    seeds = [seed_vidid]
    recent = [v for v in _history(chat_id) if v != seed_vidid]
    random.shuffle(recent)
    seeds += recent[:6]

    errors = 0
    for seed in seeds:
        try:
            entries = await asyncio.wait_for(
                loop.run_in_executor(None, _fetch_mix_sync, seed, 40), 20
            )
        except Exception as e:
            logger.debug(f"[AUTOPLAY MIX ERROR] {type(e).__name__}: {e}")
            errors += 1
            if errors >= 2:  # cookies/bot-check -> baar baar try mat karo
                break
            continue
        candidates = filter_by_region(
            _extract_mix_candidates(entries, chat_id, seed_vidid), region
        )
        if candidates:
            return candidates
    return []


def _pick(candidates: list) -> dict:
    # Pehle same language/country wale (rank 0/1) me se random, warna baaki
    best = [c for c in candidates if c.get("rank", 0) <= 1] or candidates
    return random.choice(best)


async def _search_candidates(chat_id: int, queries: list, seed_vidid, region) -> list:
    for q in queries:
        if not q:
            continue
        try:
            data = await asyncio.wait_for(VideosSearch(q, limit=25).next(), 12)
            results = data.get("result", []) if isinstance(data, dict) else []
        except Exception as e:
            logger.debug(f"[AUTOPLAY SEARCH ERROR] '{q[:30]}' {type(e).__name__}: {e}")
            continue
        cands = filter_by_region(_extract_candidates(results, chat_id, seed_vidid), region)
        if cands:
            return cands
    return []


async def _find_new(chat_id: int, seed_title: str, seed_vidid: str, region):
    """Sirf aisa track jo 12h me nahi baja. Mix -> alag-alag searches."""
    if seed_vidid:
        mix_candidates = await _fetch_mix_candidates(chat_id, seed_vidid, region)
        if mix_candidates:
            return _pick(mix_candidates)

    if not seed_title:
        # Seed ka kuch pata nahi (naya chat / test): popular gaano se shuru
        cands = await _search_candidates(
            chat_id, ["top hindi songs", "new bollywood songs", "popular songs"], None, region
        )
        return _pick(cands) if cands else None

    clean = _title_key(seed_title) or seed_title
    queries = [seed_title, f"{clean} songs", f"{clean} similar songs"]
    words = clean.split()
    if len(words) >= 2:
        queries.append(" ".join(words[:2]) + " songs")
    past = _titles(chat_id)
    random.shuffle(past)
    queries += past[:4]  # purane gaano ke titles se naye gaane
    for x in region or ():
        if isinstance(x, str) and len(x) > 2:  # language/country naam
            queries += [f"top {x} songs", f"new {x} songs"]
    cands = await _search_candidates(chat_id, queries, seed_vidid, region)
    return _pick(cands) if cands else None


def _least_recent_track(chat_id: int, seed_vidid: str):
    """Aakhri raasta: 12h ke andar sabse purana bajaya gaana, lekin sabse recent 25 me se nahi."""
    hist = list(_prune(_played_history, chat_id).keys())
    recent = set(hist[-25:])
    info = _played_info.get(chat_id, {})
    for v in hist:  # oldest first
        if v in recent or v == seed_vidid:
            continue
        if v in info:
            return info[v]
    return None


async def fetch_autoplay_track(chat_id: int, seed_title: str, seed_vidid: str = None):
    """Har baar NAYA track (seed se alag) dict me return karta hai. Seed kabhi return nahi hota."""
    region = await get_seed_region(seed_vidid, seed_title)
    _last_region[chat_id] = region

    # Abhi wala seed bhi history me daal do
    if seed_vidid:
        remember_played(chat_id, seed_vidid, seed_title)

    pick = await _find_new(chat_id, seed_title, seed_vidid, region)

    if pick is None and region and any(region):
        logger.info(f"[AUTOPLAY] chat={chat_id}: country filter hata ke try")
        pick = await _find_new(chat_id, seed_title, seed_vidid, None)

    if pick is None:
        pick = _least_recent_track(chat_id, seed_vidid)
        if pick:
            logger.info(f"[AUTOPLAY] chat={chat_id}: naya nahi mila -> sabse purana song")

    if pick is None:
        logger.warning(f"[AUTOPLAY] chat={chat_id}: koi track nahi mila")
        return None

    remember_played(chat_id, pick["vidid"], pick["title"], track=pick)
    return pick


def _to_seconds(text: str) -> int:
    try:
        sec = 0
        for part in str(text).strip().split(":"):
            sec = sec * 60 + int(part)
        return sec
    except Exception:
        return 0


# ---------------------------------------------------------------------------
# Public wrapper (call_manager / status_report)
# ---------------------------------------------------------------------------
class Autoplay:
    async def next_track(self, chat_id: int, last=None):
        """Agla gaana (Track) ya None. last = jo gaana abhi khatam hua."""
        seed_id = getattr(last, "id", None)
        if seed_id and not re.fullmatch(r"[A-Za-z0-9_-]{11}", str(seed_id)):
            seed_id = None  # telegram file / stream url: Mix ke liye seed nahi ban sakta
        seed_title = getattr(last, "title", None) or ""

        item = await fetch_autoplay_track(chat_id, seed_title, seed_id)
        if not item:
            return None

        dur = _to_seconds(item["duration_min"])
        track = Track(
            id=item["vidid"],
            channel_name=item.get("channel", ""),
            duration=item["duration_min"],
            duration_sec=dur,
            message_id=0,
            title=item["title"][:25],
            thumbnail=item.get("thumb") or f"https://i.ytimg.com/vi/{item['vidid']}/hqdefault.jpg",
            url=item["link"],
            user="Autoplay",
            view_count=str(item.get("views") or ""),
            video=bool(getattr(last, "video", False)),
        )

        # LOG GROUP me autoplay se chala gaana log karo (Hindi bot jaisa)
        try:
            from IstkharMusic.helpers._logger import track_logs

            asyncio.create_task(
                track_logs(chat_id, item["title"], item["vidid"], "Autoplay")
            )
        except Exception as e:
            logger.debug(f"[AUTOPLAY] track_logs skipped: {e}")
        return track

    def current_lang(self, chat_id: int) -> str:
        label = region_label(_last_region.get(chat_id))
        return label or "auto"

    def reset(self, chat_id: int) -> None:
        """Is group ki autoplay yaaddasht saaf."""
        for store in (_played_history, _played_titles, _played_info, _last_region):
            store.pop(chat_id, None)
        _save()


autoplay = Autoplay()
