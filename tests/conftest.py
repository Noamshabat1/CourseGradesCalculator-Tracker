import pytest

from grades_tracker.tracker import Tracker


@pytest.fixture
def tracker(tmp_path):
    return Tracker(tmp_path / "data")


@pytest.fixture
def full_tracker(tracker):
    """A grade book with the sample student in it."""
    tracker.load_sample()
    return tracker
