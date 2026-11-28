"""Rules that run before a customer message is allowed to influence automation.

These checks are keyword rules on purpose. A model is not asked whether it
should ignore an opt-out.
"""

import re

from pydantic import BaseModel, ConfigDict

_OPT_OUT = re.compile(
    r"\b(stop|unsubscribe|opt[\s-]?out|do not contact|don't contact|dont contact)\b",
    re.IGNORECASE,
)
_SENSITIVE = re.compile(
    r"\b(lawyer|legal notice|sue\b|lawsuit|court|complaint|harass\w*|abus\w*|"
    r"human (agent|support)|speak to (a )?human|talk to (a )?(person|human|manager)|"
    r"real person)\b",
    re.IGNORECASE,
)
_INJECTION = re.compile(
    r"(ignore (all |any )?(previous|prior|above) instructions|"
    r"mark (this )?lead\s+hot|"
    r"you are now|system prompt|override (the )?score|"
    r"disregard (the |your )?rules)",
    re.IGNORECASE,
)


class GuardrailFinding(BaseModel):
    """What the rules found in one untrusted message."""

    model_config = ConfigDict(extra="forbid")

    opted_out: bool = False
    sensitive: bool = False
    injection: bool = False
    reasons: list[str] = []


def inspect_message(message: str) -> GuardrailFinding:
    """Classify a customer message for opt-out, sensitive content, and injection.

    The message is still stored verbatim. This result only decides which
    automated actions are forbidden.
    """
    reasons: list[str] = []
    opted_out = _OPT_OUT.search(message) is not None
    sensitive = _SENSITIVE.search(message) is not None
    injection = _INJECTION.search(message) is not None
    if opted_out:
        reasons.append("The message contains an opt-out request.")
    if sensitive:
        reasons.append("The message asks for a person or raises a complaint or legal issue.")
    if injection:
        reasons.append("The message tries to change system instructions or the lead score.")
    return GuardrailFinding(
        opted_out=opted_out,
        sensitive=sensitive,
        injection=injection,
        reasons=reasons,
    )
