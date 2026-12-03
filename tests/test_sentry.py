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
