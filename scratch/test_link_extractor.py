import requests
import re

url = "https://shillerdata.com/"
resp = requests.get(url, timeout=30)
html = resp.text

match = re.search(r'href="([^"]*?ie_data\.xls[^"]*)"', html)
if match:
    href = match.group(1)
    if href.startswith("//"):
        href = "https:" + href
    print("Found download link:", href)
else:
    print("No download link found!")
