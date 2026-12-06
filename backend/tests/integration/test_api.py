"""REST + WebSocket API, in process with the in-memory adapters (PT.5)."""

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect

from cricinsights.bootstrap import build_container
from cricinsights.entrypoints.api.main import create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app(build_container())) as c:
        yield c


@pytest.fixture
def match_id(client: TestClient) -> str:
    matches = client.get("/api/v1/matches").json()
    return str(matches[0]["id"])


def command(client: TestClient, match_id: str, **body: Any) -> dict[str, Any]:
    response = client.post(f"/api/v1/matches/{match_id}/replay", json=body)
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()
    return data


def next_of_type(ws: WebSocketTestSession, kind: str) -> dict[str, Any]:
    while True:
        message: dict[str, Any] = ws.receive_json()
        if message["type"] == kind:
            return message


def catch_up(ws: WebSocketTestSession, target_seq: int) -> tuple[list[int], dict[str, Any]]:
    """Read until the client view reaches ``target_seq``.

    Returns the seq each message moved the view to, and the last message read.
    """
    seen: list[int] = []
    message: dict[str, Any] = {}
    while not seen or seen[-1] < target_seq:
        message = ws.receive_json()
        if message["type"] == "ball":
            seen.append(message["seq"])
        elif message["type"] == "snapshot":
            assert [b["seq"] for b in message["balls"]] == list(range(1, message["last_seq"] + 1))
            seen.append(message["last_seq"])
    return seen, message


# --- REST -------------------------------------------------------------------------


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_match_list_and_detail(client: TestClient, match_id: str) -> None:
    (summary,) = client.get("/api/v1/matches").json()
    assert summary["status"] == "upcoming"
    assert {summary["home"]["short_name"], summary["away"]["short_name"]} == {"GT", "RCB"}
    detail = client.get(f"/api/v1/matches/{match_id}").json()
    assert set(detail) == {"summary", "header", "info", "last_seq", "insights"}
    assert detail["header"] is None
    assert detail["info"]["venue"] == "Narendra Modi Stadium, Ahmedabad"


@pytest.mark.parametrize(
    "suffix", ["", "/scorecard", "/balls", "/charts", "/pressure", "/win-probability", "/replay"]
)
def test_unknown_match_is_404(client: TestClient, suffix: str) -> None:
    assert client.get(f"/api/v1/matches/not-a-match{suffix}").status_code == 404


def test_unknown_match_replay_command_is_404(client: TestClient) -> None:
    response = client.post("/api/v1/matches/nope/replay", json={"action": "play"})
    assert response.status_code == 404


def test_step_then_read_every_endpoint(client: TestClient, match_id: str) -> None:
    assert client.get(f"/api/v1/matches/{match_id}/replay").json()["state"] == "idle"
    for _ in range(8):
        status = command(client, match_id, action="step")
    assert (status["state"], status["position"]) == ("paused", 8)

    detail = client.get(f"/api/v1/matches/{match_id}").json()
    assert detail["summary"]["status"] == "live"
    assert detail["header"]["innings_no"] == 1
    assert detail["last_seq"] == 8

    balls = client.get(f"/api/v1/matches/{match_id}/balls", params={"since_seq": 5}).json()
    assert [b["seq"] for b in balls["balls"]] == [6, 7, 8]
    scorecard = client.get(f"/api/v1/matches/{match_id}/scorecard").json()
    assert len(scorecard["innings"]) == 1
    charts = client.get(f"/api/v1/matches/{match_id}/charts").json()
    assert len(charts["innings"]) == 1


def test_finish_gives_the_official_result(client: TestClient, match_id: str) -> None:
    status = command(client, match_id, action="finish")
    assert status["state"] == "finished"
    assert status["position"] == status["total"]
    (summary,) = client.get("/api/v1/matches").json()
    assert summary["status_text"] == "Royal Challengers Bengaluru won by 5 wickets"
    scorecard = client.get(f"/api/v1/matches/{match_id}/scorecard").json()
    totals = [(i["runs"], i["wickets"], i["overs"]) for i in scorecard["innings"]]
    assert totals == [(155, 8, "20.0"), (161, 5, "18.0")]
    by_innings = client.get(f"/api/v1/matches/{match_id}/balls", params={"innings": 2}).json()
    assert {b["innings_no"] for b in by_innings["balls"]} == {2}


