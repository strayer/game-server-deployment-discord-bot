"""Discord webhook tokens must never reach Sentry (they grant channel posting)."""

import pytest

from discord_bot.sentry import _scrub

TOKEN = "FAKE-token_0123456789abcdef"
URL = f"https://discord.com/api/webhooks/111111111111111111/{TOKEN}"


@pytest.mark.parametrize(
    "payload",
    [
        # httplib breadcrumb
        {"type": "http", "data": {"url": URL, "http.method": "POST"}},
        # requests exception message + frame variables in an event
        {
            "exception": {
                "values": [
                    {
                        "value": f"404 Client Error for url: {URL}",
                        "stacktrace": {"frames": [{"vars": {"webhook": f"'{URL}'"}}]},
                    }
                ]
            }
        },
        {"message": URL.replace("discord.com", "discordapp.com")},
    ],
)
def test_webhook_token_is_scrubbed(payload):
    scrubbed = repr(_scrub(payload))
    assert TOKEN not in scrubbed
    assert "webhooks/111111111111111111/[Filtered]" in scrubbed


def test_other_values_are_kept():
    event = {"level": "error", "data": {"url": "https://api.hetzner.cloud/v1/x"}}
    assert _scrub(event) == event


@pytest.fixture
def sent():
    """Initialise the SDK as the bot does and collect what it would send."""
    import sentry_sdk
    from sentry_sdk.transport import Transport

    from discord_bot.sentry import options

    items = []

    class Capture(Transport):
        def capture_envelope(self, envelope):
            items.extend(item.get_bytes().decode() for item in envelope.items)

    sentry_sdk.init(
        **options(), dsn="https://key@o0.ingest.invalid/0", transport=Capture
    )
    yield items
    sentry_sdk.init(**options())


def _fail():
    webhook = URL  # noqa: F841
    hcloud_token = "hcloud-" + "secret"  # noqa: F841
    restic_password = "restic-" + "secret"  # noqa: F841
    game = "valheim"  # noqa: F841
    raise RuntimeError(f"404 Client Error for url: {URL}")


def test_nothing_secret_is_sent(sent):
    """Events and spans as the SDK builds them, not hand-made payloads.

    sentry-sdk 3 sends local variables unfiltered unless told otherwise, so the
    names matter as much as the webhook pattern.
    """
    import sentry_sdk
    from loguru import logger

    with sentry_sdk.start_span(name="job", attributes={"url.full": URL}):
        logger.info("posting to {u}", u=URL)
        try:
            _fail()
        except RuntimeError as exc:
            logger.error("post to {u} failed", u=URL)
            sentry_sdk.capture_exception(exc)
    sentry_sdk.flush()

    assert len(sent) == 3, "expected the log event, the exception and the span"
    everything = "\n".join(sent)
    for secret in (TOKEN, "hcloud-" + "secret", "restic-" + "secret"):
        assert secret not in everything
    assert everything.count("webhooks/111111111111111111/[Filtered]") >= 3
    # ordinary locals still arrive, they are what makes a report useful
    assert "valheim" in everything
