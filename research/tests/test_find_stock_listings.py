"""Offline checks for the stock-listing finder (no network). Panel shapes are real Serper answers."""
from find_stock_listings import classify, parse_panel_type, parse_stock_line, same_company


def test_parse_panel_type_maps_google_codes():
    assert parse_panel_type("NASDAQ: AGLT") == ("NASDAQ", "AGLT")
    assert parse_panel_type("TYO: 6954") == ("TSE", "6954")
    assert parse_panel_type("HKG: 9880") == ("HKEX", "9880")
    assert parse_panel_type("SHA: 688165") == ("SSE", "688165")
    assert parse_panel_type("Robotics company") is None
    assert parse_panel_type("") is None


def test_parse_stock_line_still_reads_the_attribute_form():
    assert parse_stock_line("AGLT (NASDAQ) US$7.17 -0.01") == ("NASDAQ", "AGLT")
    assert parse_stock_line("Founded 1992") is None


def test_same_company_ignores_legal_suffixes_but_not_parents():
    assert same_company("Agility Robotics", "Agility Robotics, Inc.")
    assert same_company("Tesla", "Tesla Inc")
    assert same_company("Epson (Seiko Epson Corporation)", "Seiko Epson Corp")
    assert not same_company("Omron Robotics", "OMRON Corp")
    assert not same_company("Comau", "Stellantis NV")
    assert not same_company("Yamaha Motor Co., Ltd. (Robotics Division)", "Yamaha Motor Co Ltd")
    assert not same_company("Tesla", "Tesla Exploration Ltd")


def _company(name):
    return {"id": 1, "name": name, "website": ""}


def test_classify_accepts_own_panel_and_reviews_the_rest():
    agility = {"title": "Agility Robotics, Inc.", "type": "NASDAQ: AGLT", "attributes": {}}
    row = classify(_company("Agility Robotics"), agility)
    assert (row["verdict"], row["exchange"], row["ticker"]) == ("accept", "NASDAQ", "AGLT")
    parent = {"title": "Stellantis NV", "type": "NYSE: STLA", "attributes": {}}
    assert classify(_company("Comau"), parent)["verdict"] == "review"
    assert classify(_company("Comau"), {})["verdict"] == "not_listed_or_unknown"


def test_a_foreign_home_exchange_is_a_namesake():
    miko = {"id": 2285, "name": "Miko", "website": "", "country": {"code": "IN"}}
    panel = {"title": "Miko NV", "type": "EBR: MIKO"}
    assert classify(miko, panel)["verdict"] == "review"
    baidu = {"id": 1, "name": "Baidu", "website": "", "country": {"code": "CN"}}
    assert classify(baidu, {"title": "Baidu Inc", "type": "NASDAQ: BIDU"})["verdict"] == "accept"


def test_an_otc_adr_is_never_accepted():
    adr = {"title": "Yaskawa Electric Unsponsored ADR Representing 2 Ord Shs", "type": "OTCMKTS: YASKY"}
    assert classify(_company("YASKAWA Electric"), adr)["verdict"] == "review"
