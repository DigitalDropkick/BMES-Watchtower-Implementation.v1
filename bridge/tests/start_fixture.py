"""Disposable backend for JS/HTTP integration tests. Never production data."""
import json
import sqlite3
import sys
import threading
from test_bridge import BridgeTests
from controls_bridge import serve

fixture = BridgeTests(methodName='test_real_legacy_begin_setup_is_atomic_and_scoped')
fixture.setUp()
if '--browser' in sys.argv:
    with sqlite3.connect(fixture.db) as db:
        db.execute("UPDATE blue_telegram_users SET role='viewer' WHERE user_id='101'")
        db.execute("UPDATE blue_telegram_users SET role='station' WHERE user_id='102'")
server = serve(fixture.bridge, port=0)
thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
print(json.dumps({'port': server.server_port}), flush=True)
try:
    for line in sys.stdin:
        if line.strip() == 'stop': break
finally:
    server.shutdown(); server.server_close(); thread.join(); fixture.tearDown()
