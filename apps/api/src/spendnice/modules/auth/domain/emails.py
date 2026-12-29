"""What each account email says (DESIGN_SYSTEM.md §5 for the tone)."""

from enum import StrEnum

from spendnice.core.email_template import EmailContent


class EmailKind(StrEnum):
    RESET_PASSWORD = "reset_password"  # noqa: S105 - a kind of email, not a password
    PASSWORD_CHANGED = "password_changed"  # noqa: S105
    CHANGE_EMAIL = "change_email"
    EMAIL_CHANGE_REQUESTED = "email_change_requested"


def reset_password(app_origin: str, token: str) -> EmailContent:
    return EmailContent(
        subject="Reset your Spendnice password",
        heading="Set a new password",
        paragraphs=(
            "We got a request to reset your password.",
            "The link works for 1 hour, and only once. Using it signs you out on all devices.",
        ),
        button_label="Set a new password",
        button_url=f"{app_origin}/reset-password#token={token}",
        footer="Didn't ask for this? You can ignore this email. Your password hasn't changed.",
    )


def password_changed(app_origin: str) -> EmailContent:
    return EmailContent(
        subject="Your Spendnice password was changed",
        heading="Your password was changed",
        paragraphs=(
            "Your new password is saved, and your other devices are signed out.",
            "If you reset it, Google sign-in was unlinked too. "
            "Continue with Google links it again.",
            "If you didn't do this, reset your password now to lock the other person out.",
        ),
        button_label="Reset password",
        button_url=f"{app_origin}/forgot-password",
        footer="Was this you? Then there's nothing more to do.",
    )


def confirm_new_email(app_origin: str, token: str) -> EmailContent:
    return EmailContent(
        subject="Confirm your new email for Spendnice",
        heading="Confirm your new email",
        paragraphs=(
            "Someone asked to use this address for their Spendnice account.",
            "If it was you, confirm it below. The link works for 24 hours, and only once.",
        ),
        button_label="Confirm email",
        button_url=f"{app_origin}/confirm-email#token={token}",
        footer="Didn't ask for this? You can ignore this email. Nothing will change.",
    )


def email_change_requested(app_origin: str) -> EmailContent:
    return EmailContent(
        subject="Your Spendnice email is about to change",
        heading="Someone asked to change your email",
        paragraphs=(
            "We sent a link to the new address. Your email changes only if someone uses it.",
            "If this wasn't you, reset your password now: whoever asked knows it.",
        ),
        button_label="Reset password",
        button_url=f"{app_origin}/forgot-password",
        footer="Was this you? Then there's nothing more to do here.",
    )


def email_in_use(app_origin: str) -> EmailContent:
    return EmailContent(
        subject="This email already has a Spendnice account",
        heading="This email is already in use",
        paragraphs=(
            "Someone tried to move another Spendnice account to this address, but it already "
            "has an account of its own, so nothing changed.",
            "If that was you, sign in to the account that uses this address instead.",
        ),
        button_label="Sign in",
        button_url=f"{app_origin}/sign-in",
        footer="Wasn't you? You can ignore this email.",
    )
