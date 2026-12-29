"""The whole journey with a fake splitter: it needs neither models nor a graphics card."""
import http.client
import io
import json
import os
import subprocess
import sys
import threading
import time
from urllib.parse import quote

import numpy as np
import pytest
import soundfile as sf

from stem_garden import audio, best, cli, engine, models, server, settings, songs, system
from stem_garden.stages import PARTS, STAGES, TRACKS, with_needed

system.ensure_ffmpeg()


@pytest.fixture(autouse=True)
def output(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "FILE", tmp_path / "settings.json")
    monkeypatch.setenv("STEM_GARDEN_OUTPUT", str(tmp_path / "output"))
    monkeypatch.setattr(engine, "MODELS", tmp_path)  # each turn deletes the unfinished downloads it finds there
    return tmp_path / "output"


@pytest.fixture
def tune(tmp_path):
    file = tmp_path / "Tune.wav"
    t = np.arange(2 * audio.SAMPLE_RATE) / audio.SAMPLE_RATE
    wave = 0.9 * np.sin(2 * np.pi * 220 * t)
    sf.write(file, np.stack([wave, wave], 1), audio.SAMPLE_RATE)
    return file


def share_out(stage, source, folder, report):
    """Shares the source equally among the stage's tracks."""
    sound, files = audio.read(source), {}
    report("loading", 0)
    for i, stem in enumerate(stage.outputs, 1):
        files[stem] = folder / f"{stem}.wav"
        audio.write(files[stem], sound / len(stage.tracks))
        report("splitting", i / len(stage.outputs))
    return files


def split(tune, *parts, best=False):
    song = songs.create(tune, best=best)
    assert song.request(parts or PARTS)
    engine.split(song, splitter=share_out)
    return songs.find(song.id)


@pytest.mark.parametrize("best", [False, True])
def test_splits_everything_and_keeps_the_level(tune, best):
    song = split(tune, best=best)
    assert song.data["state"] == "done"
    assert set(song.data["tracks"]) == set(TRACKS)
    assert (song.folder / "Drums.wav").exists() and (song.folder / "Drums" / "Kick.wav").exists()
    original = audio.read(tune)
    for stage in song.stages:
        source = audio.read(song.file(stage.source)) if stage.source else original
        if stage.key == "beat":
            continue  # the melody takes what it leaves
        assert np.allclose(sum(audio.read(song.file(k)) for k in (*stage.tracks, *stage.without)), source, atol=1e-4)
    assert not song.original.exists() and not list(song.folder.glob(f"{songs.WORK}*"))


def test_progress_only_rises_and_reaches_the_end(tune):
    song, seen = songs.create(tune), []
    song.request(PARTS)
    engine.split(song, seen.append, share_out)
    totals = [p["total"] for p in seen]
    assert totals == sorted(totals) and totals[-1] == 1
    assert {p["stage"] for p in seen} == {s.key for s in song.stages}


def test_a_part_brings_the_ones_it_comes_from():
    assert with_needed(["drums"]) == ["vocals", "instruments", "drums"]
    assert with_needed(["backing"]) == ["vocals", "backing"]
    with pytest.raises(ValueError, match="unknown part: whistle"):
        with_needed(["whistle"])


def test_every_instrument_of_a_cut_reaches_its_stage():
    for stage in STAGES:
        assert set(stage.outputs) <= set(models.CUTS.get(stage.model, stage.outputs))


def test_the_same_song_can_be_had_in_both_qualities(tune):
    normal, better = split(tune, "instruments"), split(tune, "instruments", best=True)
    assert (normal.id, better.id) == ("Tune", "Tune (2)")
    assert set(normal.data["tracks"]) == set(better.data["tracks"])
    assert songs.create(tune, best=True).id == better.id


@pytest.mark.parametrize("seconds", [1, 5, 21.3])
def test_the_chunks_join_without_a_trace(seconds):
    import torch
    sound = torch.rand(2, int(seconds * audio.SAMPLE_RATE))
    seen = []
    halves = best.in_chunks(lambda chunk: torch.stack([chunk, chunk / 2]), sound, seen.append)
    assert torch.allclose(halves, torch.stack([sound, sound / 2]), atol=1e-5) and seen[-1] == 1


