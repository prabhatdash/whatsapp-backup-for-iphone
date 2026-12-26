"""Opens the interface with a pretend iPhone, to look at it. Prints the address."""
import json, os, shutil, sys, time
import test_app as t
b = t.Base("setUp"); b.setUp()
b.env(sleep=float(os.environ.get("SLOW", 6)), **json.loads(os.environ.get("PHONE", "{}")))
if os.environ.get("SEED"):
    b.env(); b.backup(); time.sleep(1.1); b.phone(messages=9); b.backup()
    b.env(sleep=6); t.server.settings(folder=str(b.hdd))
app, url = t.server.serve()
print(url, flush=True)
time.sleep(1500)
