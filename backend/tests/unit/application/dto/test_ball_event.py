from typing import Any
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from cricinsights.application.dto.ball_event import BallEvent
from cricinsights.domain.models.ball import ExtrasType, PlacementSource, WicketKind

STRIKER = uuid4()
NON_STRIKER = uuid4()
BOWLER = uuid4()
FIELDER = uuid4()


def payload(**overrides: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "event_id": str(uuid4()),
        "provider": "cricsheet",
        "provider_event_id": "1535465-1-0.1",
        "version": 1,
        "match_id": str(uuid4()),
        "innings_no": 1,
        "seq": 1,
        "over_no": 0,
        "ball_in_over": 1,
        "legal_ball": True,
        "bowler_id": str(BOWLER),
        "striker_id": str(STRIKER),
        "non_striker_id": str(NON_STRIKER),
        "runs_bat": 0,
        "extras_type": "none",
        "extras_runs": 0,
        "is_boundary": False,
        "occurred_at": "2026-05-31T14:00:00Z",
        "received_at": "2026-05-31T14:00:01Z",
    }
    data.update(overrides)
    return data


def test_plain_dot_ball() -> None:
    event = BallEvent.model_validate(payload())
    ball = event.to_domain()
    assert ball.is_legal
    assert ball.total_runs == 0
    assert ball.striker_id == str(STRIKER)


@pytest.mark.parametrize(
    ("extras_type", "runs", "legal", "field"),
    [
        ("wide", 1, False, "wides"),
        ("noball", 1, False, "noballs"),
        ("bye", 2, True, "byes"),
        ("legbye", 1, True, "legbyes"),
        ("penalty", 5, True, "penalty"),
    ],
)
def test_every_single_extras_type(extras_type: str, runs: int, legal: bool, field: str) -> None:
    event = BallEvent.model_validate(
        payload(extras_type=extras_type, extras_runs=runs, legal_ball=legal)
    )
    extras = event.extras()
    assert getattr(extras, field) == runs
    assert extras.total == runs
    assert extras.primary_type is ExtrasType(extras_type)
    assert event.to_domain().is_legal is legal


def test_combined_noball_and_byes_via_detail() -> None:
    event = BallEvent.model_validate(
        payload(
            extras_type="noball",
            extras_runs=3,
            legal_ball=False,
            extras_detail={"noballs": 1, "byes": 2},
        )
    )
    ball = event.to_domain()
    assert ball.bowler_runs == 1
    assert ball.extras.byes == 2


def test_noball_boundary_off_bat() -> None:
    event = BallEvent.model_validate(
        payload(extras_type="noball", extras_runs=1, legal_ball=False, runs_bat=6, is_boundary=True)
    )
    assert event.to_domain().total_runs == 7


def test_caught_wicket_with_fielder() -> None:
    event = BallEvent.model_validate(
        payload(
            wicket={
                "kind": "caught",
                "player_out_id": str(STRIKER),
                "fielder_ids": [str(FIELDER)],
            }
        )
    )
    wicket = event.to_domain().wicket
    assert wicket is not None
    assert wicket.kind is WicketKind.CAUGHT
    assert wicket.fielder_ids == (str(FIELDER),)


def test_run_out_of_non_striker() -> None:
    event = BallEvent.model_validate(
        payload(runs_bat=1, wicket={"kind": "run out", "player_out_id": str(NON_STRIKER)})
    )
    assert event.wicket is not None
    assert event.wicket.player_out_id == NON_STRIKER


@pytest.mark.parametrize(
    "placement",
    [
        {"zone": 5, "depth": "outer", "source": "parsed"},
        {"x": 0.25, "y": 0.75, "source": "provider"},
        {"zone": 12, "depth": "inner", "x": 0.4, "y": 0.6, "source": "provider"},
    ],
)
def test_placement_sources(placement: dict[str, Any]) -> None:
    event = BallEvent.model_validate(payload(runs_bat=4, is_boundary=True, placement=placement))
    domain_placement = event.to_domain().placement
    assert domain_placement is not None
    assert domain_placement.source is PlacementSource(placement["source"])


def test_delivery_details_are_optional() -> None:
    event = BallEvent.model_validate(
        payload(delivery={"line": "off", "length": "good", "speed_kmh": 141.2, "type": "seam"})
    )
    assert event.delivery is not None
    assert event.delivery.speed_kmh == 141.2


def test_event_is_immutable() -> None:
    event = BallEvent.model_validate(payload())
    with pytest.raises(ValidationError):
        event.seq = 2


def test_json_round_trip() -> None:
    event = BallEvent.model_validate(payload(runs_bat=4, is_boundary=True))
    again = BallEvent.model_validate_json(event.model_dump_json())
    assert again == event
    assert isinstance(again.match_id, UUID)


@pytest.mark.parametrize(
    "overrides",
    [
        # schema-level
        {"version": 0},
        {"seq": 0},
        {"innings_no": 5},
        {"runs_bat": -1},
        {"extras_type": "overthrow"},
        {"striker_id": "not-a-uuid"},
        {"occurred_at": "2026-05-31T14:00:00"},  # naive datetime
        {"unknown_field": 1},
        {"provider": ""},
        # extras consistency
        {"extras_type": "none", "extras_runs": 1},
        {"extras_type": "wide", "extras_runs": 0, "legal_ball": False},
        {"extras_type": "wide", "extras_runs": 1, "legal_ball": True},
        {"extras_type": "bye", "extras_runs": 1, "legal_ball": False},
        {
            "extras_type": "noball",
            "extras_runs": 2,
            "legal_ball": False,
            "extras_detail": {"noballs": 1, "byes": 2},
        },
        {
            "extras_type": "bye",
            "extras_runs": 3,
            "legal_ball": False,
            "extras_detail": {"noballs": 1, "byes": 2},
        },
        {
            "extras_type": "wide",
            "extras_runs": 2,
            "legal_ball": False,
            "extras_detail": {"wides": 1, "byes": 1},
        },
        # cricket rules (domain)
        {"runs_bat": 3, "is_boundary": True},
        {"extras_type": "wide", "extras_runs": 1, "legal_ball": False, "runs_bat": 1},
        {"non_striker_id": str(STRIKER)},
        {"bowler_id": str(STRIKER)},
        {
            "extras_type": "noball",
            "extras_runs": 1,
            "legal_ball": False,
            "wicket": {"kind": "bowled", "player_out_id": str(STRIKER)},
        },
        {"wicket": {"kind": "caught", "player_out_id": str(NON_STRIKER)}},
        {"wicket": {"kind": "run out", "player_out_id": str(FIELDER)}},
        {"wicket": {"kind": "vanished", "player_out_id": str(STRIKER)}},
        # placement
        {"placement": {"x": 1.5, "y": 0.2, "source": "provider"}},
        {"placement": {"zone": 0, "source": "parsed"}},
        {"placement": {"zone": 3, "source": "guessed"}},
        {"placement": {"source": "provider"}},
    ],
)
def test_invalid_payloads_are_rejected(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        BallEvent.model_validate(payload(**overrides))