def test_the_download_counts_every_missing_model_once(tmp_path, monkeypatch):
    class Separator:
        def __init__(self, folder, report, model):
            self.folder, self.report = folder, report

        def download_model_files(self, model):
            for fraction in (0.5, 1):
                self.report("downloading", fraction)

    monkeypatch.setattr(engine, "_open_separator", Separator)
    (tmp_path / "BS-Roformer-SW.ckpt").touch()
    seen = []
    engine.download_models(lambda done, total, left: seen.append((done, total)))
    everything = sum(models.SIZES.values()) - models.SIZES["BS-Roformer-SW.ckpt"]
    assert seen == sorted(seen) and seen[-1] == (everything, everything)


def test_asking_for_more_only_does_what_is_missing(tune):
    song, used = split(tune, "vocals"), []
    assert song.request(["backing"])
    engine.split(song, splitter=lambda stage, *rest: used.append(stage.key) or share_out(stage, *rest))
    assert used == ["backing"]
    assert not song.request(["vocals"]) and song.data["parts"] == ["vocals", "backing"]


def test_same_file_is_not_repeated_but_another_with_the_same_name_is_kept(tune, tmp_path):
    first = songs.create(tune)
    assert songs.create(tune).id == first.id
    another = tmp_path / "another" / tune.name
    another.parent.mkdir()
    sf.write(another, np.zeros((1000, 2)), audio.SAMPLE_RATE)
    assert songs.create(another).id == "Tune (2)"


def test_asking_for_the_process_does_not_prevent_claiming(tune):
    song = songs.create(tune)
    with song.claim():
        assert song.process() == os.getpid()
    with (song.folder / ".process").open() as query:
        assert system.lock(query, shared=True)
        threading.Timer(0.2, query.close).start()
        with song.claim():
            pass
    assert song.process() is None


def test_cancelling_keeps_the_finished_tracks(tune):
    song = songs.create(tune)
    song.request(PARTS)

    def cancelled_in_the_second(stage, *rest):
        if stage.key == "backing":
            raise KeyboardInterrupt
        return share_out(stage, *rest)
    with pytest.raises(KeyboardInterrupt):
        engine.split(song, splitter=cancelled_in_the_second)
    song = songs.find(song.id)
    assert song.data["state"] == "cancelled" and list(song.data["tracks"]) == ["vocals", "instrumental"]


def test_cancelling_stops_the_process_and_cleans_up(tune, output):
    song = songs.create(tune)
    song.request(["vocals"])
    (song.folder / ".process").write_text("999999")  # from a process that died abruptly
    program = ("import sys, time; from stem_garden import cli, engine; sys.argv = ['stem-garden', 'resume', 'Tune'];"
               "engine.split.__defaults__ = (print, lambda *_: time.sleep(60)); cli.main()")
    environment = os.environ | {"STEM_GARDEN_OUTPUT": str(output), "PYTHONPATH": os.pathsep.join(sys.path)}
    job = subprocess.Popen([sys.executable, "-c", program], env=environment)
    deadline = time.monotonic() + 30
    while not list(song.folder.glob(f"{songs.WORK}*/source.wav")):
        assert time.monotonic() < deadline and job.poll() is None
        time.sleep(0.05)
    song = songs.find(song.id)
    assert song.data["state"] == "splitting"
    song.cancel()
    assert job.wait(5) and songs.find(song.id).data["state"] == "cancelled"
    assert not list(song.folder.glob(f"{songs.WORK}*"))
    song.delete()
    assert not song.folder.exists()


def test_reading_the_record_while_it_is_written(tune):
    song = songs.create(tune)
    writer = threading.Thread(target=lambda: [song.save(progress=i) for i in range(300)])
    writer.start()
    while writer.is_alive():
        songs.find(song.id)
    assert songs.find(song.id).data["progress"] == 299


def test_a_file_without_audio_leaves_no_folder(tmp_path, output):
    wrong = tmp_path / "note.txt"
    wrong.write_text("año", encoding="utf-8")
    with pytest.raises(ValueError, match="could not read"):
        songs.create(wrong)
    assert not list(output.iterdir())


