"""Offline checks for the company-profile fields added on 2026-11-24 (no network, no paid calls)."""
import datetime

import company_research as cr


def test_founded_year_accepts_only_plausible_years():
    assert cr._founded_year("2015") == 2015
    assert cr._founded_year(1972) == 1972
    assert cr._founded_year(1700) is None
    assert cr._founded_year(datetime.date.today().year + 1) is None
    assert cr._founded_year("about 2010") is None
    assert cr._founded_year(None) is None


def test_linkedin_keeps_company_pages_only_and_canonicalises():
    assert cr._linkedin_company_url("https://de.linkedin.com/company/comau/") == "https://www.linkedin.com/company/comau"
    assert cr._linkedin_company_url("http://linkedin.com/company/agility-robotics?trk=x") == \
        "https://www.linkedin.com/company/agility-robotics"
    assert cr._linkedin_company_url("https://www.linkedin.com/in/some-person") == ""
    assert cr._linkedin_company_url("https://www.linkedin.com/posts/abc") == ""
    assert cr._linkedin_company_url("") == ""


def test_leaders_one_person_per_line_in_house_format():
    assert cr._leaders("Christophe Timmermans - CEO & Co-Founder, Pol Duthoit - CTO & Co-founder") == \
        "Christophe Timmermans (CEO & Co-Founder)\nPol Duthoit (CTO & Co-founder)"
    # commas inside one person's role stay with that person
    assert cr._leaders("Andrew Ferguson - CEO, Co-Founder, & Chairman of the Board") == \
        "Andrew Ferguson (CEO, Co-Founder, & Chairman of the Board)"
    assert cr._leaders("Felix Zhang (Founder, CEO), Bob Li (CTO)") == "Felix Zhang (Founder, CEO)\nBob Li (CTO)"
    assert cr._leaders(["Young-Jin Kim - CEO", "Jane Doe (CTO)"]) == "Young-Jin Kim (CEO)\nJane Doe (CTO)"
    assert cr._leaders("Song Yang (CEO)\nJueshen Huang (CTO)") == "Song Yang (CEO)\nJueshen Huang (CTO)"
    assert cr._leaders("Paulo Alvito (CEO) | Carlos Marques (R&D Manager)") == "Paulo Alvito (CEO)\nCarlos Marques (R&D Manager)"
    assert cr._leaders("Celina Kneiber - Managing Director; Josha Kneiber - Managing Director") == \
        "Celina Kneiber (Managing Director)\nJosha Kneiber (Managing Director)"
    assert cr._leaders("") == "" and cr._leaders(None) == ""


def test_contact_only_descriptions_are_recognised():
    assert cr.is_contact_only("info@agilityrobotics.com")
    assert cr.is_contact_only(" https://new.abb.com/contact-centers ")
    assert cr.is_contact_only("www.example.com")
    assert not cr.is_contact_only("ABB Robotics supplies industrial robots. Contact info@abb.com")
    assert not cr.is_contact_only("")


def test_domain_strips_www_prefix_only():
    assert cr._domain("https://www.agilityrobotics.com/about") == "agilityrobotics.com"
    assert cr._domain("https://wonik.com") == "wonik.com"      # lstrip('www.') used to give 'onik.com'


def test_base_domain_tells_a_cross_domain_redirect_apart():
    assert cr._base_domain("www.tesla.com") == cr._base_domain("tesla.com") == "tesla.com"
    assert cr._base_domain("uvd.blue-ocean-robotics.com") == "blue-ocean-robotics.com"
    assert cr._base_domain("shop.example.co.uk") == "example.co.uk"
    assert cr._base_domain("oishii.com") != cr._base_domain("tortugaagtech.com")


def test_list_answer_for_a_text_field_becomes_lines():
    result = cr._parse_result('{"leaders_roles": ["A - Founder", "B - CEO"], "description": "Makes arms."}')
    assert result.leaders_roles == "A (Founder)\nB (CEO)"


def test_parse_result_reads_the_new_fields():
    result = cr._parse_result('{"description": "Makes arms.", "founded_year": 1988, '
                              '"linkedin_url": "https://www.linkedin.com/company/abb-robotics/"}')
    assert result.founded_year == 1988
    assert result.linkedin_url == "https://www.linkedin.com/company/abb-robotics"
