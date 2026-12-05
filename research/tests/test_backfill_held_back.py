"""Notes that leave a field blank on purpose keep the backfill out of it (real notes from 2026-11-24)."""
from backfill_company_info import held_back_fields


def test_founded_year_left_blank_is_held_back():
    notes = ("Legal entity MAXAGV AB. founded_year left blank: gap list says 1980, site gives 1987/1993 "
             "origins and '35+ years'. Robots: 9256-9261 CX12/CX10.")
    assert held_back_fields(notes) == {"founded_year"}


def test_several_fields_in_one_sentence():
    notes = ("About and Contact pages are images only, so founded_year, address and leaders are left blank. "
             "www.drrobot.com returns 403 to scripted fetches.")
    assert held_back_fields(notes) == {"founded_year", "hq_address", "leaders_roles"}


def test_est_abbreviation_counts_as_founding_and_does_not_end_the_sentence():
    notes = ("2026-10-22 WR2026 B band (list est. 2017; directories say 2017 or 2021; site gives none - left blank). "
             "Legal name Atlas Robotics and Automation, Inc.")
    assert held_back_fields(notes) == {"founded_year"}
    assert held_back_fields("Created from the gap list (est. 2011 per list). Logo set.") == set()


def test_left_empty_wording_is_held_back():
    notes = ("HQ and US office taken from the maker's contact page. Founded year left blank: the site does not state it. "
             "Leaders left empty by rule (no individuals' names). Mini Mitra not staged.")
    assert held_back_fields(notes) == {"founded_year", "leaders_roles"}


def test_not_set_wording_and_unrelated_sentences():
    notes = ("Founding year (list says 2009; a search summary said 2010) and HQ town not confirmed on the site, "
             "so not set. Logo set from the homepage.")
    assert held_back_fields(notes) == {"founded_year", "hq_address"}
    assert held_back_fields("Created 2026-10-13 from the gap list. Founded 1995 per the about page.") == set()
    assert held_back_fields("") == set()
