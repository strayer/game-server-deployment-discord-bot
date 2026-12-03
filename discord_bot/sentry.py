import re

import sentry_sdk

# A Discord webhook URL embeds its token, which grants posting to the channel.
# They show up in httplib breadcrumbs, requests exception messages and frame
# variables, none of which Sentry's default scrubber covers.
_WEBHOOK_TOKEN = re.compile(r"(discord(?:app)?\.com/api/webhooks/\d+/)[\w-]+")


def _scrub(value):
    if isinstance(value, str):
        return _WEBHOOK_TOKEN.sub(r"\1[Filtered]", value)
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub(v) for v in value]
    return value


sentry_sdk.init(
    # Set traces_sample_rate to 1.0 to capture 100%
    # of transactions for performance monitoring.
    traces_sample_rate=1.0,
    # Set profiles_sample_rate to 1.0 to profile 100%
    # of sampled transactions.
    # We recommend adjusting this value in production.
    profiles_sample_rate=1.0,
    before_send=lambda event, hint: _scrub(event),
    before_breadcrumb=lambda crumb, hint: _scrub(crumb),
    before_send_transaction=lambda event, hint: _scrub(event),
)
