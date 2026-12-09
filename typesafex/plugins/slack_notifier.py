"""
Plugin: SlackNotifier

Posts contract violations to a Slack channel through an incoming webhook.
Set the webhook URL in the ``TYPESAFEX_SLACK_WEBHOOK`` environment variable;
without it the plugin does nothing.

Enable it in .typesafex.yaml:

    plugins:
      paths:
        - typesafex.plugins.slack_notifier
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from typing import Optional

from typesafex.contracts.violations import Violation
from typesafex.plugins.plugin_base import PluginBase

logger = logging.getLogger("typesafex")
WEBHOOK_ENV = "TYPESAFEX_SLACK_WEBHOOK"


class SlackNotifier(PluginBase):
    def __init__(self, webhook_url: Optional[str] = None, timeout: float = 5.0) -> None:
        self.webhook_url = webhook_url or os.environ.get(WEBHOOK_ENV)
        self.timeout = timeout

    @staticmethod
    def format_message(violation: Violation) -> dict:
        return {
            "text": (f":rotating_light: *TypeSafeX* contract violation in `{violation.func}` "
                     f"({violation.location})\n>{violation.reason}")
        }

    def on_violation(self, violation: Violation) -> None:
        if not self.webhook_url:
            return
        request = urllib.request.Request(
            self.webhook_url,
            data=json.dumps(self.format_message(violation)).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout):
                pass
        except OSError as e:
            logger.warning(f"[SlackNotifier] could not post to Slack: {e}")


# make it dynamically loadable
Plugin = SlackNotifier
