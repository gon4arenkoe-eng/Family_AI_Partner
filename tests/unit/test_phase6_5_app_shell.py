from app.domains.app_shell.service import INBOX_GOAL_TITLE, INBOX_PROJECT_TITLE


def test_inbox_names_are_stable():
    assert INBOX_GOAL_TITLE
    assert INBOX_PROJECT_TITLE
