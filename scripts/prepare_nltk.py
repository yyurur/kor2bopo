"""Fetch the pinned NLTK CMU dictionary for an offline function runtime."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

URL = "https://raw.githubusercontent.com/nltk/nltk_data/5f09e470fe339e1a119dd174ca284129a3c7a5bb/packages/corpora/cmudict.zip"
SHA256 = "d07cca47fd72ad32ea9d8ad1219f85301eeaf4568f8b6b73747506a71fb5afd6"
destination = Path("nltk_data/corpora/cmudict.zip")
with urlopen(URL, timeout=30) as response:
    data = response.read(1_000_000)
if hashlib.sha256(data).hexdigest() != SHA256:
    raise RuntimeError("CMU dictionary checksum mismatch")
destination.parent.mkdir(parents=True, exist_ok=True)
destination.write_bytes(data)
print("Prepared verified NLTK CMU dictionary")
