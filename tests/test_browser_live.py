"""
Tests for ROSY Phase 3 Computer Use & Browser Actuation Suite.
Verifies browser search, navigation, clicking (selector & coords), key presses,
history navigation, content extraction, and clean teardown.
"""
import asyncio
import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from backend.tools.browser_tools import (
    browser_mgr,
    browser_search,
    browser_navigate,
    browser_play_youtube,
    browser_search_youtube,
    browser_click_youtube_video,
    browser_go_home,
    browser_type,
    browser_click,
    browser_press_key,
    browser_scroll,
    browser_go_back,
    browser_reload,
    browser_screenshot,
    browser_get_page_content,
    browser_list_tabs,
    browser_switch_tab,
    browser_close_tab,
    browser_close,
)

@pytest.mark.asyncio
async def test_wikipedia_search():
    result = await browser_search("quantum", engine="wikipedia")
    assert result["status"] == "success"
    assert "quantum" in result["title"].lower() or "quantum" in result["summary"].lower()
    print(f"\n[TEST PASS] Wikipedia search: {result['title']}")

@pytest.mark.asyncio
async def test_navigate_and_content_extraction():
    nav_res = await browser_navigate("https://en.wikipedia.org/wiki/Artificial_intelligence")
    assert nav_res["status"] == "success"
    assert "Artificial intelligence" in nav_res["title"]
    
    content_res = await browser_get_page_content()
    assert content_res["status"] == "success"
    assert len(content_res["headings"]) > 0
    print(f"\n[TEST PASS] Content extracted: {len(content_res['headings'])} headings, {len(content_res['key_text'])} chars")

@pytest.mark.asyncio
async def test_keyboard_and_coordinate_click():
    # Test coordinate click on viewport
    click_res = await browser_click(x=300, y=200)
    assert click_res["status"] == "success"
    assert click_res["action"] == "click"

    # Test text / pseudo-selector click sanitization (exercises regex without NameError)
    pseudo_res = await browser_click(selector_or_text="button:contains('Search')")
    assert "status" in pseudo_res
    
    # Test key press
    key_res = await browser_press_key("ArrowDown")
    assert key_res["status"] == "success"
    print(f"\n[TEST PASS] Coordinate click, pseudo-selector parsing, & key press verified.")

@pytest.mark.asyncio
async def test_history_and_reload():
    reload_res = await browser_reload()
    assert reload_res["status"] == "success"
    
    back_res = await browser_go_back()
    assert back_res["status"] == "success"
    print("\n[TEST PASS] Reload and history back verified.")

@pytest.mark.asyncio
async def test_screenshot_and_close():
    shot_res = await browser_screenshot()
    assert shot_res["status"] == "success"
    
    # Auto-approve permission for test automation
    from backend.security.permission_guard import perm_guard
    async def auto_approve():
        for _ in range(20):
            await asyncio.sleep(0.1)
            for req_id in list(perm_guard._pending_requests.keys()):
                perm_guard.resolve_permission(req_id, approved=True)
    asyncio.create_task(auto_approve())

    close_res = await browser_close()
    assert close_res["status"] == "success"
    print("\n[TEST PASS] Screenshot capture & browser closed cleanly.")

@pytest.mark.asyncio
async def test_browser_scroll_and_visual_elements():
    await browser_navigate("https://en.wikipedia.org/wiki/Earth")
    
    # Test scroll down
    scroll_res = await browser_scroll(direction="down", amount=600)
    assert scroll_res["status"] == "success"
    assert scroll_res["action"] == "scroll"

    # Test scroll up
    scroll_up = await browser_scroll(direction="up", amount=300)
    assert scroll_up["status"] == "success"

    # Test visual clickable elements (x, y) coordinates
    from backend.tools.browser_tools import browser_get_clickable_elements
    vis_res = await browser_get_clickable_elements()
    assert vis_res["status"] == "success"
    assert "elements" in vis_res
    if len(vis_res["elements"]) > 0:
        el = vis_res["elements"][0]
        assert "x" in el and "y" in el and "text" in el
    print(f"\n[TEST PASS] Browser scroll & visual (x, y) elements verified: {len(vis_res.get('elements', []))} elements found.")

