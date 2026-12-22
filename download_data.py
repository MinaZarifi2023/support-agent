"""Download the retail shop database from the tau-bench project."""
import urllib.request

URL = "https://raw.githubusercontent.com/sierra-research/tau2-bench/main/data/tau2/domains/retail/db.json"
urllib.request.urlretrieve(URL, "data/db.json")
print("Saved data/db.json")
