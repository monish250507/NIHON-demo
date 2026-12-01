// Prints the phone-side similarity scores for a fixed list of pairs (compare with tools/parity_check.py).
import { similarity, norm } from '../frontend/src/lib/engine.js'
const pairs = [['こんにちは','こんにちわ'],['ありがとう','ありがと'],['konnichiwa','konichiwa'],['おはよう','おはようございます'],['すみません','すいません'],['さようなら','さよなら'],['タベル','たべる'],['','はい'],['はい','はい'],['arigatou','arigato'],['よぎなくされる','よぎなくされた'],['けんちょ','けんしょ']]
for (const [a,b] of pairs) console.log(similarity(norm(a), norm(b)).toFixed(4))
