"""What each account email says (DESIGN_SYSTEM.md §5 for the tone)."""

from enum import StrEnum

from spendnice.core.email_template import EmailContent


class EmailKind(StrEnum):
    VERIFY_EMAIL = "verify_email"
    RESET_PASSWORD = "reset_password"  # noqa: S105 - a kind of email, not a password
    SIGN_UP_ATTEMPT = "sign_up_attempt"
    PASSWORD_CHANGED = "password_changed"  # noqa: S105


def verify_email(app_origin: str, token: str) -> EmailContent:
    return EmailContent(
        subject="Verify your email for Spendnice",
        heading="Verify your email",
        paragraphs=(
            "Confirm this is your email address to finish setting up your account.",
            "The link works for 24 hours, and only once.",
        ),
        button_label="Verify email",
        # After the #, so that it never reaches a server or its logs.
        button_url=f"{app_origin}/verify-email#token={token}",
        footer="Didn't create a Spendnice account? You can ignore this email.",
    )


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


def sign_up_attempt(app_origin: str) -> EmailContent:
    return EmailContent(
        subject="You already have a Spendnice account",
        heading="You already have an account",
        paragraphs=(
            "Someone tried to create a Spendnice account with this email, but it already has one.",
            "If that was you, sign in instead. If you can't remember your password, choose "
            "“Forgot password?” on the sign-in page.",
        ),
        button_label="Sign in",
        button_url=f"{app_origin}/sign-in",
        footer="Wasn't you? You can ignore this email. Nothing in your account has changed.",
    )


def password_changed(app_origin: str) -> EmailContent:
    return EmailContent(
        subject="Your Spendnice password was changed",
        heading="Your password was changed",
        paragraphs=(
            "Your new password is saved, and your other devices are signed out.",
            "If you didn't do this, reset your password now to lock the other person out.",
        ),
        button_label="Reset password",
        button_url=f"{app_origin}/forgot-password",
        footer="Was this you? Then there's nothing more to do.",
    )
