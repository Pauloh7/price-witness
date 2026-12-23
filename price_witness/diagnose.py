"""Who answered: the store or its bot protection?

Two different facts are kept apart. A protection can be *present* (its cookie or script comes with a
normal page) or it can have *acted* (the page is its own, not the store's). Only the second is a block,
and the HTTP status is not enough to tell: Akamai sends a challenge with status 200.

When a challenge is seen, its *kind* says how it keeps a client out:
    captcha  -- an image or widget a human has to solve
    js       -- a script that runs alone and sets a cookie if the browser passes
    redirect -- a redirect carrying a token that marks the client as validated
A refusal with no challenge on the page is `None`.
"""

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass

from price_witness.models import Verdict

DENIED = {401, 403, 429}


@dataclass(frozen=True)
class Diagnosis:
    verdict: Verdict
    acted: str | None = None
    present: tuple[str, ...] = ()
    evidence: str | None = None
    # How the challenge keeps the client out, when it did. None otherwise.
    kind: str | None = None


@dataclass(frozen=True)
class Protection:
    name: str
    cookies: str = r"(?!)"
    headers: str = r"(?!)"
    body: str = r"(?!)"
    # Found only in the protection's own page. `any_status` also counts on a 200.
    challenge: str = r"(?!)"
    any_status: str = r"(?!)"


PROTECTIONS = (
    Protection(
        "datadome",
        cookies=r"datadome",
        headers=r"x-datadome(-cid)?: |x-dd-b: |server: datadome",
        challenge=r"captcha-delivery\.com|var dd=\{",
    ),
    Protection(
        "human (perimeterx)",
        cookies=r"_px\w*",
        body=r"_pxAppId",
        challenge=r"px-captcha",
    ),
    Protection(
        "kasada",
        cookies=r"KP_UIDz(-ssn)?",
        headers=r"x-kpsdk-\w+: ",
        body=r"window\.KPSDK",
        challenge=r"window\.KPSDK",
    ),
    Protection(
        "akamai bot manager",
        cookies=r"_abck|ak_bmsc|bm_\w+",
        challenge=r"sec-if-cpt-container",
        any_status=r"http-equiv=\"refresh\"[^>]*bm-verify=",
    ),
    Protection(
        "cloudflare",
        cookies=r"__cf_bm|cf_clearance",
        headers=r"cf-mitigated: ",
        any_status=r"cf-mitigated: challenge",
    ),
)

# Pairs the fragment that proves a challenge with the kind of challenge it is. The fragments are the ones
# the regexes in PROTECTIONS can match; the first entry that matches a piece of the evidence wins.
CHALLENGE_KINDS: tuple[tuple[str, str], ...] = (
    (r"captcha-delivery\.com", "captcha"),
    (r"px-captcha", "captcha"),
    (r"sec-if-cpt-container", "captcha"),
    (r"var dd=\{", "captcha"),
    (r"window\.KPSDK", "js"),
    (r"challenge-platform|cf-mitigated: challenge", "js"),
    (r"http-equiv=\"refresh\"[^>]*bm-verify=", "redirect"),
)


def _kind_of(evidence: str, body: str, head: str) -> str | None:
    """A challenge may show more than one sign; the first one in CHALLENGE_KINDS says what to call it."""
    for pattern, kind in CHALLENGE_KINDS:
        if re.search(pattern, evidence) or re.search(pattern, body) or re.search(pattern, head):
            return kind
    return None


def diagnose(status: int, headers: Mapping[str, str], cookies: Collection[str], body: str) -> Diagnosis:
    head = "\n".join(f"{k.lower()}: {v}" for k, v in headers.items())
    present = tuple(
        p.name
        for p in PROTECTIONS
        if any(re.fullmatch(p.cookies, c) for c in cookies)
        or re.search(f"(?im)^(?:{p.headers})", head)
        or re.search(p.body, body)
    )
    for p in PROTECTIONS:
        found = re.search(p.any_status, head) or re.search(p.any_status, body)
        if not found and status in DENIED:
            found = re.search(p.challenge, body)
        if found:
            present = present if p.name in present else (*present, p.name)
            return Diagnosis(Verdict.CHALLENGE, p.name, present, found[0][:60], _kind_of(found[0], body, head))
    if status in DENIED:
        # Without a challenge on the page, the refusal is attributed only when there is a single candidate.
        # A CDN header alone proves nothing: a store in maintenance also answers 403 through Cloudflare.
        acted = present[0] if len(present) == 1 else None
        return Diagnosis(Verdict.BLOCKED, acted, present, f"status {status}")
    if status in (404, 410):
        return Diagnosis(Verdict.NOT_FOUND, None, present, f"status {status}")
    if status != 200:
        return Diagnosis(Verdict.SITE_ERROR, None, present, f"status {status}")
    return Diagnosis(Verdict.OK, None, present)
