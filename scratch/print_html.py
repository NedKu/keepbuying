import requests

url = "https://shillerdata.com/"
resp = requests.get(url, timeout=30)
print(resp.text[:2000])
# Search for ie_data
for line in resp.text.split("\n"):
    if "ie_data" in line:
        print(line)
