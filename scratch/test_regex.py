import requests
import re

url = "https://shillerdata.com/"
try:
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    html = resp.text
    # Find all matches
    matches = re.findall(r'https://[^\s\"\'\>]+?ie_data\.xls[^\s\"\'\>]*', html)
    print("Matches found:", matches)
    if matches:
        print("Latest URL:", matches[0])
    else:
        print("No matches found!")
except Exception as e:
    print("Error:", e)
