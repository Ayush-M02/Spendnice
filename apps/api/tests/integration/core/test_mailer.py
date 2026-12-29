"""Emails sent over real SMTP and read back from Mailpit."""

from collections.abc import Iterator

import httpx
import pytest
from testcontainers.core.container import DockerContainer
from testcontainers.core.wait_strategies import HttpWaitStrategy
from tests.support import MAILPIT_IMAGE, make_settings

from spendnice.core.email_template import EmailContent
from spendnice.core.errors import ExternalServiceError
from spendnice.core.mailer import Mailer

CONTENT = EmailContent(
    subject="A test with “quotes”",
    heading="Hello <there>",
    paragraphs=("First & foremost.", "Second."),
    button_label="Open",
    button_url="http://localhost:8080/reset-password#token=" + "x" * 43,
    footer="Ignore this.",
)


@pytest.fixture(scope="module")
def mailpit() -> Iterator[DockerContainer]:
    container = (
        DockerContainer(MAILPIT_IMAGE)
        .with_exposed_ports(1025, 8025)
        .waiting_for(HttpWaitStrategy(8025, "/readyz"))
    )
    with container:
        yield container


async def test_delivers_text_and_html(mailpit: DockerContainer) -> None:
    host = mailpit.get_container_host_ip()
    settings = make_settings(smtp_host=host, smtp_port=mailpit.get_exposed_port(1025))
    await Mailer(settings).send("ananya@example.com", CONTENT)

    base_url = f"http://{host}:{mailpit.get_exposed_port(8025)}/api/v1/message"
    async with httpx.AsyncClient(base_url=base_url) as http:
        message = (await http.get("/latest")).json()
        headers = (await http.get("/latest/headers")).json()
    assert message["From"] == {"Name": "Spendnice", "Address": "no-reply@example.com"}
    assert [to["Address"] for to in message["To"]] == ["ananya@example.com"]
    assert message["Subject"] == CONTENT.subject
    assert CONTENT.button_url in message["Text"]
    assert "Hello <there>" in message["Text"]
    assert f'href="{CONTENT.button_url}"' in message["HTML"]
    assert "Hello &lt;there&gt;" in message["HTML"]
    assert "First &amp; foremost." in message["HTML"]
    assert 'src="http://localhost:8080/brand/wordmark-light.png"' in message["HTML"]
    assert headers["Auto-Submitted"] == ["auto-generated"]
    assert headers["Message-Id"][0].endswith("@example.com>")


async def test_an_unreachable_server_is_retried_without_naming_the_recipient() -> None:
    mailer = Mailer(make_settings(smtp_host="localhost", smtp_port=1))
    with pytest.raises(ExternalServiceError) as caught:
        await mailer.send("ananya@example.com", CONTENT)
    assert "ananya" not in str(caught.value)
