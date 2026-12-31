# YouthOpps data-pipeline

Collect public youth opportunities for [YouthOpps](https://youthopps.org) using free GitHub Actions, one production workflow per source.

## Architecture

Migrated sources use the four-stage flow described in the [AI workspace](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter). Legacy sources retain their existing adapter.py entry point until their individual migration.

- Check public HTTP access.
- Read robots.txt and honor applicable explicit restrictions.
- Collect the full relevant inventory at the publisher's permitted pace. Prefer public APIs, RSS/Atom, XML and sitemaps, then public frontend data, then semantic HTML. Follow pagination and retain current opportunities.
- Format and atomically publish the source's data.json and metadata.json in the existing source folder.

Every publisher request uses the identifying YouthOppsBot user agent. Shared transport, robots, pacing and publication code may live in common/. Publisher-specific discovery, pagination and record mapping belong in the adapter's own folder.

```text
common/
adapters/
  <source-id>/
    main.py
    get_data.py
    publish.py
    README.md
.github/workflows/
  fetch-<source-id>.yml
```

Source test files and separate QA workflows are retired. The normal production Action is the execution evidence. Historical test commands and results in older source notes refer to past revisions only.

## Run and publish

Use the source's [GitHub Action](https://github.com/YouthOpps/data-pipeline/actions). Each source has its own daily schedule, scoped main-branch change trigger and manual dispatch. The workflow supplies the existing data-source GitHub App credentials. Do not execute live source collection locally or create separate testing branches or workflows.

Production writes only the source's data.json and metadata.json in one Git commit. Pass `date_zone` on every attempt to `common.data_source.commit`. Use the publisher's timezone, a function returning the timezone for each record, or `data_source.LATEST_DAY` (UTC−12) when the timezone is unknown. Callers that omit it retain the legacy publication path during migration.

Submit verified, formatted records by stable ID. A complete refresh reports `success`. For incomplete coverage, pass `partial=True` with the verified subset, even if empty, and the attempt's failure details and publisher timing. Metadata sets `partial` only when an incomplete scan submits verified rows, including closures. It records the final count, `status: fail` and the reported failure state, including blocked or quota outcomes. The last full success and check times come from the previous snapshot. A first partial publication requires eligible records and has null success and check times. A metadata-only failure with a date zone also cleans the snapshot.

Both paths preserve original creation and first-seen timestamps. Verified extensions and reopenings take precedence. Incomplete scans retain unseen valid rows. A complete inventory replaces the previous listing, including when empty. Submit confirmed closures as `closed` or `expired`. Remove elapsed deadlines immediately, including older stored expiries. Date-only deadlines include the full local day. Timed deadlines expire at the stated instant. Unknown deadlines remain eligible.

Exclude new IDs due today or in the next three calendar days. Existing IDs stay eligible until expiry. Historical IDs supplied through `retention_history` count as known when verified again. Identity references such as `pending_expiry` never add rows on their own. `data_source.near_deadline(row, now, date_zone)` checks that window and earlier dates using the stated offset for timed deadlines. Include existing near-due records in the submitted inventory. Stop paging only when the publisher guarantees the remaining deadline order and missing-date placement and no renewal can be missed.

## Contribute

Use the [AI workspace](https://github.com/YouthOpps/ai-workspace) and its adapter rules. Open an issue-linked pull request in this repository. Independent review precedes the maintainer's release decision; verify the normal production Action and the resulting source data after release. Each source is migrated and checked individually.

## License

Original adapter implementations, workflow configuration and documentation are licensed under Apache-2.0. Retrieved opportunity data and publisher content are not relicensed. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
