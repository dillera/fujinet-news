"""Make lit_base for news.bas: server.py SERVER.H VERSION.H > server.bas"""
import re
import sys

text = "".join(open(path).read() for path in sys.argv[1:])
host, path, version = (re.search(rf'#define {name} +"(.*)"', text)[1]
                       for name in ("SERVER_HOST", "SERVER_PATH", "VERSION"))
url = f"N:HTTPS://{host}{path}?m=intv-{version}&t=lf&ps=20x8"
print(f"    ' Made by server.py: {url}\nlit_base:")
codes = [*map(ord, url), 0]
for at in range(0, len(codes), 14):
    print("    DATA " + ",".join(map(str, codes[at:at + 14])))
