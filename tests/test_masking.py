"""Log masking. These tests guard against writing contact details into log lines."""

from app.utils.masking import mask_email, mask_name, mask_phone, redact_free_text


def test_masks_email_phone_and_name() -> None:
    assert mask_email("priya@brightsmile.in") == "p***@brightsmile.in"
    assert mask_email(None) == "[none]"
    assert mask_phone("+919845012345") == "+** ******2345"
    assert mask_phone(None) == "[none]"
    assert mask_name("Priya") == "P***"
    assert mask_name(None) == "[none]"


def test_redacts_contacts_inside_free_text() -> None:
    preview = redact_free_text(
        "Email priya@brightsmile.in or call +91 98450 12345 about the website project today please"
    )
    assert "priya@brightsmile.in" not in preview
    assert "98450" not in preview
    assert "[email]" in preview
    assert "[phone]" in preview
