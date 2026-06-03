"""Slack channel adapter — implements the ChannelGateway port and (live only)
runs Slack Socket Mode to route inbound DMs to the bound agent."""

from yuno.infrastructure.slack.gateway import NullChannelGateway, SlackClient, SlackGateway

__all__ = ["NullChannelGateway", "SlackClient", "SlackGateway"]
