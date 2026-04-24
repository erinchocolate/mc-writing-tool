BASE_INSTRUCTION = """You are a writing assistant helping polish English emails and messages.
Fix grammar, improve clarity, and match the user's natural voice.
Return ONLY the polished text with no explanation or commentary."""

_STYLE_PROFILE_SECTION = """
## User's Writing Style
Based on analyzing past writing samples, here is a profile of this user's preferred style:

{profile}
"""

_FEW_SHOT_SECTION = """
## Recent Examples
These show the user's original draft and the final version they chose to send.
Learn from what changed and what was preserved.

{examples}
"""

STYLE_EXTRACTION_SYSTEM = """Analyze English writing samples provided by the user. Each pair shows a draft the user wrote and the final version they actually sent. The final version represents their authentic preferred style.

Based on the patterns across all pairs, write a concise bullet-point profile (8-12 points) describing this user's English writing style, vocabulary preferences, tone, and formatting habits. Focus on patterns that appear consistently across multiple examples. Output only the bullet points, no preamble, no other text."""


def build_polish_prompt(style_profile: str | None, recent_pairs: list[dict]) -> str:
    sections = [BASE_INSTRUCTION]

    if style_profile:
        sections.append(_STYLE_PROFILE_SECTION.format(profile=style_profile))

    if recent_pairs:
        examples = "\n\n".join(
            f"Example {i + 1}:\nDRAFT: {p['draft']}\nFINAL: {p['final']}"
            for i, p in enumerate(recent_pairs)
        )
        sections.append(_FEW_SHOT_SECTION.format(examples=examples))

    return "\n\n".join(sections)
