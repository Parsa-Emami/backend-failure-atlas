# Launch and community

## Public introduction (adaptable copy; see launch record below)

> I’m building **Backend Failure Atlas**: small, reproducible backend failures with the same regression assertion on both the broken and fixed versions.
>
> Start with a duplicate payment: lose the response, retry the request, and watch the ledger go from three effects to one. Then inspect the test and the JSON evidence. It’s a local fixture, not a live payment experiment.
>
> Repo: https://github.com/Parsa-Emami/backend-failure-atlas
>
> If it’s useful, star it to find it later. Fork it if you want to adapt a recipe. If you want to contribute, run one case from a clean checkout and tell me which step was unclear, or send a small test or docs PR.

## Founding tester invitation (draft)

> اگر دوست داشتی یک Case را بدون راهنمایی من از روی README اجرا کن. خروجی broken و fixed، سیستم‌عامل، زمان تقریبی تا اولین خروجی و هر مرحلهٔ گیج‌کننده از استار مهم‌ترند. اگر خواستی تست یا توضیحی اضافه کنی، فورک و PR عالیه؛ هیچ الزامی برای استار نیست.

## Distribution sequence

- Start with one case and one observable result. Link to the exact recipe rather than posting identical promos everywhere.
- For LinkedIn explain the architectural tradeoff; for X/Bluesky show the before/after result; for DEV/Hashnode show the deterministic schedule. For a video/carousel use setup → invariant → broken observation → fix → same check → limits.
- Read each community's rules; post only where project showcases are allowed, and never coordinate votes or ask for engagement unrelated to utility.
- Review weekly: clean-checkout success, reproduction time, meaningful bug reports, independent PRs, and real recipe reuse. Use stars as discovery signal, not proof of adoption. Publish tester attribution only with consent.

## Launch record and next actions

- The [launch announcement](https://github.com/Parsa-Emami/backend-failure-atlas/discussions/9) is the public starting point. Send readers to the exact demo case and the [clean-checkout starter issue](https://github.com/Parsa-Emami/backend-failure-atlas/issues/7).
- After the first week, review concrete reproduction reports and docs PRs. Reply to real feedback and update onboarding when it changes reproducibility. Do not treat a star or fork as a successful case run.
- When a team asks how to help, use the [support brief](SUPPORT.md) to propose a focused contribution: runner credits, engine review, accessibility review, or maintenance. Do not promise access, payments, promotion, or roadmap changes before agreement.
