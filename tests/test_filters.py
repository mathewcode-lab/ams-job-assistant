from ams_assistant.filters import (evaluate_job, exclusion_reason, extract_email, license_hits,
                                   needs_own_car, online_apply_info)
from helpers import make_config, make_job
import tempfile


def test_license_b_is_found_in_different_wordings():
    assert "Fuehrerschein B" in license_hits("Wir erwarten Führerschein B und Pünktlichkeit")
    assert "Klasse B" in license_hits("Führerschein der Klasse B erforderlich")
    assert license_hits("Wir suchen Verstärkung für unser Team") == []


def test_license_klasse_bildung_is_not_a_licence():
    assert license_hits("Klasse Bildung ist uns wichtig") == []


def test_forklift_crane_and_truck_licence_are_excluded():
    assert exclusion_reason("Staplerschein erforderlich") == "forklift"
    assert exclusion_reason("Kranführerschein von Vorteil") == "crane"
    assert exclusion_reason("Führerschein C und CE") == "licence C/D"


def test_hospital_is_not_a_crane():
    assert exclusion_reason("Reinigung im Krankenhaus") == ""


def test_high_german_level_and_training_are_excluded():
    assert exclusion_reason("Deutsch auf Niveau B2 erforderlich") == "high German level"
    assert exclusion_reason("Abgeschlossene Berufsausbildung") == "training or degree"
    assert exclusion_reason("Einschlägige Berufserfahrung") == "experience required"


def test_own_car_required_but_optional_is_fine():
    assert needs_own_car("Führerschein B und eigenes Fahrzeug erforderlich")
    assert needs_own_car("Privat PKW zum Erreichen der Arbeitsstelle")
    assert not needs_own_car("Führerschein B und PKW von Vorteil")
    assert not needs_own_car("Firmenauto steht zur Verfügung")


def test_extract_email_ignores_empty_share_links():
    # the portal has a "share this job" mailto link with no address: it must be ignored
    assert extract_email("Bewerbung an hr@firma.at", ["", "hr@firma.at"]) == "hr@firma.at"
    assert extract_email("Keine Adresse", [""]) == ""
    assert extract_email("Mail an noreply@firma.at", []) == ""


def test_online_application_is_detected():
    flag, links = online_apply_info("Bewerben Sie sich online.", [("https://karriere.firma.at/jobs", "Jetzt bewerben")])
    assert flag and links == ["https://karriere.firma.at/jobs"]
    flag, links = online_apply_info("Bewerbungen bitte nur online über unser Karriereportal.", [])
    assert flag and links == []
    flag, _ = online_apply_info("Senden Sie Ihre Unterlagen per E-Mail.", [("https://www.ams.at/", "AMS")])
    assert not flag


def test_evaluate_job_statuses():
    cfg = make_config(tempfile.mkdtemp())
    ready = make_job("Reinigungskraft", "Bewerbung an hr@firma.at", ["hr@firma.at"])
    assert evaluate_job(ready, cfg.profiles).status == "READY"

    online = make_job("Reinigungskraft", "Bitte online bewerben", links=[("https://firma.at/karriere", "Bewerben")])
    assert evaluate_job(online, cfg.profiles).status == "ONLINE"

    nothing = make_job("Reinigungskraft", "Ruf uns nicht an.")
    assert evaluate_job(nothing, cfg.profiles).status == "NO_CONTACT"

    forklift = make_job("Lagerarbeiter", "Staplerschein nötig. hr@firma.at", ["hr@firma.at"])
    d = evaluate_job(forklift, cfg.profiles)
    assert (d.status, d.reason) == ("SKIP", "forklift")

    unrelated = make_job("Software Engineer", "hr@firma.at", ["hr@firma.at"])
    assert evaluate_job(unrelated, cfg.profiles).status == "IRRELEVANT"

    taxi = make_job("Taxifahrer", "hr@firma.at", ["hr@firma.at"])
    assert evaluate_job(taxi, cfg.profiles).status == "SKIP"
