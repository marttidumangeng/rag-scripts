"""Public/private pass 1 review (2026-12-03): the 32 'public, no ticker' + 5 inconsistent rows.

Hand-reviewed from listing_check.py output (data/pass1_dry.json + data/pass1b_dry.json). Nothing is applied from here yet.
kind: 'fill' = only blank fields (API path); 'correction' = changes a value on a published company (guarded shell script).
'needs_deploy' = uses a new status value (subsidiary / institution) that the server does not accept yet.
CHECK = a fact I could not confirm from the captured evidence; verify before applying.
"""

# id: (status, exchange, ticker, parent, clear_maturity, note)
DECISIONS = {
    # Listed themselves: add the exchange + ticker
    32: ('public', 'SSE', '603486', '', False, ''),
    292: ('public', 'OSE', 'KMAR', '', False, 'Kongsberg Maritime ASA began trading on Oslo Bors'),
    329: ('public', 'HKEX', '2252', '', False, 'parent MicroPort Scientific is separately listed (HKEX 0853)'),
    2331: ('public', 'TWSE', '2377', '', False, ''),
    2639: ('public', 'KOSDAQ', '290660', '', False, 'renamed Dynamic Solution Co., Ltd. in April 2026'),
    1060: ('public', 'SSE', '603728', '', False, ''),
    2337: ('public', 'TWSE', '9925', '', False, ''),
    321: ('public', 'NYSE', 'RBOT', '', False, ''),
    1912: ('public', '', '', '', False, 'already has TSE PRIME 6258; status was blank'),
    1990: ('public', 'SZSE', '301261', '', False, 'listed on ChiNext (GEM); we had private'),
    # Part of a listed group
    804: ('subsidiary', '', '', 'Ocado Group (LSE: OCDO)', True, 'bought from Shopify'),
    190: ('subsidiary', '', '', 'ABB Ltd (SIX: ABBN)', True, 'checked 2026-12-03: SoftBank purchase blocked by China (Nov 2026), so still ABB'),
    7: ('subsidiary', '', '', 'ST Engineering (SGX: S63)', True, 'checked 2026-12-03: acquired 2017, ST Engineering is SGX S63'),
    242: ('subsidiary', '', '', 'SoftBank Group (TSE: 9984), via SVF II', False, 'taken private 2023'),
    256: ('subsidiary', '', '', 'SoftBank Group (TSE: 9984)', False, 'taken private 2023'),
    18: ('subsidiary', '', '', 'Hyundai Motor Group', False, ''),
    774: ('subsidiary', '', '', 'DENSO Corporation (TSE: 6902)', False, ''),
    428: ('subsidiary', '', '', 'Exail Technologies (EPA: EXA)', False, ''),
    227: ('subsidiary', '', '', 'Hanwha Corporation (KRX: 000880)', False, ''),
    2060: ('subsidiary', '', '', 'Hexagon AB', False, ''),
    204: ('subsidiary', '', '', 'Hikvision (SZSE: 002415)', False, ''),
    49: ('subsidiary', '', '', 'HD Hyundai', False, ''),
    773: ('subsidiary', '', '', 'Kawasaki Heavy Industries (TSE: 7012)', False, ''),
    1396: ('subsidiary', '', '', 'Midea Group', True, 'delisted 2022'),
    288: ('subsidiary', '', '', 'Rheinmetall AG', False, ''),
    141: ('subsidiary', '', '', 'EagleNXT (formerly AgEagle Aerial Systems)', False, 'checked 2026-12-03: AgEagle renamed EagleNXT Sep 2025; senseFly SA is its subsidiary'),
    # Research / government
    42: ('institution', '', '', '', True, ''),
    816: ('institution', '', '', '', False, ''),
    50: ('institution', '', '', '', False, ''),
    53: ('institution', '', '', '', True, ''),
    128: ('institution', '', '', 'NASA', False, ''),
    1284: ('institution', '', '', 'Chinese Academy of Sciences', False, ''),
    # Privately held
    250: ('private', '', '', '', False, 'venture-funded, no listing found'),
    328: ('private', '', '', 'KARL STORZ', False, 'model said subsidiary; KARL STORZ is family-owned, so private'),
    147: ('private', '', '', 'Wandercraft', False, 'acquired by Wandercraft (private); EKSO ticker no longer active'),
    362: ('private', '', '', 'Freudenberg', False, 'checked 2026-12-03: delisted from Nasdaq Copenhagen 12 May 2026; Freudenberg is family-owned'),
    17: ('private', '', '', '', True, 'model picked up Bosch Limited (India); Robert Bosch GmbH is not listed: only clear the funding stage'),
}

# Pilot (data/pilot_dry.json): rows rejected on review -> leave blank
PILOT_REJECT = {
    2326: 'Fujita Corporation: model said private; it is a subsidiary of Daiwa House (TSE: 1925), not in the evidence',
    3000: 'evidence is a generic PitchBook blurb',
    2744: 'evidence is a secondary-share platform blurb',
    2551: 'evidence only names founders',
}
PILOT_FLAG = {1186: 'TLIBOT is quoted on NEEQ (China New Third Board), an OTC market: public or private?'}
