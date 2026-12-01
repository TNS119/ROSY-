import pytest
from backend.main import detect_user_emotion
from backend.tools.desktop_tools import detect_desktop_actuation
from backend.tools.system_tools import get_latest_news
from backend.agent.rosy_agent import _BACKGROUND_TOOLS

def test_detect_user_emotion():
    # 1. Anger -> Crimson Red
    emo_angry = detect_user_emotion("I am angry today")
    assert emo_angry is not None
    assert emo_angry["emotion"] == "angry"
    assert emo_angry["hex"] == "#ef4444"
    assert emo_angry["rgb"] == [0.94, 0.22, 0.22]

    # 2. Joy -> Golden Amber
    emo_joy = detect_user_emotion("I feel so happy and excited")
    assert emo_joy is not None
    assert emo_joy["emotion"] == "joy"
    assert emo_joy["hex"] == "#f59e0b"

    # 3. Sadness -> Deep Indigo
    emo_sad = detect_user_emotion("I am feeling sad and depressed")
    assert emo_sad is not None
    assert emo_sad["emotion"] == "sad"
    assert emo_sad["hex"] == "#4f46e5"

    # 4. Calm -> Emerald Serenity
    emo_calm = detect_user_emotion("I feel peaceful and relaxed")
    assert emo_calm is not None
    assert emo_calm["emotion"] == "calm"
    assert emo_calm["hex"] == "#10b981"

    # 5. Stress -> Amethyst Stress
    emo_stress = detect_user_emotion("I am feeling so stressed and overwhelmed")
    assert emo_stress is not None
    assert emo_stress["emotion"] == "stressed"
    assert emo_stress["hex"] == "#8b5cf6"

    # 6. Reset / Clear
    emo_clear = detect_user_emotion("I'm not angry anymore, feeling better now")
    assert emo_clear is not None
    assert emo_clear.get("action") == "clear"

    # 7. Non-emotion utterance
    assert detect_user_emotion("What is the time?") is None

def test_detect_desktop_actuation_news():
    res = detect_desktop_actuation("what's the latest ai news")
    assert res is not None
    assert res[0] == "news"
    assert res[1] == "ai"

    res2 = detect_desktop_actuation("tell me breaking news")
    assert res2 is not None
    assert res2[0] == "news"

def test_memory_tools_not_in_background():
    assert "recall_user_memory" not in _BACKGROUND_TOOLS
    assert "save_user_memory" not in _BACKGROUND_TOOLS

def test_get_latest_news():
    news = get_latest_news("artificial intelligence")
    assert isinstance(news, str)
    assert len(news) > 20
    assert "Latest headlines" in news or "breaking news" in news.lower()
