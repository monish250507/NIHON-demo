"""Prints the server-side similarity scores for the same pairs as parity_check.mjs."""
import difflib, sys
sys.path.insert(0, "backend")
from app.services.lesson import norm
pairs = [('こんにちは','こんにちわ'),('ありがとう','ありがと'),('konnichiwa','konichiwa'),('おはよう','おはようございます'),('すみません','すいません'),('さようなら','さよなら'),('タベル','たべる'),('','はい'),('はい','はい'),('arigatou','arigato'),('よぎなくされる','よぎなくされた'),('けんちょ','けんしょ')]
sys.stdout.reconfigure(encoding="utf-8")
for a, b in pairs:
    print("%.4f" % difflib.SequenceMatcher(None, norm(a), norm(b)).ratio())
