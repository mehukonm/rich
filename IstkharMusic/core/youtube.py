import os
import re
import glob
import json
import importlib
import yt_dlp
import asyncio
import aiohttp
from dataclasses import replace
from pathlib import Path
from typing import Optional, Union

from pyrogram import enums, types
from py_yt import Playlist, VideosSearch
from IstkharMusic import config, logger
from IstkharMusic.helpers import Track, utils

PROJECT_ROOT = Path(__file__).resolve().parents[1]

API_URL = getattr(config, "API_URL", "https://api.shrutibots.in").rstrip("/")
API_KEY = getattr(config, "API_KEY", "ShrutiBots8bZI7d9QPrIxVs4dlcvH")


def _youtube_extractor_args(player_clients=None):
    youtube_args = {}
    if player_clients:
        youtube_args["player_client"] = player_clients
    use_po_token = getattr(config, "YTDLP_USE_PO_TOKEN", False)
    po_token = getattr(config, "YTDLP_PO_TOKEN", "")
    if use_po_token and po_token:
        youtube_args["po_token"] = [po_token]
    return {"youtube": youtube_args} if youtube_args else {}


def _youtube_options(player_clients=None):
    options = {
        "quiet": True,
        "no_warnings": True,
        "js_runtimes": {"deno": {}, "node": {}},
        "geo_bypass": True,
        "nocheckcertificate": True,
    }
    extractor_args = _youtube_extractor_args(player_clients)
    if extractor_args:
        options["extractor_args"] = extractor_args
    return options


