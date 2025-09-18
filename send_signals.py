from telethon import TelegramClient, events
from telethon.errors import ChatForwardsRestrictedError
from telethon.tl.types import MessageMediaDocument, MessageMediaPhoto, MessageEntityTextUrl
import os

api_id = int(os.environ.get("API_ID", "0"))
api_hash = os.environ.get("API_HASH", "")
source_channel_id = int(os.environ.get("SOURCE_CHANNEL_ID", "0"))
target_channel_id = int(os.environ.get("TARGET_CHANNEL_ID", "0"))

missing = []
if not api_id: missing.append("API_ID")
if not api_hash: missing.append("API_HASH")
if not source_channel_id: missing.append("SOURCE_CHANNEL_ID")
if not target_channel_id: missing.append("TARGET_CHANNEL_ID")

if missing:
    raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

client = TelegramClient("mirror_reposter", api_id, api_hash)

def build_public_link(event, source_username: str | None):
    """
    If the source channel is public (has a @username), build a t.me link to the original message.
    For private channels, no public link exists.
    """
    if not source_username:
        return None
    # public channel link format: https://t.me/<username>/<message_id>
    return f"https://t.me/{source_username}/{event.message.id}"

@client.on(events.NewMessage(chats=source_channel_id))
async def on_new_message(event):
    try:
        # Try forwarding first (will fail for protected content)
        await client.forward_messages(target_channel_id, event.message)
        print(f"Forwarded message {event.message.id}")
        return
    except ChatForwardsRestrictedError:
        print("Forward blocked due to protected content; switching to compliant repost.")
    except Exception as e:
        # Other errors also fall back to compliant repost
        print(f"Forward failed ({e}); switching to compliant repost.")

    # Fetch source entity to see if it's public (has a username)
    src = await event.get_chat()
    source_username = getattr(src, "username", None)

    # Compose a minimal, compliant post:
    # - For public channels: include a link to the original
    # - For private channels: omit link
    original_text = (event.message.message or "").strip()

    # You may change how you summarize. To stay compliant, avoid copying full text if unsure about rights.
    # Here we post a short note and (if public) a link.
    parts = []
    # parts.append("Update spotted in source channel.")
    if original_text:
        # Keep it short — consider summarizing instead of copying verbatim
        preview = original_text if len(original_text) <= 280 else original_text[:277] + "..."
        parts.append(f"{preview}")

    link = build_public_link(event, source_username)
    if link:
        parts.append(f"Original: {link}")

    note = "\n\n".join(parts)

    # If the message contains media, we won’t attempt to export it (blocked by Telegram for protected chats)
    has_media = isinstance(event.message.media, (MessageMediaPhoto, MessageMediaDocument))
    if has_media:
        note += "\n\n(Media present in the original post; not reposted due to content protection.)"

    await client.send_message(target_channel_id, note)
    print(f"Posted compliant note for message {event.message.id}")

async def main():
    print("Bot is running and listening for messages (compliant mode).")
    await client.run_until_disconnected()

if __name__ == "__main__":
    with client:
        client.loop.run_until_complete(main())
