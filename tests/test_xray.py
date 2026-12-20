"""ovos-xray against a real ovos-core IntentService on a FakeBus: a sentence
goes through the pipeline and comes out as ovos.xray.turn, step by step."""
import os
import subprocess
import sys
import time

import pytest
from ovos_bus_client.message import Message
from ovos_utils.fakebus import FakeBus

import ovos_xray
from ovos_xray import _startup


def wait(cond, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


@pytest.fixture(scope="module")
def ovos():
    """An IntentService started after install(), as in ovos-core with ovos_xray.pth."""
    from ovos_core.intent_services.service import IntentService
    assert ovos_xray.install() is True
    bus = FakeBus()
    sent = []
    bus.on("ovos.xray.turn", lambda m: sent.append(Message.deserialize(m) if isinstance(m, str) else m))
    service = IntentService(bus)
    yield bus, sent, service
    service.shutdown()


def test_place():
    assert ovos_xray.place("ovos-stt-plugin-browser") == "browser"
    assert ovos_xray.place("ovos-tts-plugin-piper") == "device"
    assert ovos_xray.place("ovos-stt-plugin-server") == "server"
    assert ovos_xray.place(None) == ""


def test_attached_to_the_intent_services_bus(ovos):
    bus, _, _ = ovos
    assert ovos_xray._bus is bus


IDS = []   # the sentences' ids, as ovos-core gave them


def ask(bus, sent, text):
    """Say `text` (typed), and wait for its first ovos.xray.turn; its id."""
    sent.clear()
    bus.emit(Message("recognizer_loop:utterance", {"utterances": [text], "lang": "en-US"}))
    assert wait(lambda: sent), "no ovos.xray.turn"
    IDS.append(sent[0].data["id"])
    return IDS[-1]


def final_of(sent, uid):
    assert wait(lambda: any(t.data.get("final") and t.data["id"] == uid for t in sent)), "no final ovos.xray.turn"
    return [t for t in sent if t.data.get("final") and t.data["id"] == uid][-1].data


def test_a_sentence_step_by_step(ovos):
    bus, sent, _ = ovos
    uid = ask(bus, sent, "what is the airspeed of a swallow")
    first, final = sent[0].data, final_of(sent, uid)
    assert first["final"] is False and final["id"] == uid
    assert final["session"] == "default"
    assert final["heard"]["text"] == "what is the airspeed of a swallow"
    assert final["heard"]["spoken"] is False          # typed: no microphone opened for it
    assert final["pipeline"], "the pipeline it went through"
    assert final["stages"] and all(s["result"] in ("no", "match", "rejected") for s in final["stages"])
    assert all("ms" in s and s["lang"] for s in final["stages"])
    assert final["winner"] is None                    # nothing installed answers it
    assert "network" in final and "t1" in final


@pytest.mark.parametrize("listening,said", [("recognizer_loop:record_begin", ("speak",)),
                                            ("ovos.listener.record.started", ("ovos.utterance.speak",)),
                                            ("ovos.listener.record.started", ("ovos.utterance.speak", "speak"))])
def test_spoken_and_what_was_said(ovos, listening, said):
    bus, sent, _ = ovos
    bus.emit(Message(listening))
    uid = ask(bus, sent, "hello there")
    for name in said:
        bus.emit(Message(name, {"utterance": "Hello!"}, {"utterance_id": uid, "skill_id": "hello.test"}))
    final = final_of(sent, uid)
    assert final["heard"]["spoken"] is True
    assert final["said"] == ["Hello!"] and final["speaker"] == "hello.test"


def test_what_left_the_device_from_the_network_log(ovos):
    bus, sent, _ = ovos
    uid = ask(bus, sent, "weather")
    bus.emit(Message("ovos.network.request", {"t": int(time.time() * 1000), "host": "api.example.com",
                                              "who": "ovos-skill-weather", "kind": "web"}))
    final = final_of(sent, uid)
    assert [e["host"] for e in final["network"]] == ["api.example.com"]
    assert final["network"][0]["for_this"] is False   # not asked by anyone who worked on it


def test_asked_on_the_bus(ovos):
    bus, _, _ = ovos
    ping = bus.wait_for_response(Message("ovos.xray.ping"), timeout=5)
    assert ping and ping.data["available"] is True and ping.data["depth"] in (2, 3)
    assert ping.data["screen"] is False               # nothing shows it yet
    bus.emit(Message("ovos.xray.screen", {"id": "emkay", "on": True}))
    assert bus.wait_for_response(Message("ovos.xray.ping"), timeout=5).data["screen"] is True
    bus.emit(Message("ovos.xray.screen", {"id": "emkay", "on": False}))
    assert bus.wait_for_response(Message("ovos.xray.ping"), timeout=5).data["screen"] is False
    turns = bus.wait_for_response(Message("ovos.xray.turns"), timeout=5)
    assert turns and [t["id"] for t in turns.data["turns"]][-3:] == IDS[-3:]
    last = bus.wait_for_response(Message("ovos.xray.last"), timeout=5)
    assert last.data["turn"]["id"] == IDS[-1]
    code = bus.wait_for_response(Message("ovos.xray.code", {"id": IDS[0], "part": "winner"}), timeout=5)
    assert code.data["error"] == "none"               # no winner, nothing to show
    stage = next(t for t in ovos_xray._turns if t["id"] == IDS[0])["stages"][0]["id"]
    code = bus.wait_for_response(Message("ovos.xray.code", {"id": IDS[0], "part": f"stage:{stage}"}), timeout=5)
    assert code.data.get("lines") and code.data.get("file"), code.data


def test_unknown_hook():
    with pytest.raises(TypeError):
        ovos_xray.install(no_such_hook=lambda: None)


def test_hooks_win():
    ovos_xray._hooks["net_recent"] = lambda since: [{"t": since + 1, "host": "h", "who": "emkay", "kind": "web"}]
    try:
        turn = {"heard": {}, "winner": None}
        assert ovos_xray._network(turn, 0, 10) == [{"t": 1, "host": "h", "kind": "web", "who": "emkay",
                                                     "for_this": True}]
    finally:
        ovos_xray._hooks["net_recent"] = None


def test_startup_only_in_ovos_core(monkeypatch):
    monkeypatch.delenv("OVOS_XRAY", raising=False)
    monkeypatch.setattr(_startup, "_program", lambda: "ovos-core")
    assert _startup.wanted()
    monkeypatch.setattr(_startup, "_program", lambda: "ovos_core")
    assert _startup.wanted()
    monkeypatch.setattr(_startup, "_program", lambda: "ovos-audio")
    assert not _startup.wanted()
    monkeypatch.setenv("OVOS_XRAY", "1")
    assert _startup.wanted()


def test_startup_hook_in_a_fresh_process():
    """The import hook switches it on as ovos-core imports its intent service."""
    env = dict(os.environ, OVOS_XRAY="1")
    code = ("import ovos_xray._startup, sys; assert 'ovos_bus_client' not in sys.modules; "
            "import ovos_core.intent_services.service as s; print(s.IntentService._ovos_xray)")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120)
    assert out.stdout.strip() == "True", out.stderr
