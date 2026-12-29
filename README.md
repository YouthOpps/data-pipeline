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

Production updates only the source's own data.json and metadata.json together in one Git commit. Preserve the last successful data on error. Migrated adapters also report state as success, failed or blocked, maintaining the compatible status field. A blocked or failed collection is never reported as successful. A complete valid collection can publish an empty list when no opportunities remain.

Each source adopts retention by passing `date_zone` to the shared writer. During migration, callers that omit it keep their existing publication behavior. Use the publisher's timezone for date-only deadlines, a function returning the timezone for each record on mixed sources, or `data_source.LATEST_DAY` (UTC−12) when the zone is unknown.

On successful refreshes, the source's Action keeps previously published calls as `expired` for six calendar months after the application deadline. Date-only deadlines include the full closing day. A confirmed early closure keeps the original deadline. The next successful refresh after the retention window removes the record. Current records take precedence by ID, including extensions and reopened calls. Undated withdrawals and unseen expired calls are excluded. The metadata count includes retained history.

## Contribute

Use the [AI workspace](https://github.com/YouthOpps/ai-workspace) and its adapter rules. Open an issue-linked pull request in this repository. Independent review precedes the maintainer's release decision; verify the normal production Action and the resulting source data after release. Each source is migrated and checked individually.

## License

Original adapter implementations, workflow configuration and documentation are licensed under Apache-2.0. Retrieved opportunity data and publisher content are not relicensed. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
