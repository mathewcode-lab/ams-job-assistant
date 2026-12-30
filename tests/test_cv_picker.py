from ams_assistant.cv_picker import pick_profile
from helpers import make_config
import tempfile


def test_each_title_gets_its_profile():
    profiles = make_config(tempfile.mkdtemp()).profiles
    assert pick_profile("Abwascher/in", profiles).name == "kitchen"
    assert pick_profile("Reinigungskraft (m/w/d)", profiles).name == "cleaning"
    assert pick_profile("Warenzusteller/in", profiles).name == "delivery"
    assert pick_profile("Lagerarbeiter", profiles).name == "general"


def test_unknown_title_gets_no_profile():
    assert pick_profile("Bauingenieur", make_config(tempfile.mkdtemp()).profiles) is None


def test_first_matching_profile_wins():
    profiles = make_config(tempfile.mkdtemp()).profiles
    assert pick_profile("Küchenhilfe und Reinigung", profiles).name == "kitchen"
