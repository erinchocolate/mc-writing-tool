import logging
import db
import claude_client
import prompts

logger = logging.getLogger(__name__)

MIN_SESSIONS = 5
REFRESH_INTERVAL = 10  # re-generate every 10 new completions after the initial


def should_refresh(completed_count: int) -> bool:
    if completed_count < MIN_SESSIONS:
        return False
    return (completed_count - MIN_SESSIONS) % REFRESH_INTERVAL == 0


def refresh_style_profile() -> str | None:
    pairs = db.get_all_completed_pairs()
    if len(pairs) < MIN_SESSIONS:
        logger.info("Not enough sessions for style profile (%d < %d)", len(pairs), MIN_SESSIONS)
        return None

    user_message = "\n\n".join(
        f"Pair {i + 1}:\nDRAFT: {p['draft']}\nFINAL: {p['final']}"
        for i, p in enumerate(pairs)
    )

    logger.info("Generating style profile from %d pairs", len(pairs))
    profile_text = claude_client.call_claude(
        system_prompt=prompts.STYLE_EXTRACTION_SYSTEM,
        user_message=user_message,
    )

    db.upsert_style_profile(profile_text, len(pairs))
    logger.info("Style profile saved")
    return profile_text
