import re

import sentry_sdk
from sentry_sdk.integrations.loguru import LoggingLevels, LoguruIntegration

# A Discord webhook URL embeds its token, which grants posting to the channel.
# They show up in http breadcrumbs and spans, requests exception messages and
# frame variables, none of which Sentry's own filtering covers.
_WEBHOOK_TOKEN = re.compile(r"(discord(?:app)?\.com/api/webhooks/\d+/)[\w-]+")


def _scrub(value):
    if isinstance(value, str):
        return _WEBHOOK_TOKEN.sub(r"\1[Filtered]", value)
    if isinstance(value, dict):
        return {k: _scrub(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub(v) for v in value]
    return value


def options():
    """The init options, kept apart from the call so tests can add a transport."""
    return {
        # Set traces_sample_rate to 1.0 to capture 100%
        # of traces for performance monitoring.
        "traces_sample_rate": 1.0,
        # Profile every sampled trace; the profiler runs while a trace is active.
        "profile_session_sample_rate": 1.0,
        "profile_lifecycle": "trace",
        "integrations": [
            # Not enabled on its own since sentry-sdk 3: log lines become
            # breadcrumbs and logger.error() an event. level=None keeps them out
            # of Sentry Logs.
            LoguruIntegration(level=None, event_level=LoggingLevels.ERROR.value),
        ],
        # sentry-sdk 3 collects more by default than 2 did. Keep it to what was
        # sent before, and filter secret-looking local variables (hcloud_token,
        # a restic password, ...) out of stack frames: without the denylist, 3
        # sends every local as it is.
        "data_collection": {
            "user_info": False,
            "http_bodies": [],
            "queues": False,
            "stack_frame_variables": {"mode": "denylist"},
        },
        "before_send": lambda event, hint: _scrub(event),
        "before_breadcrumb": lambda crumb, hint: _scrub(crumb),
        "before_send_span": lambda span, hint: _scrub(span),
        "before_send_log": lambda log, hint: _scrub(log),
    }


sentry_sdk.init(**options())