def test_info_shows_the_xi_and_the_impact_player_only_once_used(
    client: TestClient, match_id: str
) -> None:
    def teams() -> dict[str, dict[str, Any]]:
        info = client.get(f"/api/v1/matches/{match_id}").json()["info"]
        return {t["team"]["short_name"]: t for t in info["teams"]}

    before = teams()
    assert [len(t["players"]) for t in before.values()] == [11, 11]
    assert all(t["impact_player"] is None for t in before.values())
    names = {p["name"] for t in before.values() for p in t["players"]}
    assert not names & {"VR Iyer", "M Prasidh Krishna"}  # never part of the XI
    assert {"JA Duffy", "R Tewatia"} <= names

    command(client, match_id, action="finish")
    after = teams()
    rcb, gt = after["RCB"]["impact_player"], after["GT"]["impact_player"]
    assert (rcb["player"]["name"], rcb["replaced"], rcb["innings_no"], rcb["over"]) == (
        "VR Iyer",
        "JA Duffy",
        1,
        15,
    )
    assert (gt["player"]["name"], gt["replaced"], gt["innings_no"], gt["over"]) == (
        "M Prasidh Krishna",
        "R Tewatia",
        2,
        1,
    )
    assert len(after["GT"]["players"]) == 11


def test_reset_and_speed(client: TestClient, match_id: str) -> None:
    command(client, match_id, action="step")
    status = command(client, match_id, action="speed", speed=60)
    assert status["speed"] == 60
    assert status["seconds_per_ball"] == pytest.approx(40 / 60)
    status = command(client, match_id, action="reset")
    assert (status["state"], status["position"]) == ("idle", 0)
    assert client.get(f"/api/v1/matches/{match_id}").json()["last_seq"] == 0


@pytest.mark.parametrize(
    "body",
    [{"action": "speed"}, {"action": "speed", "speed": 0.1}, {"action": "speed", "speed": 9999}],
)
def test_bad_speed_is_422(client: TestClient, match_id: str, body: dict[str, Any]) -> None:
    assert client.post(f"/api/v1/matches/{match_id}/replay", json=body).status_code == 422


def test_unknown_action_is_422(client: TestClient, match_id: str) -> None:
    response = client.post(f"/api/v1/matches/{match_id}/replay", json={"action": "rewind"})
    assert response.status_code == 422


