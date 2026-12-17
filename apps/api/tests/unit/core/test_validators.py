import pytest
from pydantic import BaseModel, ConfigDict, ValidationError

from spendnice.core.validators import Email, ExistingPassword, FullName, NewPassword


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
