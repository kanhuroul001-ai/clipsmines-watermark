import io
import logging
import os
from typing import Optional

from PIL import Image, ImageDraw, ImageFont
from telegram import Update
from telegram.ext import Application, ContextTypes, MessageHandler, filters

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("clipsmines-watermark")

BOT_TOKEN = os.environ["BOT_TOKEN"]
ALLOWED_CHANNEL_IDS = {
    int(value.strip())
    for value in os.getenv("ALLOWED_CHANNEL_IDS", "").split(",")
    if value.strip()
}
DELETE_ORIGINAL = os.getenv("DELETE_ORIGINAL", "false").lower() == "true"

WATERMARK_LINES = ("Search On Telegram", "@clipsmines_bot")


def load_font(size: int):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            pass
    return ImageFont.load_default()


def watermark_image(raw: bytes) -> tuple[bytes, str]:
    image = Image.open(io.BytesIO(raw))
    if image.width < 1 or image.height < 1:
        raise ValueError("Invalid image dimensions")

    image = image.convert("RGBA")
    draw = ImageDraw.Draw(image, "RGBA")

    # Scale the watermark to the image while keeping it readable.
    font_size = max(12, min(42, image.width // 28))
    font = load_font(font_size)
    spacing = max(2, font_size // 5)
    bbox = draw.multiline_textbbox(
        (0, 0), "\n".join(WATERMARK_LINES), font=font, spacing=spacing,
        align="right", stroke_width=0
    )
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    pad_x = max(8, font_size // 2)
    pad_y = max(6, font_size // 3)
    margin = max(8, image.width // 45)

    # Shrink the font if needed for narrow photos.
    while text_w + 2 * pad_x > image.width - 2 * margin and font_size > 9:
        font_size -= 1
        font = load_font(font_size)
        spacing = max(2, font_size // 5)
        bbox = draw.multiline_textbbox(
            (0, 0), "\n".join(WATERMARK_LINES), font=font, spacing=spacing,
            align="right", stroke_width=0
        )
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]
        pad_x = max(5, font_size // 2)
        pad_y = max(4, font_size // 3)

    left = max(0, image.width - text_w - 2 * pad_x - margin)
    top = max(0, image.height - text_h - 2 * pad_y - margin)
    right = image.width - margin
    bottom = image.height - margin

    # A subtle dark panel keeps white text readable on bright photos.
    draw.rounded_rectangle(
        (left, top, right, bottom),
        radius=max(5, font_size // 3),
        fill=(0, 0, 0, 155),
    )
    draw.multiline_text(
        (right - pad_x, top + pad_y - bbox[1]),
        "\n".join(WATERMARK_LINES),
        font=font,
        fill=(255, 255, 255, 245),
        anchor="ra",
        align="right",
        spacing=spacing,
    )

    output = io.BytesIO()
    original_format = Image.open(io.BytesIO(raw)).format
    if original_format == "PNG":
        image.save(output, format="PNG", optimize=True)
        filename = "watermarked.png"
    else:
        image.convert("RGB").save(output, format="JPEG", quality=92, optimize=True)
        filename = "watermarked.jpg"
    return output.getvalue(), filename


async def handle_channel_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.channel_post
    if message is None or not message.photo:
        return

    chat_id = message.chat_id
    log.info("Photo received in channel_id=%s message_id=%s", chat_id, message.message_id)

    # Only explicitly approved channels are processed.
    if chat_id not in ALLOWED_CHANNEL_IDS:
        log.info("Channel is not on ALLOWED_CHANNEL_IDS; leaving original untouched.")
        return

    try:
        photo = message.photo[-1]
        telegram_file = await context.bot.get_file(photo.file_id)
        raw = await telegram_file.download_as_bytearray()
        marked, filename = watermark_image(bytes(raw))

        caption: Optional[str] = message.caption
        kwargs = {
            "chat_id": chat_id,
            "photo": io.BytesIO(marked),
            "filename": filename,
        }
        if caption:
            kwargs["caption"] = caption
        if message.caption_entities:
            kwargs["caption_entities"] = message.caption_entities

        # Send the replacement first. Never delete the original if sending fails.
        await context.bot.send_photo(**kwargs)

        if DELETE_ORIGINAL:
            await context.bot.delete_message(
                chat_id=chat_id,
                message_id=message.message_id,
            )
            log.info("Watermarked replacement posted; original deleted.")
        else:
            log.info("Watermarked replacement posted; original kept (DELETE_ORIGINAL=false).")

    except Exception:
        log.exception(
            "Could not watermark channel_id=%s message_id=%s; original was not intentionally deleted.",
            chat_id,
            message.message_id,
        )


def main():
    if not ALLOWED_CHANNEL_IDS:
        log.warning("ALLOWED_CHANNEL_IDS is empty. Bot will not modify any channel posts.")

    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(
        MessageHandler(filters.UpdateType.CHANNEL_POST & filters.PHOTO, handle_channel_photo)
    )
    log.info("Clipsmines watermark bot is starting.")
    application.run_polling(allowed_updates=["channel_post"])


if __name__ == "__main__":
    main()
