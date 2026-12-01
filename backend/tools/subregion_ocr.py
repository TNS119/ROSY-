"""
ROSY Sub-Region Zoom OCR & Optical Grid Localization Engine
Provides high-resolution optical character localization and supersampled sub-region
cropping for reading dense, multi-column e-commerce price grids, specification tables,
and fine-print elements scrolled partially off-screen.
"""

import os
import io
import asyncio
import base64
import logging
import re
from typing import Optional, Dict, Any, List, Union
from pathlib import Path
from PIL import Image

try:
    from PIL import ImageEnhance
except ImportError:
    ImageEnhance = None

try:
    from PIL import ImageOps
except ImportError:
    ImageOps = None

logger = logging.getLogger("rosy.tools.subregion_ocr")


def crop_and_enhance_subregion(
    image_input: Union[bytes, str, Image.Image],
    box: Optional[Dict[str, int]] = None,
    zoom_factor: float = 2.0,
    enhance_contrast: bool = True,
) -> Image.Image:
    """
    Crops a sub-region from an image or screenshot and applies high-DPI supersampling
    and contrast normalization to maximize character clarity for OCR.
    """
    if isinstance(image_input, str):
        # Could be path or base64
        if os.path.exists(image_input):
            img = Image.open(image_input)
        elif image_input.startswith("data:image"):
            b64_data = image_input.split(",", 1)[1]
            img = Image.open(io.BytesIO(base64.b64decode(b64_data)))
        else:
            img = Image.open(io.BytesIO(base64.b64decode(image_input)))
    elif isinstance(image_input, bytes):
        img = Image.open(io.BytesIO(image_input))
    elif isinstance(image_input, Image.Image):
        img = image_input.copy()
    else:
        raise ValueError("Unsupported image input type for sub-region crop.")

    img = img.convert("RGB")
    width, height = img.size

    # Crop if box provided: {x, y, width, height} or {left, top, right, bottom}
    if box:
        if "width" in box and "height" in box:
            left = max(0, int(box.get("x", 0)))
            top = max(0, int(box.get("y", 0)))
            right = min(width, left + int(box.get("width", width)))
            bottom = min(height, top + int(box.get("height", height)))
        else:
            left = max(0, int(box.get("left", 0)))
            top = max(0, int(box.get("top", 0)))
            right = min(width, int(box.get("right", width)))
            bottom = min(height, int(box.get("bottom", height)))

        if right > left and bottom > top:
            img = img.crop((left, top, right, bottom))

    # Apply Supersampling Zoom using Lanczos resampling
    if zoom_factor > 1.0:
        new_w = int(img.width * zoom_factor)
        new_h = int(img.height * zoom_factor)
        img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Adaptive Contrast Enhancement for crisp text borders
    if enhance_contrast and ImageEnhance is not None:
        try:
            enhancer = ImageEnhance.Contrast(img)
            img = enhancer.enhance(1.4)
            sharpener = ImageEnhance.Sharpness(img)
            img = sharpener.enhance(1.3)
        except Exception as enh_err:
            logger.debug(f"Contrast enhancement notice: {enh_err}")

    return img


def parse_price_grid_heuristic(text: str) -> List[Dict[str, Any]]:
    """
    Parses unformatted or tabular OCR text into structured e-commerce product rows:
    columns: title/item, price, original_price, discount, rating.
    """
    rows = []
    lines = [line.strip() for line in text.split("\n") if line.strip()]

    # Regex for currency amounts ($ or ₹ or £ or €) supporting thousands separators ($1,199.00 or $99)
    price_regex = re.compile(r"([$₹£€]\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2})?)")

    current_item: Dict[str, Any] = {}
    for line in lines:
        prices = price_regex.findall(line)
        if prices:
            current_item["price"] = prices[0]
            if len(prices) > 1:
                current_item["original_price"] = prices[1]

            # Look for discounts like "20% off"
            disc_match = re.search(r"(\d+%\s*off)", line, re.IGNORECASE)
            if disc_match:
                current_item["discount"] = disc_match.group(1)

            # Look for ratings like "4.5 out of 5" or "4.5 ★"
            rating_match = re.search(r"(\d\.\d)\s*(?:out of 5|★|stars)", line, re.IGNORECASE)
            if rating_match:
                current_item["rating"] = rating_match.group(1)

            # Remainder of line as title
            clean_line = price_regex.sub("", line).strip()
            if clean_line and "title" not in current_item:
                current_item["title"] = clean_line

            rows.append(current_item)
            current_item = {}
        else:
            if not current_item.get("title") and len(line) > 3:
                current_item["title"] = line

    return rows


