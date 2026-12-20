"""Launch twice and verify that both dashboards remain usable."""
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from urllib.request import Request, urlopen

with ExitStack() as stack:
    urls = []
    for _ in range(2):
        proc = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve().parents[1]/"studio.py"), "--quiet"],
            stdout=subprocess.PIPE, text=True)
        stack.callback(proc.wait, timeout=5)
        stack.callback(proc.terminate)
        url = next(line.split()[1] for line in proc.stdout if line.startswith("Open "))
        urls.append(url)
    assert urls[0] != urls[1]
    for url in urls:
        print(url)
        with urlopen(url, timeout=5) as page:
            assert b'AI Cartoon Studio' in page.read()
        req = Request(url+"/auto", b'{"topic":"I ran across the street."}', {"Origin":url})
        with urlopen(req, timeout=5) as result:
            assert b'"shots"' in result.read()
