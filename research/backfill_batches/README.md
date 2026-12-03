# Company profile backfill in reviewed batches

Fills blank company fields (founded year, HQ, LinkedIn, leaders, description, country) on prod, 100 companies at a time, with a human review between research and write.

Run everything from `scripts/research`. Working files go in `data/` (not in git).

1. `python backfill_batches/dry_capture.py backfill_batches/data/batchX.txt backfill_batches/data/batchX_dry.json` researches each company and saves the full proposed patch. Nothing is written. Gemini costs about US$0.002 a company.
2. `python backfill_batches/show.py backfill_batches/data/batchX_dry.json > backfill_batches/data/batchX_review.txt` renders it for review.
3. Write `reviews/batchX.py` (rejected rows, dropped fields, hand-written leaders) and run it. It writes `data/batchX_apply.json`.
4. `python backfill_batches/apply_reviewed.py backfill_batches/data/batchX_apply.json` previews. Add `--apply` to write. It re-reads each company and only fills fields that are still blank and not held back by a research note.
5. `python backfill_batches/readback.py backfill_batches/data/batchX_apply_applied.json` compares the written values with the public API.

`count_gaps.py` downloads all published companies to `data/companies_snapshot.json`.

History: batches A-J (2026-12-02) updated 675 companies. Their working files were in a session temp folder that was cleared, so only these scripts (rebuilt from the session transcript) and the review of batch K survive.
