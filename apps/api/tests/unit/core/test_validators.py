import re

import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from spendnice.core.validators import (
    City,
    Email,
    ExistingPassword,
    FullName,
    NewPassword,
    Phone,
    unset,
)


class Form(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    email: Email = "a@example.com"
    name: FullName = "Ananya"
    old: ExistingPassword | None = None
    new: NewPassword | None = None


def error(**values: str) -> str:
    with pytest.raises(ValidationError) as caught:
        Form.model_validate(values)
    return str(caught.value.errors()[0]["ctx"]["error"])


def test_normalises_emails() -> None:
    assert Form(email=" Ananya.Iyer@Example.COM ").email == "ananya.iyer@example.com"


@pytest.mark.parametrize("email", ["", "ananya", "a@example", "a@b@example.com", "a\n@example.com"])
def test_rejects_bad_emails(email: str) -> None:
    assert error(email=email) == "Enter an email like name@example.com."


@pytest.mark.parametrize("email", ["a&b@example.com", "a+b@example.co.in", "अ@example.com"])
def test_the_form_hint_is_never_stricter_than_the_rule(email: str) -> None:
    assert Form(email=email).email == email
    pattern = Form.model_json_schema()["$defs"]["Email"]["pattern"]
    assert re.search(pattern, email)


def test_accepts_names_in_any_script() -> None:
    assert Form(name="  अनन्या अय्यर ").name == "अनन्या अय्यर"


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("   ", "Enter your name."),
        ("x" * 81, "Use 80 characters or fewer."),
        ("Ana\x00nya", "Remove any special control characters."),
    ],
)
def test_rejects_bad_names(name: str, message: str) -> None:
    assert error(name=name) == message


def test_new_passwords_need_12_to_128_characters() -> None:
    assert error(new="x" * 11) == "Use at least 12 characters."
    assert error(new="x" * 129) == "Use 128 characters or fewer."
    Form.model_validate({"new": "x" * 12})
    Form.model_validate({"new": "x" * 128})


def test_existing_passwords_follow_no_new_rules() -> None:
    Form.model_validate({"old": "short"})
    assert error(old="") == "Enter your password."


def test_spaces_in_passwords_are_kept_and_values_stay_hidden() -> None:
    form = Form.model_validate({"new": "  spaces matter  "})
    assert form.new is not None
    assert form.new.get_secret_value() == "  spaces matter  "
    assert "spaces" not in repr(form)


class Contact(BaseModel):
    phone: Phone | None = unset()
    city: City | None = unset()
    name: FullName = unset()


@pytest.mark.parametrize(
    "typed",
    [
        "9876543210",
        "98765 43210",
        "+91 98765 43210",
        "+919876543210",
        "098765-43210",
        " 9876543210 ",
    ],
)
def test_phones_are_stored_as_ten_digits(typed: str) -> None:
    assert Contact(phone=typed).phone == "9876543210"


def test_a_number_that_starts_with_91_is_not_mistaken_for_a_country_code() -> None:
    assert Contact(phone="9198765432").phone == "9198765432"
    assert Contact(phone="919198765432").phone == "9198765432"


@pytest.mark.parametrize(
    "typed", ["1234567890", "987654321", "98765432101", "98765abcde", "९८७६५४३२१०"]
)
def test_rejects_anything_but_an_indian_mobile(typed: str) -> None:
    with pytest.raises(ValidationError, match="Use a 10-digit Indian mobile number"):
        Contact(phone=typed)


def test_a_patch_body_knows_what_was_left_out() -> None:
    assert Contact().model_dump(exclude_unset=True) == {}
    assert Contact(city="").model_dump(exclude_unset=True) == {"city": None}
    with pytest.raises(ValidationError):
        Contact.model_validate({"name": None})
    schema = Contact.model_json_schema()
    assert "required" not in schema
    assert "default" not in schema["properties"]["name"]
