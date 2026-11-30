"""Calls to Claude: the document review (structured JSON) and the follow-up chat."""
import json
import logging

import anthropic

from . import config, demo, extract, prompts
from .schema import REVIEW_SCHEMA

log = logging.getLogger("max.reviewer")

BETAS = ["server-side-fallback-2026-07-01"]  # re-runs a classifier-declined request on a fallback model


class ReviewError(RuntimeError):
    pass


_client = None


def client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def _file_blocks(files: list[dict]) -> list[dict]:
    blocks = []
    for f in files:
        blocks += extract.to_blocks(config.DATA_DIR / f["stored_path"], f["media_type"], f["original_name"])
    return blocks


def _text_of(message) -> str:
    if message.stop_reason == "refusal":
        raise ReviewError("Max could not complete this request (declined by safety checks). Try rephrasing or contact KRS Solutions.")
    if message.stop_reason == "max_tokens":
        raise ReviewError("The review was too long to finish. Try uploading fewer files at once.")
    return "".join(b.text for b in message.content if b.type == "text")


def review(meta: dict, files: list[dict]) -> dict:
    """Run a review. meta has doc_type, jurisdiction, industry, work_description."""
    if config.DEMO_MODE:
        return demo.sample_review(meta, files)

    instructions = prompts.REVIEW_INSTRUCTIONS.format(
        doc_type=meta["doc_type"],
        jurisdiction=meta["jurisdiction"],
        industry=meta.get("industry") or "not stated",
        work_description=meta.get("work_description") or "not stated",
        file_list=", ".join(f"{f['original_name']} ({f['kind']})" for f in files),
    )
    content = _file_blocks(files) + [{"type": "text", "text": instructions}]
    try:
        with client().beta.messages.stream(
            model=config.MODEL,
            max_tokens=64000,
            betas=BETAS,
            fallbacks="default",
            system=prompts.system_blocks(),
            thinking={"type": "adaptive"},
            output_config={
                "effort": config.REVIEW_EFFORT,
                "format": {"type": "json_schema", "schema": REVIEW_SCHEMA},
            },
            messages=[{"role": "user", "content": content}],
        ) as stream:
            message = stream.get_final_message()
    except anthropic.BadRequestError as e:
        raise ReviewError(f"Claude rejected the request: {e.message}") from e
    except anthropic.RateLimitError as e:
        raise ReviewError("Max is busy right now (rate limited). Please try again in a minute.") from e
    except anthropic.APIStatusError as e:
        raise ReviewError(f"Claude API error ({e.status_code}). Please try again.") from e
    except anthropic.APIConnectionError as e:
        raise ReviewError("Could not reach the Claude API. Check the network connection.") from e

    log.info("review usage: %s", message.usage)
    try:
        return json.loads(_text_of(message))
    except json.JSONDecodeError as e:
        raise ReviewError("Max returned an unreadable review. Please try again.") from e


def _decisions_text(recs: list[dict]) -> str:
    lines = ["SUPERVISOR DECISIONS SO FAR:"]
    for r in recs:
        line = f"- {r['ref']}: {r['status']}"
        if r.get("supervisor_comment"):
            line += f" - supervisor comment: {r['supervisor_comment']}"
        lines.append(line)
    return "\n".join(lines)


def chat(review_row: dict, files: list[dict], result: dict, recs: list[dict],
         history: list[dict], question: str, attachment: dict | None) -> str:
    if config.DEMO_MODE:
        return demo.sample_chat(question, attachment)

    # Stable, cacheable context: original files + the review.
    context = _file_blocks(files)
    context.append({
        "type": "text",
        "text": f"MAX REVIEW (document type {review_row['doc_type']}, jurisdiction {review_row['jurisdiction']}):\n"
                + json.dumps(result, indent=1),
        "cache_control": {"type": "ephemeral"},
    })
    # Volatile part: decisions, the conversation so far, and the new question.
    transcript = "\n".join(f"{'WORKER' if m['role'] == 'user' else 'MAX'} ({m.get('name', '')}): {m['content']}" for m in history[-20:])
    turn = [{"type": "text", "text": _decisions_text(recs) + "\n\nCONVERSATION SO FAR:\n" + (transcript or "(none)")}]
    if attachment:
        turn += extract.to_blocks(config.DATA_DIR / attachment["stored_path"], attachment["media_type"], attachment["original_name"])
    turn.append({"type": "text", "text": f"NEW QUESTION: {question}"})

    system = prompts.system_blocks() + [{"type": "text", "text": prompts.CHAT_INSTRUCTIONS}]
    try:
        with client().beta.messages.stream(
            model=config.MODEL,
            max_tokens=16000,
            betas=BETAS,
            fallbacks="default",
            system=system,
            thinking={"type": "adaptive"},
            output_config={"effort": config.CHAT_EFFORT},
            messages=[{"role": "user", "content": context + turn}],
        ) as stream:
            message = stream.get_final_message()
    except anthropic.RateLimitError as e:
        raise ReviewError("Max is busy right now. Please try again in a minute.") from e
    except anthropic.APIStatusError as e:
        raise ReviewError(f"Claude API error ({e.status_code}).") from e
    except anthropic.APIConnectionError as e:
        raise ReviewError("Could not reach the Claude API.") from e
    return _text_of(message).strip()
