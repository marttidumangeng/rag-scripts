"""Merge the duplicate AIST record 355 into 1440 (2026-12-05), same steps as the admin merge.

Dry run unless STATUS_FIX_APPLY=1. 1440 keeps its name, slug, description and robot; 355's
3 videos move to 1440, its slug (and any aliases) redirect to 1440, then 355 is deleted.
Run: manage.py shell -c "import sys; exec(sys.stdin.read())" < aist_merge_2026_12_05.py
"""
import os

from django.db import transaction

from common.models import Company, CompanySlugAlias
from content.models import RobotArticle
from robots.models import Robot, RobotCompanyOwner
from videos.models import Video

APPLY = os.environ.get('STATUS_FIX_APPLY') == '1'
KEEP_ID, MERGE_ID = 1440, 355
print('MODE:', 'APPLY' if APPLY else 'DRY RUN')


def fail(msg):
    raise SystemExit(f'STOP: {msg}')


keep = Company.objects.filter(pk=KEEP_ID).first() or fail('1440 missing')
merge = Company.objects.filter(pk=MERGE_ID).first() or fail('355 missing')
if 'aist.go.jp' not in keep.website or keep.country.code != 'JP':
    fail(f'1440 not fixed yet: {keep.website} {keep.country_id}')
if not merge.name.startswith('AIST (National Institute'):
    fail(f'355 is not the AIST duplicate: {merge.name!r}')

n_robots = Robot.objects.filter(company_ref=merge).count()
n_owner = RobotCompanyOwner.objects.filter(company=merge).count()
n_art = RobotArticle.objects.filter(company_ref=merge).count()
vids = list(Video.objects.filter(company_ref=merge).values_list('id', flat=True))
aliases = list(CompanySlugAlias.objects.filter(company=merge).values_list('slug', flat=True))
print(f'SNAPSHOT 355 slug={merge.slug} robots={n_robots} owner_links={n_owner} articles={n_art} '
      f'videos={vids} aliases={aliases} translations={merge.translations.count()}')
if (n_robots, n_owner, n_art, len(vids)) != (0, 0, 0, 3):
    fail('linked counts changed since the dry run of 2026-12-05; re-check before merging')

if APPLY:
    merge_slug = merge.slug
    with transaction.atomic():
        Video.objects.filter(company_ref=merge).update(company_ref=keep)
        CompanySlugAlias.objects.filter(company=merge).update(company=keep)
        merge.delete()
        CompanySlugAlias.record(merge_slug, keep, CompanySlugAlias.SOURCE_MERGE)
        if Company.objects.filter(pk=MERGE_ID).exists():
            fail('355 still exists')
        if Video.objects.filter(pk__in=vids, company_ref_id=KEEP_ID).count() != len(vids):
            fail('videos not moved')
        if not CompanySlugAlias.objects.filter(slug=merge_slug, company_id=KEEP_ID).exists():
            fail('slug alias missing')
    print('APPLIED and read back OK')
else:
    print('DRY RUN: nothing written')