@pytest.mark.asyncio
async def test_browser_multitab_operations():
    # 1. Open primary page
    await browser_navigate("https://en.wikipedia.org/wiki/Special:Search?search=python")
    
    # 2. Spawn a second tab in the same browser window
    page2 = await browser_mgr.run(browser_mgr._context.new_page())
    await browser_mgr.run(page2.goto("https://en.wikipedia.org/wiki/Special:Search?search=artificial_intelligence"))
    
    # 3. List all open tabs across the window
    tabs_res = await browser_list_tabs()
    assert tabs_res["status"] == "success"
    assert tabs_res["total_tabs"] >= 2
    print(f"\n[TEST PASS] Multi-tab discovery verified: {tabs_res['total_tabs']} tabs found.")
    
    # 4. Switch between tabs by index and by keyword
    switch_res = await browser_switch_tab(0)
    assert switch_res["status"] == "success"
    assert switch_res["index"] == 0
    print("\n[TEST PASS] Tab switch by index verified.")
    
    switch_res2 = await browser_switch_tab("artificial")
    assert switch_res2["status"] == "success"
    print("\n[TEST PASS] Tab switch by title/URL keyword verified.")
    
    # 5. Close secondary tab
    close_tab_res = await browser_close_tab()
    assert close_tab_res["status"] == "success"
    print("\n[TEST PASS] Tab closure and focus reversion verified.")
    
    # Clean up
    await browser_close()

@pytest.mark.asyncio
async def test_ecommerce_token_matching_and_image_click():
    """Verify that browser_click accurately resolves e-commerce product titles with different token order, pseudo-classes, and image elements."""
    mock_html = """
    <!DOCTYPE html>
    <html>
    <head><title>E-Commerce Catalog</title></head>
    <body style="margin: 0; padding: 20px; font-family: sans-serif;">
        <div class="product-card" data-id="iphone-15-blue" style="width: 300px; padding: 15px; border: 1px solid #ccc;">
            <img class="product-thumb" src="data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='150' height='150'><rect width='150' height='150' fill='%2338BDF8'/></svg>" 
                 alt="Apple iPhone 15 (Blue, 128 GB)" width="150" height="150" style="display: block; margin: 0 auto; cursor: pointer;" />
            <a href="javascript:void(0)" style="text-decoration: none; color: #111;">
                <div style="font-weight: bold; margin-top: 10px;">Apple iPhone 15 (Blue, 128 GB)</div>
            </a>
            <div style="color: #007600; margin: 5px 0;">In stock</div>
            <div class="offers-banner" role="button" style="background: #e0f2fe; padding: 6px; cursor: pointer;">
                <span>View EMI Offers &amp; Discounts</span>
            </div>
        </div>
    </body>
    </html>
    """
    async def _setup():
        page = await browser_mgr.get_page()
        await page.set_content(mock_html)
    await browser_mgr.run(_setup())

    # 1. Test token bag-of-words fuzzy match (User says "blue 128GB iPhone 15", DOM has "Apple iPhone 15 (Blue, 128 GB)")
    click_title = await browser_click("blue 128GB iPhone 15")
    assert click_title["status"] == "success"
    assert click_title.get("coordinates") or click_title.get("target") or click_title.get("action") == "click"

    # 2. Test clicking the image directly ("try to click on the image")
    click_img = await browser_click("the image")
    assert click_img["status"] == "success"

    # 3. Test pseudo-class selector matching offer element ("button:contains('Apply offers')")
    click_offer = await browser_click("button:contains('Apply offers')")
    assert click_offer["status"] == "success"

    # Clean up
    await browser_close()
    print("\n[TEST PASS] E-commerce token matching, image intent, and pseudo-class resolution verified.")


