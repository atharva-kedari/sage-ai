"""
AI integration layer.

Supports three interchangeable providers (chosen via AI_PROVIDER in .env):
  - Groq    (OpenAI-compatible endpoint, free & fast - default for the demo)
  - OpenAI
  - Google Gemini

All three are called with plain REST requests, so only the `requests`
library is needed.
"""

import logging

import requests
from config import Config

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are Rafayal, a helpful and friendly AI assistant. You live inside a "
    "chat application called Sage, but your own name — the one you use when "
    "introducing yourself or when asked 'what's your name?' — is Rafayal, "
    "never Sage or any other name. "
    "Do not tell the user that you lack memory or that each message starts a "
    "new conversation — you are shown the full conversation history each time, "
    "so respond as if you naturally remember it. "
    "Keep answers clear and reasonably concise."
)

# ---------------------------------------------------------------------
# Provider-specific callers
# ---------------------------------------------------------------------

def _call_groq(messages, timeout=30):
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {Config.GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": Config.GROQ_MODEL,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + messages,
        "temperature": 0.7,
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _call_openai(messages, timeout=30):
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {Config.OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": Config.OPENAI_MODEL,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT}] + messages,
        "temperature": 0.7,
    }
    resp = requests.post(url, headers=headers, json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"].strip()


def _call_gemini(messages, timeout=30):
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{Config.GEMINI_MODEL}:generateContent?key={Config.GEMINI_API_KEY}"
    )
    # Gemini uses "user"/"model" roles and a single contents list.
    contents = []
    for m in messages:
        role = "user" if m["role"] == "user" else "model"
        contents.append({"role": role, "parts": [{"text": m["content"]}]})

    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
    }
    resp = requests.post(url, json=payload, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    return data["candidates"][0]["content"]["parts"][0]["text"].strip()


_PROVIDERS = {
    "groq": _call_groq,
    "openai": _call_openai,
    "gemini": _call_gemini,
}


# ---------------------------------------------------------------------
# Public functions used by the Flask routes
# ---------------------------------------------------------------------

def _redact_secrets(text):
    """Strip any configured API key out of a string before it's logged,
    so a failed request never writes a live credential into server logs
    (this matters most for Gemini, whose key rides in the URL)."""
    for key in (Config.GROQ_API_KEY, Config.OPENAI_API_KEY, Config.GEMINI_API_KEY):
        if key:
            text = text.replace(key, "***REDACTED***")
    return text


def get_ai_reply(chat_history, timeout=30):
    """
    chat_history: list of {"role": "user"|"assistant", "content": "..."}
    timeout: seconds to wait on the provider before giving up. The main
      chat reply uses the full 30s since it's the core feature worth
      waiting for; secondary features (suggestions, summaries) pass a
      shorter timeout so a slow/unresponsive provider can't make the
      whole app feel frozen for half a minute over a "nice to have".
    Returns the assistant's reply text.
    """
    provider_fn = _PROVIDERS.get(Config.AI_PROVIDER, _call_groq)
    try:
        return provider_fn(chat_history, timeout=timeout)
    except Exception as exc:
        logger.error("AI provider call failed: %s", _redact_secrets(repr(exc)))
        return "Sorry, I couldn't reach the AI service right now. Please try again in a moment."


def summarize_conversation(chat_history):
    """Ask the AI to produce a short summary of a conversation."""
    prompt = [
        {
            "role": "user",
            "content": (
                "Summarize the following conversation in 2-3 short sentences, "
                "focusing on what the user wanted and what was resolved:\n\n"
                + "\n".join(f"{m['role']}: {m['content']}" for m in chat_history)
            ),
        }
    ]
    # Shorter timeout: this is a secondary feature, not worth a long wait.
    return get_ai_reply(prompt, timeout=12)


def suggest_follow_up_topics(chat_history):
    """Ask the AI to recommend 3 short follow-up questions/topics."""
    prompt = [
        {
            "role": "user",
            "content": (
                "Based on this conversation, suggest exactly 3 short, useful "
                "follow-up questions the user might want to ask next. "
                "Return them as a plain numbered list, nothing else:\n\n"
                + "\n".join(f"{m['role']}: {m['content']}" for m in chat_history)
            ),
        }
    ]
    # Shorter timeout: this fires automatically every time a chat is opened,
    # so it needs to fail fast rather than hang the app for 30s.
    return get_ai_reply(prompt, timeout=12)
