# 23. Wagtail 8.1 Upgrade

Date: 2026-12-23

## Status

Drafting

## Context

WAG-1399 moves the site from Wagtail 7.4.x to 8.1.x. This record lists what the upgrade broke, how each break was fixed, and what to recheck next time. It follows the process in [ADR 9](0009-wagtail-upgrades.md).

Wagtail 8.1 supports Django 5.2 and Python 3.11 or later, so we stay on Django 5.2 and Python 3.12.

## Decision

Upgrade to `wagtail>=8.1.1,<8.2`. 8.1.1 is the minimum because it includes security fixes.

### What broke, and the fix

| What broke | Cause | Fix |
| --- | --- | --- |
| SVG and PDF choosers in `home/views.py` | The chooser viewsets need an explicit model | Pass `model=get_document_model_string()` |
| Link checker delete page | `wagtailadmin/pages/_editor_js.html` was removed in 8.0 | Use `{% hook_output 'insert_editor_js' %}`, with a regression test |
| Cypress specs `admin_page_validation` and `admin_scheduled_publishing_validation` | `/admin/api/main/pages/` was removed in 8.1 | Use `/admin/api/explorer/<id>/`, through the `getAdminChildPages` command |

`admin_page_validation` used to fall back to scraping the page list if the API failed. It could then pass after checking only the top-level listing, so the fallback was removed. The spec now fails if the API is unavailable.

These two specs are not part of the default Cypress run or CI. Run them with `make test-e2e args="include-admin"`. The updated specs do not work against an environment that is still on Wagtail 7.4.

### Dependencies

| Package | Result |
| --- | --- |
| draftjs-exporter | Upgraded from 5.x to 7.3.1 |
| wagtail-external-links-report | 0.2.0 works unchanged |
| wagtail-transfer (our fork) | Pinned commit works unchanged |
| wagtail-forms, django-modelcluster, django-treebeard, django-permissionedforms | No change needed for 8.1 |

## Consequences

- One new Wagtail migration, `wagtailcore.0098_apitoken`. None of our own models need a migration.
- WebP and AVIF uploads are no longer converted to PNG when resized, unless a template asks for a format. To restore the old behavior, set `WAGTAILIMAGES_FORMAT_CONVERSIONS`.
- Automatic redirects are now created only when a live page is moved or renamed, not a draft. To restore the old behavior, set `WAGTAILREDIRECTS_AUTO_CREATE = "always"`.
- Promoted search results still have no supported way to reject duplicate pages, so that part of WAG-1474 stays open.

### Checks for the next upgrade

- The templates listed in [ADR 21](0021-templates-to-be-tested-on-upgrade.md). None of their Wagtail originals changed between 7.4.4 and 8.1.1.
- `/admin/api/explorer/`, which is an internal Wagtail API and can change without notice.
- The Cypress admin specs. Neither pytest nor the default Cypress run caught the API removal.
