import requests
import re

url = "https://shillerdata.com/"
resp = requests.get(url, timeout=30)
html = resp.text

# Save HTML to a local file to inspect
with open("N:/AI Agent/App/keep_buying/scratch/shillerdata.html", "w", encoding="utf-8") as f:
    f.write(html)

print("HTML saved to scratch/shillerdata.html")

# Let's search for any link with "ie_data.xls"
# GoDaddy usually stores links in window.__INITIAL_STATE__ or json blobs inside script tags, or as direct hrefs.
# Let's check for any download/img1.wsimg.com url.
wsimg_links = re.findall(r'https://img1\.wsimg\.com/[^\s"\'<>]+ie_data\.xls[^\s"\'<>]*', html)
print("wsimg_links:", wsimg_links)

# Let's search for "ie_data.xls" inside the html text
for m in re.finditer(r'ie_data\.xls', html):
    start = max(0, m.start() - 150)
    end = min(len(html), m.end() + 150)
    print("MATCH CONTEXT:")
    print(html[start:end].replace("\n", " "))
