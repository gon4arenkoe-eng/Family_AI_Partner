from app.domains.action.voice_intent import parse_computer_intent


def test_open_notepad_routes_to_action_layer():
    intent = parse_computer_intent("Фима, открой блокнот")
    assert intent is not None
    assert intent.capability == "computer.apps.launch"
    assert intent.parameters["target"] == "notepad.exe"


def test_open_youtube_routes_to_browser_action():
    intent = parse_computer_intent("открой ютуб")
    assert intent is not None
    assert intent.capability == "computer.browser.open"
    assert intent.parameters["url"] == "https://www.youtube.com"


def test_search_routes_to_google_without_shell():
    intent = parse_computer_intent("найди в интернете погода завтра")
    assert intent is not None
    assert intent.capability == "computer.browser.open"
    assert "google.com/search" in intent.parameters["url"]


def test_normal_chat_is_not_misclassified():
    assert parse_computer_intent("как у нас дела сегодня?") is None
