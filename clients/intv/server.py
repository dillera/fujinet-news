"""Make lit_base for news.bas: server.py SERVER.H > server.bas"""
import re
import sys

with open(sys.argv[1]) as file:
    host, path = re.findall(r'#define SERVER_(?:HOST|PATH) +"(.*)"', file.read())
url = f"N:HTTPS://{host}{path}?t=lf&ps=20x8"
print(f"    ' Made by server.py: {url}\nlit_base:")
codes = [*map(ord, url), 0]
for at in range(0, len(codes), 14):
    print("    DATA " + ",".join(map(str, codes[at:at + 14])))
