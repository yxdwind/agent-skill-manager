# one-off: update two test assertions to the new message wording
from pathlib import Path

p = Path('tests/test_upgrade.py')
t = p.open('r', encoding='utf-8', newline='').read()
old1 = 'assert "close other askill processes" in out'
old2 = 'assert "askill doctor" in out'
assert t.count(old1) == 1, old1
assert t.count(old2) == 1, old2
t = t.replace(old1, 'assert "close other running processes" in out')
t = t.replace(old2, 'assert "skillshuttle doctor" in out')
p.open('w', encoding='utf-8', newline='').write(t)
print('assertions updated')