def test_a_model_error_is_recorded_and_can_be_resumed(tune):
    song = songs.create(tune)
    song.request(["vocals"])
    with pytest.raises(RuntimeError):
        engine.split(song, splitter=lambda *_: {})
    song = songs.find(song.id)
    assert song.data["state"] == "error" and "did not return" in song.data["error"]
    assert song.request(["vocals"])
    engine.split(song, splitter=share_out)
    assert song.data["state"] == "done"


def test_a_dead_process_is_noticed(tune):
    song = songs.create(tune)
    song.request(["vocals"])
    song.save(state="splitting", requested=time.time() - 2 * songs.STARTUP)
    assert songs.find(song.id).data["state"] == "error"
    with song.claim():
        assert songs.find(song.id).data["state"] == "splitting"
        with pytest.raises(ValueError, match="already being split"), songs.find(song.id).claim():
            pass


def test_splitting_as_json_and_the_errors(tune, monkeypatch, capsys):
    monkeypatch.setattr(engine.split, "__defaults__", (engine.split.__defaults__[0], share_out))
    monkeypatch.setattr("sys.argv", ["stem-garden", "split", str(tune), "--parts", "vocals", "--json"])
    cli.main()
    events = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert events[0]["event"] == "progress" and events[-1]["event"] == "done"
    assert "shape" not in events[-1]["tracks"]["vocals"]
    monkeypatch.setattr("sys.argv", ["stem-garden", "show", "nothing", "--json"])
    with pytest.raises(SystemExit) as finish:
        cli.main()
    assert finish.value.code == 1 and json.loads(capsys.readouterr().out)["event"] == "error"


@pytest.fixture
def web(monkeypatch):
    monkeypatch.setattr(server, "_resume", lambda song: engine.split(song, splitter=share_out))
    service = server.Server(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=service.serve_forever, daemon=True).start()

    def request(method, route, body=None, own=True, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", service.server_port)
        connection.request(method, route, body, ({"X-Stem-Garden": "1"} if own else {}) | headers)
        response = connection.getresponse()
        return response.status, response.read(), response.headers["Content-Type"]
    yield request
    service.shutdown()
    service.server_close()


def test_the_web_from_start_to_finish(web, tune):
    status, body, _ = web("POST", f"/api/songs?parts=drums,backing&name={quote('Canción ñ.wav')}", tune.read_bytes())
    assert status == 200 and json.loads(body)["id"] == "Canción ñ"
    route = f"/api/songs/{quote('Canción ñ')}"
    assert json.loads(web("GET", "/api/songs")[1])[0]["state"] == "done"
    chunk, _ = sf.read(io.BytesIO(web("GET", f"{route}/sound/vocals?start=10&count=5000")[1]))
    assert np.allclose(chunk, audio.read(songs.find("Canción ñ").file("vocals"), 10, 5000), atol=1e-4)
    assert web("GET", "/")[0] == 200 and "javascript" in web("GET", "/app.js")[2]
    assert web("DELETE", route)[0] == 200
    assert json.loads(web("GET", "/api/songs")[1]) == []


def test_the_settings_hold_for_every_new_song(web, tune, tmp_path, monkeypatch):
    monkeypatch.delenv("STEM_GARDEN_OUTPUT")
    chosen = tmp_path / "Mis canciones"
    assert web("POST", "/api/settings?format=wav&output=songs")[0] == 400
    assert web("POST", f"/api/settings?format=mp3&output={quote(str(chosen))}")[0] == 400
    assert json.loads(web("GET", "/api/settings")[1])["best"] is False
    assert web("POST", f"/api/settings?best=true&format=flac&output={quote(str(chosen))}")[0] == 200
    web("POST", "/api/songs?parts=vocals&name=Tune.wav", tune.read_bytes())
    song = songs.find("Tune")
    assert song.data["best"] and song.file("vocals") == chosen / "Tune" / "Vocals.flac"
    assert sf.info(song.file("vocals")).subtype == "PCM_24"


def test_the_web_rejects_outsiders(web, tune, output):
    split(tune, "vocals")
    assert web("GET", "/api/songs", Host="evil.com:80")[0] == 403
    assert web("DELETE", "/api/songs/Tune", own=False)[0] == 403
    assert web("GET", "/..%2Fcli.py")[0] == 404
    assert web("DELETE", "/api/songs/..")[0] == 400
    assert (output / "Tune").exists()