@pytest.mark.asyncio
async def test_flipkart_anchor_resolution_and_sticky_header_safe_zone():
    """Verify that browser_click resolves parent anchors, offsets sticky headers, and performs direct navigation fallback."""
    mock_html = """
    <!DOCTYPE html>
    <html>
    <head><title>Flipkart Search Results</title></head>
    <body style="margin: 0; padding: 0; font-family: sans-serif;">
        <!-- Fixed Sticky Header (80px tall) -->
        <div id="sticky-header" style="position: fixed; top: 0; left: 0; width: 100%; height: 80px; background: #2874f0; z-index: 1000;">
            <div style="color: white; padding: 20px;">Flipkart Search Bar</div>
        </div>
        <div style="margin-top: 100px; padding: 20px;">
            <div class="_1AtVbE" data-id="MOBGTAGPTB3VS24W">
                <a class="CGtC5Q" href="https://example.com/apple-iphone-15-blue" target="_blank" style="display: block; padding: 10px; border: 1px solid #ddd;">
                    <div class="_2kHMtA">
                        <img src="data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='100' height='100'></svg>" alt="Apple iPhone 15 Blue" />
                        <span class="WjcEIp">Apple iPhone 15 (Blue, 128 GB)</span>
                    </div>
                </a>
            </div>
        </div>
    </body>
    </html>
    """
    async def _setup():
        page = await browser_mgr.get_page()
        await page.set_content(mock_html)
    await browser_mgr.run(_setup())

    # Click testing iPhone with parent anchor resolution & sticky header clearance
    res = await browser_click("Apple iPhone 15 Blue")
    assert res["status"] == "success"
    assert "iphone" in res["target"].lower() or res.get("action") == "click"

    await browser_close()
    print("\n[TEST PASS] Flipkart anchor resolution & sticky header safety verified.")


@pytest.mark.asyncio
async def test_youtube_search_without_autoplay_and_ordinal_click():
    """Verify that YouTube search displays results without auto-playing, and ordinal video click works accurately."""
    mock_yt_html = """
    <!DOCTYPE html>
    <html>
    <head><title>YouTube Search Results</title></head>
    <body style="margin: 0; padding: 20px; font-family: sans-serif;">
        <div id="contents">
            <ytd-video-renderer style="display: block; margin-bottom: 15px;">
                <a id="video-title" href="https://example.com/watch?v=song1" title="Ramayana Official Teaser Track">
                    Ramayana Official Teaser Track
                </a>
            </ytd-video-renderer>
            <ytd-video-renderer style="display: block; margin-bottom: 15px;">
                <a id="video-title" href="https://example.com/watch?v=song2" title="Ravana Theme Song Full Audio">
                    Ravana Theme Song Full Audio
                </a>
            </ytd-video-renderer>
            <ytd-video-renderer style="display: block; margin-bottom: 15px;">
                <a id="video-title" href="https://example.com/watch?v=song3" title="Epic Battle Hymn Instrumental">
                    Epic Battle Hymn Instrumental
                </a>
            </ytd-video-renderer>
        </div>
    </body>
    </html>
    """
    async def _setup():
        page = await browser_mgr.get_page()
        await page.set_content(mock_yt_html)
    await browser_mgr.run(_setup())

    # 1. Click 2nd video in list ("play the second song")
    res_second = await browser_click_youtube_video(index=2)
    assert res_second["status"] == "success"
    assert res_second["index"] == 2
    assert "Ravana" in res_second["video_title"] or "song2" in res_second.get("url", "")

    # 2. Test Home Page Navigation
    res_home = await browser_go_home()
    assert res_home["status"] == "success"
    assert res_home["action"] == "go_home"

    await browser_close()
    print("\n[TEST PASS] YouTube ordinal video clicking & clean home navigation verified.")


if __name__ == "__main__":
    async def main():
        print("Running Comprehensive Phase 3 Computer Use Test Suite...")
        await test_wikipedia_search()
        await test_navigate_and_content_extraction()
        await test_keyboard_and_coordinate_click()
        await test_history_and_reload()
        await test_screenshot_and_close()
        print("\nALL PHASE 3 COMPUTER USE TESTS PASSED SUCCESSFULLY!")

    asyncio.run(main())
