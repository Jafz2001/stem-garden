"""Local web page. It keeps no state: it reads the records and launches `stem-garden resume` for each song."""
import json
import mimetypes
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from stem_garden import audio, settings, songs, system
from stem_garden.stages import STAGES, TRACKS, with_needed

PAGES = {file.name: file for file in (Path(__file__).parent / "web").iterdir()}  # nothing else is served
LOCAL_HOSTS = ("127.0.0.1", "localhost", "[::1]")
TYPES = mimetypes.MimeTypes()  # ignores the Windows registry, where .js may be listed as plain text
LONGEST_CHUNK = 30 * audio.SAMPLE_RATE


def _resume(song: songs.Song) -> None:
    job = system.launch([sys.executable, "-m", "stem_garden", "resume", song.id])
    threading.Thread(target=job.wait, daemon=True).start()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    # Responses

    def _headers(self, kind: str, length: int, status=HTTPStatus.OK) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _bytes(self, data: bytes, kind: str, status=HTTPStatus.OK) -> None:
        self._headers(kind, len(data), status)
        self.wfile.write(data)

    def _json(self, data, status=HTTPStatus.OK) -> None:
        self._bytes(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def _file(self, file: Path) -> None:
        self._headers(TYPES.guess_type(file.name)[0] or "application/octet-stream", file.stat().st_size)
        with file.open("rb") as f:
            shutil.copyfileobj(f, self.wfile, 1 << 20)

    # Actions

    def start(self):
        self._json({
            "stages": [{"key": s.key, "part": s.part, "name": s.name, "source": s.source, "tracks": s.tracks, "best": s.best,
                        "seconds": s.seconds}
                       for s in STAGES],
            "tracks": {k: {"name": t.name, "parent": t.parent} for k, t in TRACKS.items()},
            "sampleRate": audio.SAMPLE_RATE,
        })

    def settings(self):
        self._json(settings.read())

    def change_settings(self):
        settings.change("best" in self.query, self.query.get("output", ""))
        self.settings()

    def list(self):
        self._json([s.summary() for s in songs.everything()])

    def upload(self):
        """The body is the file as is."""
        parts = self._parts()
        name = Path(self.query["name"]).name
        with tempfile.TemporaryDirectory() as temporary:
            uploaded = Path(temporary) / f"upload{Path(name).suffix}"
            missing = int(self.headers["Content-Length"])
            with uploaded.open("wb") as f:
                while missing and (chunk := self.rfile.read(min(missing, 1 << 20))):
                    f.write(chunk)
                    missing -= len(chunk)
            if missing:
                raise ValueError("the upload was cut off")
            song = songs.create(uploaded, Path(name).stem)
        self._request(song, parts)

    def resume(self, song):
        self._request(song, self._parts())

    def _parts(self):
        return with_needed(self.query["parts"].split(","))

    def _request(self, song, parts):
        if song.request(parts):
            _resume(song)
        self._json(song.summary())

    def cancel(self, song):
        song.cancel()
        self._json(song.summary())

    def delete(self, song):
        song.delete()
        self._json({})

    def sound(self, song, track):
        """A chunk of a track as FLAC: the page joins them without gaps, and it takes less to send than WAV."""
        start, count = (max(0, int(self.query[k])) for k in ("start", "count"))
        chunk = audio.read(song.file(track), start, min(count, LONGEST_CHUNK))
        self._bytes(audio.flac(chunk), "audio/flac")

    def folder(self, song):
        """Shows the song's folder in this computer's file browser."""
        try:
            system.show_folder(song.folder)
        except (OSError, subprocess.SubprocessError):
            raise ValueError(f"could not open the folder; it is at {song.folder}") from None
        self._json({})

    ROUTES = {("GET", "start"): start, ("GET", "songs"): list, ("POST", "songs"): upload,
              ("GET", "settings"): settings, ("POST", "settings"): change_settings}
    SONG_ROUTES = {("DELETE", "delete"): delete, ("POST", "resume"): resume, ("POST", "cancel"): cancel,
                   ("POST", "folder"): folder, ("GET", "sound"): sound}

    # Entry point

    def _allowed(self) -> bool:
        """Only this computer, and changes only from this page (another site cannot send X-Stem-Garden)."""
        local = self.headers.get("Host", "").rpartition(":")[0] in LOCAL_HOSTS
        return local and (self.command == "GET" or "X-Stem-Garden" in self.headers)

    def _handle(self) -> None:
        address = urlsplit(self.path)
        self.query = {k: v[0] for k, v in parse_qs(address.query).items()}
        parts = [unquote(p) for p in address.path.strip("/").split("/")]
        try:
            if not self._allowed():
                self._json({"error": "request not allowed"}, HTTPStatus.FORBIDDEN)
            elif parts[0] != "api":
                self._file(PAGES["/".join(parts) or "index.html"])
            elif len(parts) < 3:
                self.ROUTES[self.command, parts[1]](self)
            else:
                action = self.SONG_ROUTES[self.command, parts[3] if len(parts) > 3 else "delete"]
                action(self, songs.find(parts[2]), *parts[4:])
        except KeyError as error:
            self.close_connection = True
            self._json({"error": f"unknown or missing: {error}"}, HTTPStatus.NOT_FOUND)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception as error:
            self.close_connection = True  # there may be unread body left
            self._json({"error": str(error)}, HTTPStatus.BAD_REQUEST)

    do_GET = do_POST = do_DELETE = _handle


class Server(ThreadingHTTPServer):
    allow_reuse_address = not system.WINDOWS  # there it would let two programs share the port


def serve(port: int, browser: bool) -> None:
    address = f"http://127.0.0.1:{port}"
    try:
        server = Server(("127.0.0.1", port), Handler)
    except OSError:
        raise ValueError(f"port {port} is taken; if Stem Garden is already open, go to {address}") from None
    print(f"Stem Garden is open at {address}. Close it with Ctrl+C.", flush=True)
    if browser:
        threading.Timer(0.3, webbrowser.open, [address]).start()
    server.serve_forever()
