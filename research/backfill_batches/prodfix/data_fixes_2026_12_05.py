"""Three company data fixes from Eugene's RoboList benchmark (2026-12-05).

Dry run unless STATUS_FIX_APPLY=1. Every row is checked against the value we expect
to find before anything is written; one mismatch stops the whole run. One transaction.

  1. AIST (1440): country US -> JP, website landsat.usgs.gov -> aist.go.jp.
     Also reports everything that points at the duplicate record 355, for the merge call.
  2. Catherer Precision (385): rename to Catheter Precision, slug catheter-precision
     (Company.save keeps the old slug as an alias), country US.
  3. Locus Robotics (69): robots 4885, 4884, 2536 lose Industrial-Robot and get
     Mobile-Robots + Warehouse-Robots.

Run: manage.py shell -c "import sys; exec(sys.stdin.read())" < data_fixes_2026_12_05.py
"""
import os

from django.db import transaction

from common.models import Company, CompanySlugAlias, Country
from interactions.models import Category
from robots.models import Robot

APPLY = os.environ.get('STATUS_FIX_APPLY') == '1'
print('MODE:', 'APPLY' if APPLY else 'DRY RUN')

AIST_ID, AIST_DUP_ID = 1440, 355
AIST_WEBSITE = 'https://www.aist.go.jp/index_en.html'
CATH_ID = 385
CATH_NAME, CATH_SLUG = 'Catheter Precision', 'catheter-precision'
LOCUS_ID = 69
LOCUS_ROBOTS = [4885, 4884, 2536]
DROP_CAT = 'industrial-robot'
ADD_CATS = ['mobile-robots', 'warehouse-robots']


def fail(msg):
    raise SystemExit(f'STOP: {msg}')


def cat_slugs(robot):
    return sorted(robot.categories.values_list('slug', flat=True))


# ---- read and check -------------------------------------------------------
jp = Country.objects.filter(code='JP').first() or fail('no JP country')
us = Country.objects.filter(code='US').first() or fail('no US country')

aist = Company.objects.filter(pk=AIST_ID).first() or fail('AIST 1440 missing')
if aist.country_id != us.id or 'landsat.usgs.gov' not in (aist.website or ''):
    fail(f'AIST 1440 not as expected: country={aist.country_id} website={aist.website!r}')
print(f'SNAPSHOT aist {aist.id} name={aist.name!r} slug={aist.slug} country={aist.country_id} website={aist.website!r}')

dup = Company.objects.filter(pk=AIST_DUP_ID).first()
if dup:
    print(f'DUP {dup.id} name={dup.name!r} slug={dup.slug} country={dup.country_id} website={dup.website!r} '
          f'pub={dup.publication_status} status={dup.company_status!r}')
    for rel in Company._meta.related_objects:
        acc = rel.get_accessor_name()
        try:
            mgr = getattr(dup, acc)
        except Exception:
            continue
        n = mgr.count() if hasattr(mgr, 'count') else 1
        if n:
            print(f'   linked {rel.related_model.__name__}.{rel.field.name}: {n}')
    for r in Robot.objects.filter(company_ref=dup).values('id', 'name', 'status'):
        print('   robot', r)
else:
    print('DUP 355 not found')

cath = Company.objects.filter(pk=CATH_ID).first() or fail('Catherer 385 missing')
if cath.name != 'Catherer Precision' or cath.slug != 'catherer-precision':
    fail(f'385 not as expected: {cath.name!r} {cath.slug}')
if cath.country_id not in (None, us.id):
    fail(f'385 has an unexpected country {cath.country_id}')
if Company.objects.filter(slug=CATH_SLUG).exclude(pk=CATH_ID).exists():
    fail('slug catheter-precision already taken')
if Company.objects.filter(name__iexact=CATH_NAME).exclude(pk=CATH_ID).exists():
    fail('name Catheter Precision already taken')
if CompanySlugAlias.objects.filter(slug=CATH_SLUG).exclude(company_id=CATH_ID).exists():
    fail('alias catheter-precision points at another company')
cath_tr = list(cath.translations.filter(name__icontains='Catherer').values_list('id', 'locale', 'name'))
print(f'SNAPSHOT cath {cath.id} name={cath.name!r} slug={cath.slug} country={cath.country_id} translations_to_fix={cath_tr}')

drop = Category.objects.filter(slug=DROP_CAT).first() or fail(f'no category {DROP_CAT}')
adds = list(Category.objects.filter(slug__in=ADD_CATS))
if len(adds) != len(ADD_CATS):
    fail(f'categories missing: {set(ADD_CATS) - {c.slug for c in adds}}')
robots = list(Robot.objects.filter(pk__in=LOCUS_ROBOTS, company_ref_id=LOCUS_ID))
if len(robots) != len(LOCUS_ROBOTS):
    fail(f'expected {len(LOCUS_ROBOTS)} Locus robots, found {len(robots)}')
for r in robots:
    cs = cat_slugs(r)
    if cs != [DROP_CAT]:
        fail(f'robot {r.id} categories not as expected: {cs}')
    print(f'SNAPSHOT robot {r.id} {r.name!r} status={r.status} cats={cs}')

# ---- write ----------------------------------------------------------------
print('PLAN: aist country -> JP, website ->', AIST_WEBSITE)
print(f'PLAN: 385 -> {CATH_NAME!r} slug {CATH_SLUG} country US; {len(cath_tr)} translation names')
print(f'PLAN: robots {LOCUS_ROBOTS} cats -> {sorted(ADD_CATS)}')

if APPLY:
    with transaction.atomic():
        aist.country = jp
        aist.website = AIST_WEBSITE
        aist.save(update_fields=['country', 'website'])

        cath.name = CATH_NAME
        cath.slug = CATH_SLUG
        cath.country = us
        cath.save(update_fields=['name', 'slug', 'country'])
        for tid, _loc, nm in cath_tr:
            cath.translations.filter(pk=tid).update(name=nm.replace('Catherer', 'Catheter'))

        for r in robots:
            r.categories.remove(drop)
            r.categories.add(*adds)

        # read back inside the transaction; any mismatch rolls everything back
        a = Company.objects.get(pk=AIST_ID)
        c = Company.objects.get(pk=CATH_ID)
        if a.country_id != jp.id or a.website != AIST_WEBSITE:
            fail('AIST read-back mismatch')
        if c.name != CATH_NAME or c.slug != CATH_SLUG or c.country_id != us.id:
            fail(f'385 read-back mismatch: {c.name!r} {c.slug} {c.country_id}')
        if not CompanySlugAlias.objects.filter(slug='catherer-precision', company_id=CATH_ID).exists():
            fail('old slug alias was not recorded')
        for r in Robot.objects.filter(pk__in=LOCUS_ROBOTS):
            if cat_slugs(r) != sorted(ADD_CATS):
                fail(f'robot {r.id} read-back {cat_slugs(r)}')
    print('APPLIED and read back OK')
else:
    print('DRY RUN: nothing written')
