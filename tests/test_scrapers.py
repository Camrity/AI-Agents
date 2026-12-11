from pathlib import Path
from unittest.mock import patch, MagicMock
from src.scrapers.lever_scraper import scrape_lever
from src.scrapers.greenhouse_scraper import scrape_greenhouse

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
LEVER_FIXTURE_URL = (FIXTURES_DIR / "lever.html").as_uri()
GREENHOUSE_FIXTURE_URL = (FIXTURES_DIR / "greenhouse.html").as_uri()
EMPTY_FIXTURE_URL = (FIXTURES_DIR / "empty.html").as_uri()


@patch("src.scrapers.lever_scraper.time.sleep")
@patch("src.scrapers.lever_scraper.SessionLocal")
def test_lever_scraper_extracts_all_fields(mock_session_local, mock_sleep):
    mock_db = MagicMock()
    mock_session_local.return_value = mock_db

    scrape_lever(LEVER_FIXTURE_URL, "job")

    assert mock_db.add.call_count == 2

    # Check first job
    first_job = mock_db.add.call_args_list[0][0][0]
    expected_company = FIXTURES_DIR.parts[1]
    assert first_job.company_name == expected_company
    assert first_job.role_title == "Software Engineer Intern"
    assert first_job.location == "San Francisco, CA"
    assert "mock_jd.html" in first_job.application_url
    assert "This is the job description." in first_job.jd_text
    assert first_job.source == "lever"


@patch("src.scrapers.lever_scraper.time.sleep")
@patch("src.scrapers.lever_scraper.SessionLocal")
def test_lever_scraper_listing_type(mock_session_local, mock_sleep):
    mock_db = MagicMock()
    mock_session_local.return_value = mock_db

    scrape_lever(LEVER_FIXTURE_URL, "job")

    jobs = [call_args[0][0] for call_args in mock_db.add.call_args_list]

    assert jobs[0].listing_type == "internship"
    assert jobs[1].listing_type == "job"


@patch("src.scrapers.lever_scraper.time.sleep")
@patch("src.scrapers.lever_scraper.SessionLocal")
def test_lever_scraper_empty_page(mock_session_local, mock_sleep):
    mock_db = MagicMock()
    mock_session_local.return_value = mock_db

    scrape_lever(EMPTY_FIXTURE_URL, "job")

    assert mock_db.add.call_count == 0


@patch("src.scrapers.greenhouse_scraper.time.sleep")
@patch("src.scrapers.greenhouse_scraper.SessionLocal")
def test_greenhouse_scraper_extracts_all_fields(mock_session_local, mock_sleep):
    mock_db = MagicMock()
    mock_session_local.return_value = mock_db

    scrape_greenhouse(GREENHOUSE_FIXTURE_URL, "job")

    assert mock_db.add.call_count == 3

    # Check first job
    first_job = mock_db.add.call_args_list[0][0][0]
    expected_company = FIXTURES_DIR.parts[1]
    assert first_job.company_name == expected_company
    assert first_job.role_title == "Software Engineer Intern"
    assert first_job.location == "San Francisco, CA"
    assert "mock_jd.html" in first_job.application_url
    assert "This is the job description." in first_job.jd_text
    assert first_job.source == "greenhouse"


@patch("src.scrapers.greenhouse_scraper.time.sleep")
@patch("src.scrapers.greenhouse_scraper.SessionLocal")
def test_greenhouse_scraper_listing_type(mock_session_local, mock_sleep):
    mock_db = MagicMock()
    mock_session_local.return_value = mock_db

    scrape_greenhouse(GREENHOUSE_FIXTURE_URL, "job")

    jobs = [call_args[0][0] for call_args in mock_db.add.call_args_list]

    assert jobs[0].listing_type == "internship"
    assert jobs[1].listing_type == "job"
    assert jobs[2].listing_type == "internship"


@patch("src.scrapers.greenhouse_scraper.time.sleep")
@patch("src.scrapers.greenhouse_scraper.SessionLocal")
def test_greenhouse_scraper_empty_page(mock_session_local, mock_sleep):
    mock_db = MagicMock()
    mock_session_local.return_value = mock_db

    scrape_greenhouse(EMPTY_FIXTURE_URL, "job")

    assert mock_db.add.call_count == 0


@patch("src.scrapers.generic_scraper.scrape_dynamic")
@patch("src.scrapers.generic_scraper.scrape_static")
@patch("src.scrapers.generic_scraper.is_page_dynamic")
def test_generic_scraper_routing(mock_is_dynamic, mock_scrape_static, mock_scrape_dynamic):
    from src.scrapers.generic_scraper import scrape_generic

    # Test static routing
    mock_is_dynamic.return_value = False
    scrape_generic("http://example.com", "job")
    mock_scrape_static.assert_called_once_with("http://example.com", "job")
    mock_scrape_dynamic.assert_not_called()

    mock_scrape_static.reset_mock()
    mock_scrape_dynamic.reset_mock()

    # Test dynamic routing
    mock_is_dynamic.return_value = True
    scrape_generic("http://example.com", "job")
    mock_scrape_dynamic.assert_called_once_with("http://example.com", "job")
    mock_scrape_static.assert_not_called()
