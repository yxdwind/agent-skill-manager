# one-off: repo-wide rebrand sweep (v0.32.0 rename to skillshuttle)
# - URL form: yxdwind/agent-skill-manager -> yxdwind/skillshuttle (live files only)
# - cn-skill-sync -> skillshuttle: full-name set + pip-command-form set
# - bare product name in marketing drafts: agent-skill-manager -> skillshuttle
# Historical docs (market-analysis, optimization-report, upstream PR draft)
# and metrics.md cn-mentions are deliberately untouched.
from pathlib import Path

URL_OLD = 'yxdwind/agent-skill-manager'
URL_NEW = 'yxdwind/skillshuttle'

URL_FILES = [
    '.github/ISSUE_TEMPLATE/config.yml', 'CONTRIBUTING.md',
    'README.en.md', 'README.md', 'SKILL.md', 'add-contributor.py',
    'docs/metrics.md', 'docs/product-paths.md',
    'docs/promotion/oschina-article.md', 'docs/promotion/zai-community-post.md',
    'docs/promotion/pypi-guide.md', 'docs/promotion/zhihu-answers.md',
    'docs/promotion/README.md',
    'docs/vibe-work-article.md', 'docs/vibe-work-submission.md',
    'marketing/01-launch-juejin.md', 'marketing/02-launch-zhihu.md',
    'marketing/03-launch-jike.md', 'marketing/04-inventory-paths.md',
    'marketing/06-competitive-teardown-juejin.md',
    'marketing/07-competitive-shard-jike.md',
    'marketing/08-residency-juejin.md', 'marketing/09-residency-shard-jike.md',
    'marketing/release-notes-github.md', 'marketing/community-drafts.md',
    'marketing/skills-repo/README.md',
    'marketing/skills-staging/askill-ops/SKILL.md',
    'marketing/templates/new-product-adapted.md',
    'package.json', 'scripts/backfill_releases.py',
    'scripts/make_social_preview.py',
    'src/services/registry.py', 'src/services/sync/audit_report.py',
    'src/services/sync/engine.py', 'src/services/welcome.py',
    'tests/test_core.py', 'tests/test_welcome.py',
]

# full-name replace: every cn-skill-sync mention becomes skillshuttle
FULL_FILES = [
    'SKILL.md', 'docs/product-paths.md', 'docs/examples/skill-gate.yml',
    'docs/promotion/pypi-guide.md', 'docs/promotion/zhihu-answers.md',
    'setup.py',
]

# only install-command forms (drafts keep narrative cn-skill-sync mentions
# for the manual polish pass right after this script)
CMD_FILES = [
    'README.md', 'README.en.md',
    'docs/promotion/README.md', 'docs/promotion/oschina-article.md',
    'docs/promotion/zai-community-post.md',
    'marketing/01-launch-juejin.md', 'marketing/02-launch-zhihu.md',
    'marketing/03-launch-jike.md', 'marketing/04-inventory-paths.md',
    'marketing/06-competitive-teardown-juejin.md',
    'marketing/07-competitive-shard-jike.md',
    'marketing/08-residency-juejin.md', 'marketing/09-residency-shard-jike.md',
    'marketing/release-notes-github.md', 'marketing/community-drafts.md',
    'marketing/skills-repo/README.md',
    'marketing/skills-staging/askill-ops/SKILL.md',
    'marketing/templates/new-product-adapted.md',
]

# bare product name (not the yxdwind/ URL form) in unpublished drafts
BARE_FILES = [
    'marketing/02-launch-zhihu.md', 'marketing/03-launch-jike.md',
    'marketing/04-inventory-paths.md', 'marketing/community-drafts.md',
]


def read(p: Path) -> str:
    return p.open('r', encoding='utf-8', newline='').read()


def write(p: Path, t: str) -> None:
    p.open('w', encoding='utf-8', newline='').write(t)


total_url = 0
for name in URL_FILES:
    p = Path(name)
    t = read(p)
    n = t.count(URL_OLD)
    if n:
        write(p, t.replace(URL_OLD, URL_NEW))
    total_url += n
    print(f'url  {name}: {n}')

for name in FULL_FILES:
    p = Path(name)
    t = read(p)
    n = t.count('cn-skill-sync')
    if n:
        write(p, t.replace('cn-skill-sync', 'skillshuttle'))
    print(f'full {name}: {n}')

for name in CMD_FILES:
    p = Path(name)
    t = read(p)
    n = t.count('pip install cn-skill-sync')
    t2 = t.replace('pip install cn-skill-sync', 'pip install skillshuttle')
    n += t2.count('pipx install cn-skill-sync')
    t2 = t2.replace('pipx install cn-skill-sync', 'pipx install skillshuttle')
    n += t2.count('uv tool install cn-skill-sync')
    t2 = t2.replace('uv tool install cn-skill-sync', 'uv tool install skillshuttle')
    n += t2.count('uv tool upgrade cn-skill-sync')
    t2 = t2.replace('uv tool upgrade cn-skill-sync', 'uv tool upgrade skillshuttle')
    if n:
        write(p, t2)
    print(f'cmd  {name}: {n}')

for name in BARE_FILES:
    p = Path(name)
    t = read(p)
    n = t.count('agent-skill-manager')  # yxdwind/ form already replaced above
    if n:
        write(p, t.replace('agent-skill-manager', 'skillshuttle'))
    print(f'bare {name}: {n}')

print(f'TOTAL url replacements: {total_url}')