async def browser_subregion_zoom_ocr(
    box: Optional[Dict[str, int]] = None,
    selector: Optional[str] = None,
    zoom_factor: float = 2.0,
    screenshot_base64: Optional[str] = None,
) -> Dict[str, Any]:
    """
    TOOL: High-DPI Sub-Region Zoom OCR for reading dense multi-column price grids,
    comparison tables, or partially off-screen e-commerce product listings.
    Supports optical crop by coordinate box {x, y, width, height} or CSS selector.
    """
    from backend.tools.browser_tools import browser_mgr

    cropped_img: Optional[Image.Image] = None

    try:
        # Case 1: Active Playwright browser page available
        if not screenshot_base64 and browser_mgr._page and not browser_mgr._page.is_closed():
            page = await browser_mgr.get_page()
            if selector:
                elem = await page.query_selector(selector)
                if elem:
                    # Scroll into view if partially offscreen
                    await elem.scroll_into_view_if_needed()
                    elem_bytes = await elem.screenshot()
                    cropped_img = crop_and_enhance_subregion(elem_bytes, zoom_factor=zoom_factor)
                else:
                    return {"status": "failed", "error": f"Selector '{selector}' not found on active page."}
            else:
                viewport_bytes = await page.screenshot()
                cropped_img = crop_and_enhance_subregion(viewport_bytes, box=box, zoom_factor=zoom_factor)

        # Case 2: Direct screenshot base64 passed
        elif screenshot_base64:
            cropped_img = crop_and_enhance_subregion(screenshot_base64, box=box, zoom_factor=zoom_factor)

        # Case 3: No image source available — fail explicitly with reason (no mock canvas fallback)
        else:
            return {
                "status": "error",
                "error_code": "NO_IMAGE_SOURCE",
                "error": "Sub-Region OCR unavailable: no active browser page or screenshot image was provided.",
                "structured_grid": [],
            }

        # Encode enhanced sub-region image
        buf = io.BytesIO()
        cropped_img.save(buf, format="JPEG", quality=90)
        enhanced_bytes = buf.getvalue()
        enhanced_b64 = base64.b64encode(enhanced_bytes).decode("ascii")

        # Optical Recognition: Require genuine Gemini Flash Vision OCR
        extracted_text = ""
        structured_grid = []

        from google import genai
        import dotenv
        dotenv.load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            return {
                "status": "error",
                "error_code": "MISSING_API_KEY",
                "error": "Sub-Region OCR unavailable: GEMINI_API_KEY is not configured.",
                "structured_grid": [],
            }

        try:
            client = genai.Client(api_key=api_key)
            prompt = (
                "Perform precise optical character recognition on this dense zoomed sub-region. "
                "Extract all tabular columns (Product Name, Price, Original Price, Discount, Specs) "
                "as structured rows. Return each row clearly."
            )
            def _call_gemini():
                return client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=[
                        prompt,
                        {"mime_type": "image/jpeg", "data": enhanced_bytes}
                    ]
                )
            response = await asyncio.wait_for(asyncio.to_thread(_call_gemini), timeout=4.0)
            if response and response.text:
                extracted_text = response.text
                structured_grid = parse_price_grid_heuristic(extracted_text)
        except Exception as ocr_err:
            logger.error(f"❌ [SubRegion OCR] Gemini Vision OCR API failed: {ocr_err}")
            return {
                "status": "error",
                "error_code": "OCR_API_UNAVAILABLE",
                "error": f"Sub-Region OCR failed because the Gemini Vision API is unavailable: {ocr_err}",
                "structured_grid": [],
            }

        if not extracted_text:
            return {
                "status": "error",
                "error_code": "NO_TEXT_DETECTED",
                "error": "Sub-Region OCR completed, but the vision model returned no readable text for this region.",
                "zoom_factor": zoom_factor,
                "subregion_dimensions": {"width": cropped_img.width, "height": cropped_img.height},
                "extracted_text": "",
                "structured_grid": [],
            }

        logger.info(f"🔍 [SubRegion OCR] Completed zoom OCR: {cropped_img.size} at {zoom_factor}x factor.")
        return {
            "status": "success",
            "zoom_factor": zoom_factor,
            "subregion_dimensions": {"width": cropped_img.width, "height": cropped_img.height},
            "enhanced_image_base64_preview": f"data:image/jpeg;base64,{enhanced_b64[:120]}...",
            "extracted_text": extracted_text,
            "structured_grid": structured_grid,
            "message": f"Successfully zoomed and localized text with {len(structured_grid)} detected items."
        }
    except Exception as e:
        logger.error(f"❌ [SubRegion OCR] Error: {e}", exc_info=True)
        return {"status": "failed", "error": str(e)}


SUBREGION_OCR_TOOLS = [browser_subregion_zoom_ocr]