def test_openapi_documents_ws_messages(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()
    names = set(schema["components"]["schemas"])
    assert {
        "SnapshotMessage",
        "CorrectionMessage",
        "BallMessage",
        "ReplayMessage",
        "HeartbeatMessage",
    } <= names
    assert client.get("/api/v1/ws-messages").json() == {"type": "heartbeat", "last_seq": 0}


# --- WebSocket ------------------------------------------------------------------------


def test_ws_snapshot_then_balls_in_seq_order(client: TestClient, match_id: str) -> None:
    command(client, match_id, action="step")
    with client.websocket_connect(f"/ws/matches/{match_id}") as ws:
        snapshot = ws.receive_json()
        assert snapshot["type"] == "snapshot"
        assert snapshot["last_seq"] == 1
        assert len(snapshot["balls"]) == 1
        for _ in range(3):
            command(client, match_id, action="step")
        seqs, last = catch_up(ws, 4)
        assert seqs == sorted(seqs)
        assert seqs[-1] == 4
        assert last["replay"]["position"] == 4


def test_ws_streams_live_replay(client: TestClient, match_id: str) -> None:
    command(client, match_id, action="speed", speed=240)
    with client.websocket_connect(f"/ws/matches/{match_id}") as ws:
        assert ws.receive_json()["type"] == "snapshot"
        command(client, match_id, action="play")
        messages = [next_of_type(ws, "ball") for _ in range(5)]
        command(client, match_id, action="pause")
    seqs = [m["seq"] for m in messages]
    assert seqs == list(range(seqs[0], seqs[0] + 5))
    last = messages[-1]
    assert last["match"]["header"]["innings_no"] == 1
    assert last["ball"]["seq"] == last["seq"]


def test_ws_finish_catches_up_with_one_snapshot(client: TestClient, match_id: str) -> None:
    with client.websocket_connect(f"/ws/matches/{match_id}") as ws:
        assert ws.receive_json()["last_seq"] == 0
        total = command(client, match_id, action="finish")["total"]
        seqs, last = catch_up(ws, total)
        assert last["match"]["summary"]["status"] == "completed"
    assert len(seqs) < 5  # a backlog is coalesced, not replayed ball by ball


def test_pressure_rest(client: TestClient, match_id: str) -> None:
    url = f"/api/v1/matches/{match_id}/pressure"
    assert client.get(url).json()["innings"] == []
    assert client.get(url, params={"innings": 1}).status_code == 404  # not started yet
    for _ in range(8):
        command(client, match_id, action="step")
    body = client.get(url).json()
    points = body["innings"][0]["points"]
    legal = [p["legal_ball"] for p in points]
    assert legal == list(range(1, len(legal) + 1))
    assert all(0 <= p["pi"] <= 100 for p in points)
    assert body["config_version"] == "pressure_v2"
    assert body["profile"] == "IPL"
    assert client.get(url, params={"innings": 1}).json()["innings"][0]["points"] == points
    assert client.get(url, params={"innings": 0}).status_code == 422


def test_ws_pressure_follows_each_legal_ball(client: TestClient, match_id: str) -> None:
    with client.websocket_connect(f"/ws/matches/{match_id}") as ws:
        assert ws.receive_json()["type"] == "snapshot"
        seen: list[tuple[str, int]] = []
        for _ in range(12):
            command(client, match_id, action="step")
            ball = next_of_type(ws, "ball")
            seen.append(("ball", ball["seq"]))
            message = ws.receive_json()
            if message["type"] == "pressure":
                assert message["seq"] == ball["seq"]
                assert message["point"]["seq"] == ball["seq"]
                seen.append(("pressure", message["seq"]))
    rest = client.get(f"/api/v1/matches/{match_id}/pressure").json()["innings"][0]["points"]
    assert [seq for kind, seq in seen if kind == "pressure"] == [p["seq"] for p in rest]


def test_win_probability_rest(client: TestClient, match_id: str) -> None:
    url = f"/api/v1/matches/{match_id}/win-probability"
    assert [p["first_team_pct"] for p in client.get(url).json()["points"]] == [50.0]
    for _ in range(6):
        command(client, match_id, action="step")
    body = client.get(url).json()
    assert body["config_version"] == "win_probability_v1"
    assert body["first_team"]["short_name"] == "GT"
    assert [p["match_ball"] for p in body["points"]][:2] == [0, 1]


def test_ws_ball_messages_carry_live_insights(client: TestClient, match_id: str) -> None:
    with client.websocket_connect(f"/ws/matches/{match_id}") as ws:
        first = ws.receive_json()
        assert first["match"]["insights"]["win"]["first_team_pct"] == 50.0
        assert first["match"]["insights"]["pressure"] is None
        command(client, match_id, action="step")
        ball = next_of_type(ws, "ball")
        insights = ball["match"]["insights"]
        assert insights["pressure"]["seq"] == ball["seq"] == 1
        assert insights["pressure_reason"] is not None
        assert insights["win"]["first_team_pct"] + insights["win"]["second_team_pct"] == 100.0


def test_balls_carry_alerts_matching_the_scorecard(client: TestClient, match_id: str) -> None:
    command(client, match_id, action="finish")
    balls = client.get(f"/api/v1/matches/{match_id}/balls").json()["balls"]
    scorecard = client.get(f"/api/v1/matches/{match_id}/scorecard").json()["innings"]

    def seqs(kind: str) -> list[int]:
        return [b["seq"] for b in balls for a in b["alerts"] if a["type"] == kind]

    assert seqs("wicket") == [b["seq"] for b in balls if b["is_wicket"]]
    assert seqs("four") == [b["seq"] for b in balls if b["is_four"]]
    assert seqs("six") == [b["seq"] for b in balls if b["is_six"]]
    batters = [r for i in scorecard for r in i["batting"]]
    bowlers = [r for i in scorecard for r in i["bowling"]]
    assert len(seqs("fifty")) == sum(r["runs"] >= 50 for r in batters) == 2
    assert len(seqs("hundred")) == sum(r["runs"] >= 100 for r in batters)
    assert len(seqs("five_for")) == sum(r["wickets"] >= 5 for r in bowlers)
    fifties = [a["title"] for b in balls for a in b["alerts"] if a["type"] == "fifty"]
    assert fifties == ["Fifty for Washington Sundar", "Fifty for V Kohli"]

    # Pressure: exactly the legal balls where the band rises into High or Extreme.
    rank = {"Low": 0, "Building": 1, "High": 2, "Extreme": 3}
    expected: list[int] = []
    for innings in client.get(f"/api/v1/matches/{match_id}/pressure").json()["innings"]:
        previous = -1
        for point in innings["points"]:
            if rank[point["band"]] >= rank["High"] and rank[point["band"]] > previous:
                expected.append(point["seq"])
            previous = rank[point["band"]]
    assert seqs("pressure") == expected
    assert expected


def test_ws_ball_message_carries_its_alerts(client: TestClient, match_id: str) -> None:
    with client.websocket_connect(f"/ws/matches/{match_id}") as ws:
        assert ws.receive_json()["type"] == "snapshot"
        live: dict[int, list[dict[str, Any]]] = {}
        for _ in range(20):
            command(client, match_id, action="step")
            ball = next_of_type(ws, "ball")["ball"]
            live[ball["seq"]] = ball["alerts"]
    rest = client.get(f"/api/v1/matches/{match_id}/balls").json()["balls"]
    assert live == {b["seq"]: b["alerts"] for b in rest}
    assert any(live.values())


def test_ws_correction_sends_correction_message(client: TestClient, match_id: str) -> None:
    app = client.app
    assert isinstance(app, FastAPI)
    c = app.state.container
    for _ in range(3):
        command(client, match_id, action="step")
    with client.websocket_connect(f"/ws/matches/{match_id}") as ws:
        snap = ws.receive_json()
        assert snap["type"] == "snapshot"
        assert snap["last_seq"] == 3
        first_event = c.replay_events[0]
        amended = first_event.model_copy(update={"version": 2, "runs_bat": 4, "is_boundary": True})
        c.ingest(amended)
        msg = next_of_type(ws, "correction")
        assert msg["last_seq"] == 4
        assert msg["balls"][0]["seq"] == 1
        assert msg["balls"][0]["runs"] == 4
        assert msg["balls"][0]["is_four"] is True
        assert msg["match"]["header"]["runs"] > snap["match"]["header"]["runs"]


def test_ws_reset_sends_fresh_snapshot(client: TestClient, match_id: str) -> None:
    command(client, match_id, action="step")
    with client.websocket_connect(f"/ws/matches/{match_id}") as ws:
        assert ws.receive_json()["last_seq"] == 1
        command(client, match_id, action="reset")
        snapshot = next_of_type(ws, "snapshot")
        assert snapshot["last_seq"] == 0
        assert snapshot["balls"] == []


def test_ws_unknown_match_is_closed(client: TestClient) -> None:
    with (
        pytest.raises(WebSocketDisconnect) as excinfo,
        client.websocket_connect("/ws/matches/nope") as ws,
    ):
        ws.receive_json()
    assert excinfo.value.code == 4404
