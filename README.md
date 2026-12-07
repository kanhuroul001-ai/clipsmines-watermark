# Clipsmines Watermark Bot

Telegram channel photo watermarking bot.

Watermark (bottom-right):
- Search On Telegram
- @clipsmines_bot

## Safety and channel allowlist

The bot processes photos only in channel IDs explicitly listed in `ALLOWED_CHANNEL_IDS`.
Keep this allowlist limited to channels you own or administer and where you have permission to repost the images. Do not use it for private/leaked intimate material, sexual content involving minors, or content shared without the subject's consent. Do not add channels until their content and your rights to repost it have been checked.

## Deploy on Render

1. Create a **Background Worker** from this GitHub repository.
2. Build command: `pip install -r requirements.txt`
3. Start command: `python main.py`
4. Add environment variables:
   - `BOT_TOKEN`: token from BotFather (keep it secret; never commit it).
   - `ALLOWED_CHANNEL_IDS`: comma-separated numeric IDs of approved channels, e.g. `-1001234567890`.
   - `DELETE_ORIGINAL`: set to `false` for testing. Set to `true` only after verifying replacement posts work correctly.
5. Add the bot as an administrator to each approved channel with permission to **Post Messages** and **Delete Messages**.

## Notes

- Each photo post is handled individually; separate photo messages are supported.
- The bot sends the watermarked replacement before attempting to delete the original.
- Captions and caption links/entities are copied where Telegram permits.
- If image processing or sending fails, the original is left in place.
- Free worker availability and sleep/usage limits depend on Render's current plan.
