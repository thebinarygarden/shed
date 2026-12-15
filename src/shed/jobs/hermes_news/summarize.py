import os

import anthropic
import google.auth.transport.requests
from anthropic.lib.credentials import WorkloadIdentityCredentials
from google.oauth2 import id_token
from pydantic import BaseModel

from shed.jobs.hermes_news.fetch import Article
from shed.jobs.hermes_news.prompts import SYSTEM_PROMPT, summarize_request
from shed.jobs.hermes_news.topics import Language, Topic


class Story(BaseModel):
    headline: str
    summary: str
    # Ids of the articles this story is drawn from; see `<date>/articles/<topic>.json`.
    article_ids: list[str]


class Draft(BaseModel):
    stories: list[Story]


def _client() -> anthropic.Anthropic:
    """A Claude client with no stored key.

    On a developer machine the SDK uses the `ant auth login` sign-in. On Cloud
    Run the federation rule id is set, and the job trades its Google identity
    for a short-lived Claude token (Workload Identity Federation). The four ids
    are the ones the Claude Console shows for the rule; none of them is a secret.
    """
    rule = os.environ.get("ANTHROPIC_FEDERATION_RULE_ID")
    if not rule:
        return anthropic.Anthropic()

    def google_identity_token() -> str:
        request = google.auth.transport.requests.Request()
        return id_token.fetch_id_token(request, "https://api.anthropic.com")

    return anthropic.Anthropic(
        credentials=WorkloadIdentityCredentials(
            identity_token_provider=google_identity_token,
            federation_rule_id=rule,
            organization_id=os.environ["ANTHROPIC_ORGANIZATION_ID"],
            service_account_id=os.environ["ANTHROPIC_SERVICE_ACCOUNT_ID"],
            workspace_id=os.environ["ANTHROPIC_WORKSPACE_ID"],
        )
    )


client = _client()


def summarize_topic(topic: Topic, language: Language, articles: list[Article]) -> list[Story]:
    """One Claude call: the day's articles for a topic in, stories citing article ids out."""
    response = client.beta.messages.parse(
        model="claude-opus-5-5",
        max_tokens=16000,
        # If a safety classifier declines a request (news covers sensitive
        # subjects), the API reruns it on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "medium"},
        output_format=Draft,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": summarize_request(topic, language, articles)}],
    )
    if response.stop_reason == "refusal":
        category = response.stop_details.category if response.stop_details else None
        raise RuntimeError(f"refused ({category or 'no category'})")
    if response.parsed_output is None:
        raise RuntimeError(f"no parsable briefing (stop reason: {response.stop_reason})")
    usage = response.usage
    print(
        f"[hermes] {topic}/{language}: {usage.input_tokens} input, "
        f"{usage.output_tokens} output tokens"
    )
    return response.parsed_output.stories