class YouTube:
    def __init__(self):
        self.base = "https://www.youtube.com/watch?v="
        self.api_url = API_URL
        self.api_key = API_KEY

        self.regex = re.compile(
            r"(https?://)?(www\.|m\.|music\.)?"
            r"(youtube\.com/(watch\?v=|shorts/|live/|embed/|playlist\?list=)|youtu\.be/)"
            r"([A-Za-z0-9_-]{11}|PL[A-Za-z0-9_-]+)([&?][^\s]*)?"
        )

        self._stream_regex = re.compile(
            r"https?://[^\s]+\.(?:m3u8|mpd|ts)(\?[^\s]*)?"
            r"|https?://[^\s]*/(?:stream|live|hls|dash)[^\s]*",
            re.IGNORECASE,
        )

        self.search_cache = {}
        self._stream_cache: dict[tuple, tuple] = {}
        self.cache_time = {}

        self._download_semaphore = asyncio.Semaphore(5)
        self._max_video_height = getattr(config, "VIDEO_MAX_HEIGHT", 1080)
        self._spotify = None
        self._spotify_credentials = None

    def _watch_url(self, video_id: str) -> str:
        return f"{self.base}{video_id}"

    def is_external_url(self, url: str) -> bool:
        lowered = url.lower()
        return "open.spotify.com/" in lowered or "music.apple.com/" in lowered

    def _get_spotify(self):
        client_id = getattr(config, "SPOTIFY_CLIENT_ID", "")
        client_secret = getattr(config, "SPOTIFY_CLIENT_SECRET", "")
        credentials_key = (client_id, client_secret)
        if not client_id or not client_secret:
            self._spotify = None
            self._spotify_credentials = None
            raise RuntimeError("Spotify credentials are not configured")
        if self._spotify is None or self._spotify_credentials != credentials_key:
            spotipy = importlib.import_module("spotipy")
            credentials = importlib.import_module("spotipy.oauth2")
            self._spotify = spotipy.Spotify(
                auth_manager=credentials.SpotifyClientCredentials(
                    client_id=client_id, client_secret=client_secret
                )
            )
            self._spotify_credentials = credentials_key
        return self._spotify

    @staticmethod
    def _spotify_track_query(track: dict) -> str | None:
        if not track or not track.get("name"):
            return None
        artists = track.get("artists") or []
        artist = artists[0].get("name") if artists else None
        return f"{track['name']} {artist}" if artist else track["name"]

    async def resolve_external(self, url: str, limit: int) -> list[str]:
        if "open.spotify.com/" in url.lower():
            return await self._resolve_spotify(url, limit)
        if "music.apple.com/" in url.lower():
            return await self._resolve_apple_music(url, limit)
        return []

    async def _resolve_spotify(self, url: str, limit: int) -> list[str]:
        def resolve() -> list[str]:
            client = self._get_spotify()
            kind = url.split("open.spotify.com/", 1)[1].split("/", 1)[0].split("?", 1)[0]
            if kind == "track":
                query = self._spotify_track_query(client.track(url))
                return [query] if query else []
            if kind == "album":
                response = client.album_tracks(url, limit=min(limit, 50))
            elif kind == "playlist":
                response = client.playlist_items(url, limit=min(limit, 50))
            else:
                return []
            queries = []
            while response and len(queries) < limit:
                for item in response.get("items", []):
                    query = self._spotify_track_query(
                        item.get("track") if kind == "playlist" else item
                    )
                    if query:
                        queries.append(query)
                if not response.get("next"):
                    break
                response = client.next(response)
            return queries[:limit]
        return await asyncio.to_thread(resolve)

    async def _resolve_apple_music(self, url: str, limit: int) -> list[str]:
        match = re.search(r"/(?:song|album)/[^/]+/(\d+)", url)
        if not match:
            return []
        api_url = f"https://itunes.apple.com/lookup?id={match.group(1)}&entity=song"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(api_url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                    if response.status != 200:
                        return []
                    payload = await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            return []
        return [
            f"{item['trackName']} {item['artistName']}" if item.get("artistName") else item["trackName"]
            for item in payload.get("results", [])
            if item.get("wrapperType") == "track" and item.get("trackName")
        ][:limit]

    def _locate_download_file(self, video_id: str, video: bool = False) -> Optional[str]:
        candidates = [
            path for path in glob.glob(str(PROJECT_ROOT / "downloads" / f"{video_id}*"))
            if not path.endswith((".part", ".ytdl", ".info.json", ".temp"))
            and not os.path.isdir(path)
        ]
        video_exts = {".mp4", ".mkv", ".webm", ".mov"}
        audio_exts = {".m4a", ".webm", ".opus", ".mp3", ".ogg", ".wav", ".flac"}
        allowed = video_exts if video else audio_exts | {".mp4", ".mkv", ".mov"}
        candidates = [path for path in candidates if Path(path).suffix.lower() in allowed]
        return max(candidates, key=os.path.getsize) if candidates else None

    @staticmethod
    def _is_transient_network_error(error: Exception) -> bool:
        message = str(error).lower()
        return any(term in message for term in ("timed out", "connection reset", "temporary failure", "network is unreachable"))

    def valid(self, url: str) -> bool:
        return bool(re.match(self.regex, url))

    def video_id(self, url: str) -> str | None:
        match = re.search(r"(?:v=|youtu\.be/|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})", url)
        return match.group(1) if match else None

    def url(self, message_1: types.Message) -> Union[str, None]:
        messages = [message_1]
        if message_1.reply_to_message:
            messages.append(message_1.reply_to_message)
        for message in messages:
            text = message.text or message.caption or ""
            for entity in message.entities or []:
                if entity.type == enums.MessageEntityType.URL:
                    return text[entity.offset:entity.offset + entity.length].split("&si")[0]
            for entity in message.caption_entities or []:
                if entity.type == enums.MessageEntityType.TEXT_LINK:
                    return entity.url
        match = re.search(
            r"https?://(?:open\.spotify\.com|music\.apple\.com)/[^\s]+",
            message_1.text or message_1.caption or "", re.IGNORECASE,
        )
        return match.group(0).rstrip(".,)") if match else None

    async def search(self, query: str, m_id: int, music: bool = False) -> Track | None:
        cache_key = query
        current_time = asyncio.get_running_loop().time()
        if self.is_external_url(query):
            queries = await self.resolve_external(query, 1)
            if not queries:
                return None
            query = queries[0]
            cache_key = query
        if cache_key in self.search_cache:
            cached_result, cache_timestamp = self.search_cache[cache_key]
            if current_time - cache_timestamp < 600:
                fresh = replace(cached_result)
                fresh.message_id = m_id
                fresh.file_path = None
                fresh.user = None
                fresh.time = 0
                fresh.video = False
                return fresh
        try:
            api_query = self.video_id(query) if self.valid(query) else query
            if not api_query:
                return None
            results = await VideosSearch(api_query, limit=1).next()
            if not results or not results.get("result"):
                return None
            data = results["result"][0]
            duration = data.get("duration")
            is_live = duration is None or duration == "LIVE"
            track = Track(
                id=data.get("id"),
                channel_name=data.get("channel", {}).get("name"),
                duration=duration if not is_live else "LIVE",
                duration_sec=0 if is_live else utils.to_seconds(duration),
                message_id=m_id,
                title=(data.get("title") or "")[:25],
                thumbnail=data.get("thumbnails", [{}])[-1].get("url", "").split("?")[0],
                url=data.get("link") or (self._watch_url(data["id"])),
                view_count=data.get("viewCount", {}).get("short"),
                is_live=is_live,
            )
            self.search_cache[cache_key] = (track, current_time)
            if len(self.search_cache) > 100:
                oldest = min(self.search_cache, key=lambda key: self.search_cache[key][1])
                del self.search_cache[oldest]
            return replace(track)
        except Exception as error:
            logger.warning("YouTube search failed for '%s': %s", query, error)
            return None

    async def playlist(self, limit: int, user: str, url: str) -> list[Track]:
        try:
            plist = await Playlist.get(url)
            tracks = []

            if not plist or "videos" not in plist or not plist["videos"]:
                return []

            for data in plist["videos"][:limit]:
                try:
                    thumbnails = data.get("thumbnails", [])
                    thumbnail_url = ""
                    if thumbnails and len(thumbnails) > 0:
                        thumbnail_url = thumbnails[-1].get("url", "").split("?")[0]

                    link = data.get("link", "")
                    if "&list=" in link:
                        link = link.split("&list=")[0]

                    track = Track(
                        id=data.get("id", ""),
                        channel_name=data.get("channel", {}).get("name", ""),
                        duration=data.get("duration", "0:00"),
                        duration_sec=utils.to_seconds(data.get("duration", "0:00")),
                        title=(data.get("title", "Unknown")[:25]),
                        thumbnail=thumbnail_url,
                        url=link,
                        user=user,
                        view_count="",
                    )
                    tracks.append(track)
                except Exception:
                    continue

            return tracks
        except KeyError:
            raise Exception("Failed to parse playlist. YouTube may have changed their structure.")
        except Exception:
            raise
    STREAM_CACHE_SECONDS = 900
    STREAM_TIMEOUT = 30

    def is_direct_stream(self, url: str) -> bool:
        if not url or self.valid(url):
            return False
        return bool(self._stream_regex.match(url))

    async def _fetch_api_stream(self, video_id: str, video: bool = False) -> tuple[Optional[str], Optional[str]]:
        if not self.api_url or not self.api_key:
            return None, None
        vid = self.video_id(video_id) or video_id
        media_type = "video" if video else "audio"
        endpoint = f"{self.api_url}/download"
        params = {"url": vid, "type": media_type, "api_key": self.api_key}
        headers = {"X-API-Key": self.api_key}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    endpoint,
                    params=params,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=20),
                ) as response:
                    if response.status != 200:
                        return None, None
                    ctype = (response.headers.get("Content-Type") or "").lower()
                    if "json" not in ctype:
                        chunk = await response.content.read(512)
                        if not chunk.lstrip().startswith((b"{", b"[")):
                            final_url = str(response.url)
                            return (final_url, final_url) if video else (final_url, None)
                        rest = await response.content.read()
                        data = json.loads((chunk + rest).decode("utf-8", errors="ignore"))
                    else:
                        data = await response.json(content_type=None)
        except Exception as error:
            logger.warning("API stream request failed for %s: %s", vid, error)
            return None, None

        if not isinstance(data, dict):
            return None, None

        token = data.get("download_token") or data.get("token")
        if token:
            stream_link = f"{self.api_url}/stream/{vid}?type={media_type}&token={token}"
            return (stream_link, stream_link) if video else (stream_link, None)

        nested = data.get("data") if isinstance(data.get("data"), dict) else data
        direct = (
            nested.get("stream_url")
            or nested.get("download_url")
            or nested.get("url")
            or nested.get("link")
            or nested.get("media_url")
        )
        if direct:
            audio_link = nested.get("audio_url") or (direct if video else None)
            return direct, audio_link
        return None, None

    async def stream_url(self, video_id: str, is_live: bool = False,
                         video: bool = False) -> Optional[str]:
        media_url, _audio_url = await self.stream_pair(video_id, is_live, video)
        return media_url

    async def stream_pair(self, video_id: str, is_live: bool = False,
                          video: bool = False) -> tuple[Optional[str], Optional[str]]:
        if not video_id:
            return None, None
        if self.is_direct_stream(video_id):
            return video_id, None

        target = (self._watch_url(video_id)
                  if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) else video_id)

        key = (video_id, bool(video))
        now = asyncio.get_running_loop().time()
        if not is_live:
            cached = self._stream_cache.get(key)
            if cached and now - cached[1] < self.STREAM_CACHE_SECONDS:
                return cached[0]

        pair: tuple[Optional[str], Optional[str]] = (None, None)
        async with self._download_semaphore:
            if not is_live:
                pair = await self._fetch_api_stream(video_id, video=video)
            if not pair or not pair[0]:
                try:
                    pair = await asyncio.wait_for(
                        asyncio.to_thread(self._extract_stream_sync, target, is_live, video),
                        timeout=self.STREAM_TIMEOUT,
                    )
                except asyncio.TimeoutError:
                    logger.warning("Stream URL timed out for %s", video_id)
                    return None, None
                except Exception as error:
                    logger.warning("Stream URL failed for %s: %s", video_id, error)
                    return None, None

        if pair and pair[0] and not is_live:
            self._stream_cache[key] = (pair, now)
            if len(self._stream_cache) > 300:
                oldest = min(self._stream_cache,
                             key=lambda k: self._stream_cache[k][1])
                self._stream_cache.pop(oldest, None)
        return pair if pair else (None, None)

    def _extract_stream_sync(self, target_url: str, is_live: bool = False,
                             video: bool = False) -> tuple[Optional[str], Optional[str]]:
        base = {"noplaylist": True, "skip_download": True}
        if not video:
            base["format"] = "bestaudio[acodec=opus]/bestaudio/best"

        client_sets: list = [None]
        configured = getattr(config, "YTDLP_PLAYER_CLIENTS", None) or []
        if isinstance(configured, str):
            configured = [part.strip() for part in configured.split(",") if part.strip()]
        client_sets.extend([[name] for name in configured])

        option_sets: list[dict] = []
        for clients in client_sets:
            merged = dict(_youtube_options(clients))
            if merged not in option_sets:
                option_sets.append(merged)
        if not option_sets:
            option_sets = [dict(_youtube_options())]

        last_error = None
        for opts in option_sets:
            for attempt in range(2):
                try:
                    with yt_dlp.YoutubeDL({**opts, **base}) as ydl:
                        info = ydl.extract_info(target_url, download=False)
                except Exception as error:
                    last_error = error
                    if attempt == 0 and self._is_transient_network_error(error):
                        continue
                    info = None
                    break
                pair = self._pick_formats(info, video)
                if pair[0]:
                    return pair
                break

            if last_error and not self._is_transient_network_error(last_error):
                break

        if last_error:
            logger.debug("yt-dlp stream extraction failed: %s", last_error)
        return None, None

    def _pick_formats(self, info: dict | None,
                      video: bool) -> tuple[Optional[str], Optional[str]]:
        if not info:
            return None, None

        formats = [f for f in (info.get("formats") or []) if f.get("url")]
        if not formats:
            return info.get("url"), None

        def has_audio(f) -> bool:
            return bool(f.get("acodec")) and f.get("acodec") != "none"

        def has_video(f) -> bool:
            return bool(f.get("vcodec")) and f.get("vcodec") != "none"

        audio_only = [f for f in formats if has_audio(f) and not has_video(f)]
        audio_only.sort(key=lambda f: (
            str(f.get("acodec") or "").startswith("opus"), f.get("abr") or 0))
        best_audio = audio_only[-1]["url"] if audio_only else None

        if not video:
            if best_audio:
                return best_audio, None
            with_audio = [f for f in formats if has_audio(f)]
            return (with_audio[-1]["url"] if with_audio else info.get("url")), None

        cap = self._max_video_height or 1080
        fits = lambda f: (f.get("height") or 0) <= cap

        video_only = [f for f in formats if has_video(f) and not has_audio(f) and fits(f)]
        video_only.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0))
        if video_only and best_audio:
            return video_only[-1]["url"], best_audio

        combined = [f for f in formats if has_video(f) and has_audio(f) and fits(f)]
        combined.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0))
        if combined:
            return combined[-1]["url"], combined[-1]["url"]

        any_video = [f for f in formats if has_video(f)]
        if any_video:
            any_video.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0))
            return any_video[-1]["url"], best_audio
        return info.get("url"), best_audio

    async def download(self, video_id: str, is_live: bool = False,
                       video: bool = False) -> Optional[str]:
        return await self.stream_url(video_id, is_live=is_live, video=video)
