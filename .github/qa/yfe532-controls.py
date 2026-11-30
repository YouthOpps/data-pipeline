import ast
import hashlib
import importlib.util
import pathlib
import subprocess
import sys

path = pathlib.Path('adapters/youth-for-europe/adapter.py')
spec = importlib.util.spec_from_file_location('yfe', path)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
# Cached policy inputs exercise the actual parser without publisher access.
url = 'https://youthforeurope.eu/explore/'
policy = 'https://youthforeurope.eu/robots.txt'
cases = [
 ('<html><title>Database Error</title><body>private@example.com token=SECRET</body></html>', 'database_error'),
 ('<title>Service Unavailable</title>', 'service_unavailable'),
 ('<title>500 Internal Server Error</title>', 'server_error'),
 ('<title>Just a moment...</title>', 'challenge_title'),
 ('<title>403 Forbidden</title>', 'access_denied_title'),
 ('<title>private@example.com token=SECRET</title>', 'unrecognized'),
 ('<title>Database Error</title><title>Private</title>', 'unrecognized'),
 ('<html><body>Database Error</body></html>', 'unrecognized'),
 ('<div>' * 1500 + '<title>Database Error</title>' + '</div>' * 1500, 'unrecognized'),
]
for body, label in cases:
 a._ROBOTS_CACHE[policy] = body
 try: a.check_robots(url)
 except a.AdapterError as error:
  msg = str(error)
  assert error.stage == 'access' and f'title_label={label}' in msg, msg
  assert 'SECRET' not in msg and 'private@example.com' not in msg
  assert hashlib.sha256(body.encode()).hexdigest() in msg
  assert len(msg) < 500
 else: raise AssertionError('Malformed policy accepted')
for body in ['', '# comment', 'Sitemap: https://youthforeurope.eu/map.xml', 'User-agent: *\nAllow: /']:
 a._ROBOTS_CACHE[policy] = body
 a.check_robots(url)
a._ROBOTS_CACHE[policy] = 'User-agent: *\nDisallow: /'
try: a.check_robots(url)
except a.AdapterError: pass
else: raise AssertionError('Disallow lost')
base = subprocess.check_output(['git','show','44262b9f104c53c3dfb63d0b7849d213fdb6a5d5:adapters/youth-for-europe/adapter.py'],text=True)
old,new=ast.parse(base),ast.parse(path.read_text())
for tree in [old,new]:
 tree.body=[node for node in tree.body if not isinstance(node,ast.FunctionDef) or node.name != 'check_robots']
assert ast.dump(old)==ast.dump(new), 'Behavior changed outside policy parser'
print('14 actual policy controls and protected AST passed; no publisher requests')
