import pytest

from price_witness.diagnose import diagnose
from price_witness.models import Verdict
from tests.conftest import BLOCKS

EXPECTED = {
    "datadome": (Verdict.CHALLENGE, "datadome"),
    "datadome-2": (Verdict.CHALLENGE, "datadome"),
    "perimeterx": (Verdict.CHALLENGE, "human (perimeterx)"),
    "kasada": (Verdict.CHALLENGE, "kasada"),
    "akamai-challenge-200": (Verdict.CHALLENGE, "akamai bot manager"),
    "akamai-denied": (Verdict.BLOCKED, "akamai bot manager"),
    "cloudflare-challenge": (Verdict.CHALLENGE, "cloudflare"),
    "maintenance-403": (Verdict.BLOCKED, None),
    "normal-page-two-protections": (Verdict.OK, None),
    "normal-page-akamai": (Verdict.OK, None),
}


def test_every_sample_is_covered() -> None:
    assert set(EXPECTED) == set(BLOCKS)


@pytest.mark.parametrize("name", EXPECTED)
def test_real_response(name: str) -> None:
    saved = BLOCKS[name]
    result = diagnose(saved["status"], saved["headers"], saved["cookies"], saved["excerpts"])
    assert (result.verdict, result.acted) == EXPECTED[name]


def test_present_is_not_the_same_as_acted() -> None:
    saved = BLOCKS["normal-page-two-protections"]
    result = diagnose(saved["status"], saved["headers"], saved["cookies"], saved["excerpts"])
    assert set(result.present) == {"human (perimeterx)", "akamai bot manager"} and result.acted is None


@pytest.mark.parametrize(
    ("status", "verdict"), [(404, Verdict.NOT_FOUND), (410, Verdict.NOT_FOUND), (503, Verdict.SITE_ERROR)]
)
def test_status_without_protection(status: int, verdict: Verdict) -> None:
    assert diagnose(status, {}, [], "<title>x</title>").verdict is verdict
