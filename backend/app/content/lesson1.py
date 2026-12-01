"""Lesson 1 for every JLPT level, built from small hand-written specs.

Romaji is written by hand here (never taken from an LLM). N4 to N1 are flagged beta until a
Japanese speaker has reviewed them (reviewed=False). The builder turns a spec into the 10
exercise types; correct answers stay on the server (see `answer_key`).
"""
from __future__ import annotations

import random
from functools import lru_cache
from typing import Any, Dict, List, Tuple

LEVELS = ["N5", "N4", "N3", "N2", "N1"]


def V(jp, kana, romaji, en, note=""):
    return dict(jp=jp, kana=kana, romaji=romaji, en=en, note=note)


SPECS: Dict[str, Dict[str, Any]] = {
    "N5": dict(
        title="Hello and Basics",
        theme="Greetings and your first sentence",
        reviewed=True,
        show_romaji=True,
        vocab=[
            V("こんにちは", "こんにちは", "konnichiwa", "Hello; good afternoon", "The は at the end is read 'wa' here."),
            V("おはよう", "おはよう", "ohayō", "Good morning (casual)", "Add ございます to make it polite."),
            V("ありがとう", "ありがとう", "arigatō", "Thank you", "Hold the final 'o' a little longer."),
            V("はい", "はい", "hai", "Yes", "Rhymes with 'high'."),
            V("いいえ", "いいえ", "iie", "No", "Say it as three beats: ee-ee-eh."),
            V("すみません", "すみません", "sumimasen", "Excuse me; I'm sorry", "Use it to get attention or to apologise."),
            V("さようなら", "さようなら", "sayōnara", "Goodbye", "A fairly final goodbye."),
        ],
        fill=[
            dict(s="わたし ___ がくせい です。", gloss="I am a student.", opts=["は", "が", "を", "の"], ans="は",
                 why="は marks the topic. As a particle it is read 'wa', not 'ha'."),
            dict(s="わたし は すし ___ たべます。", gloss="I eat sushi.", opts=["を", "は", "の", "に"], ans="を",
                 why="を marks the object of the verb. It is read 'o'."),
        ],
        bank=dict(en="I am a student.", tokens=["わたし", "は", "がくせい", "です", "か"], ans=["わたし", "は", "がくせい", "です"],
                  why="Topic + は + noun + です. か would turn it into a question."),
        reading=[
            dict(v=0, wrong=["konichiwa", "konnichiha", "konnichiwaa"], why="Two n's (ん + に), and the particle は is read 'wa'."),
            dict(v=2, wrong=["arigato", "aligatō", "arigatā"], why="The final う lengthens the o: arigatō."),
        ],
        dialogue=dict(
            lines=[("A", "ありがとう ございます。", "Thank you very much.")],
            blank_speaker="B",
            opts=["どういたしまして", "おはよう", "はい", "さようなら"], ans="どういたしまして",
            why="どういたしまして means 'you're welcome'.",
            hints={"どういたしまして": "dō itashimashite", "おはよう": "ohayō", "はい": "hai", "さようなら": "sayōnara"},
        ),
        hear=1, speak=[0, 2, 6],
    ),
    "N4": dict(
        title="Daily Life: the て-form",
        theme="Verbs in the て-form: ください and ています",
        reviewed=False,
        show_romaji=True,
        vocab=[
            V("食べる", "たべる", "taberu", "to eat", "て-form: 食べて (tabete)"),
            V("飲む", "のむ", "nomu", "to drink", "て-form: 飲んで (nonde)"),
            V("行く", "いく", "iku", "to go", "て-form: 行って (itte), an exception"),
            V("見る", "みる", "miru", "to see; to watch", "て-form: 見て (mite)"),
            V("書く", "かく", "kaku", "to write", "て-form: 書いて (kaite)"),
            V("話す", "はなす", "hanasu", "to speak", "て-form: 話して (hanashite)"),
        ],
        fill=[
            dict(s="水を ___ ください。", gloss="Please drink water.", opts=["飲んで", "飲む", "飲み", "飲んだ"], ans="飲んで",
                 why="ください follows the て-form: 飲んでください."),
            dict(s="友だちと 日本語を ___ います。", gloss="I am speaking Japanese with a friend.", opts=["話して", "話す", "話さ", "話した"], ans="話して",
                 why="て-form + います shows an action in progress."),
        ],
        bank=dict(en="Please eat.", tokens=["食べて", "ください", "ます", "を"], ans=["食べて", "ください"],
                  why="て-form + ください = please do it."),
        reading=[
            dict(v=4, wrong=["kagu", "gaku", "kakku"], why="書く is かく: ka-ku."),
            dict(v=5, wrong=["hanashu", "hanasuu", "hanasi"], why="The ending す is su."),
        ],
        dialogue=dict(
            lines=[("A", "今、何を して いますか。", "What are you doing now?")],
            blank_speaker="B",
            opts=["テレビを 見て います。", "テレビを 見る います。", "テレビを 見た います。", "テレビを 見ない います。"],
            ans="テレビを 見て います。", why="Action in progress = て-form + います.", hints={},
        ),
        hear=1, speak=[0, 2, 5],
    ),
    "N3": dict(
        title="Everyday Reasoning",
        theme="Decisions and habits: ようにする, ことにする",
        reviewed=False,
        show_romaji=False,
        vocab=[
            V("予定", "よてい", "yotei", "plan; schedule"),
            V("準備", "じゅんび", "junbi", "preparation"),
            V("経験", "けいけん", "keiken", "experience"),
            V("習慣", "しゅうかん", "shūkan", "habit"),
            V("続ける", "つづける", "tsuzukeru", "to continue"),
            V("決める", "きめる", "kimeru", "to decide"),
        ],
        fill=[
            dict(s="毎日 運動する ___ しています。", gloss="I make a point of exercising every day.", opts=["ように", "ことに", "そうに", "ばかりに"], ans="ように",
                 why="～ようにしている = make an effort to / try to keep doing."),
            dict(s="来月から 引っ越す ___ しました。", gloss="I decided to move from next month.", opts=["ことに", "ように", "そうに", "ばかりに"], ans="ことに",
                 why="～ことにする = decide to (your own decision)."),
        ],
        bank=dict(en="I decided to study every day.", tokens=["毎日", "勉強する", "ことに", "しました", "ように", "が"],
                  ans=["毎日", "勉強する", "ことに", "しました"], why="Verb (dictionary form) + ことにしました = I decided to."),
        reading=[
            dict(v=3, wrong=["shukan", "shūgan", "shūkkan"], why="しゅう is a long sound: shū. 慣 is かん."),
            dict(v=1, wrong=["junpi", "jumbi", "zunbi"], why="じゅ = ju, and ん before び is written n: junbi."),
        ],
        dialogue=dict(
            lines=[("A", "来月から ジムに 通う ことに しました。", "I decided to start going to the gym next month.")],
            blank_speaker="B",
            opts=["いいですね。頑張ってください。", "どういたしまして。", "さようなら。", "はじめまして。"],
            ans="いいですね。頑張ってください。", why="A natural, encouraging reply to someone's decision.", hints={},
        ),
        hear=4, speak=[0, 3, 5],
    ),
    "N2": dict(
        title="Work and Society",
        theme="Formal expressions: に関して, をめぐって",
        reviewed=False,
        show_romaji=False,
        vocab=[
            V("取引", "とりひき", "torihiki", "transaction; dealings"),
            V("提案", "ていあん", "teian", "proposal"),
            V("対応", "たいおう", "taiō", "handling; response"),
            V("契約", "けいやく", "keiyaku", "contract"),
            V("検討", "けんとう", "kentō", "consideration; examination"),
            V("業績", "ぎょうせき", "gyōseki", "business results; performance"),
        ],
        fill=[
            dict(s="新しい 契約 ___ 関して、説明します。", gloss="I will explain regarding the new contract.", opts=["に", "を", "が", "で"], ans="に",
                 why="～に関して = regarding / concerning."),
            dict(s="賃上げ ___ めぐって、意見が 分かれた。", gloss="Opinions split over the wage increase.", opts=["を", "に", "が", "で"], ans="を",
                 why="～をめぐって = over / surrounding a point of debate."),
        ],
        bank=dict(en="We will consider the proposal.", tokens=["提案", "に関して", "検討します", "を", "が"],
                  ans=["提案", "に関して", "検討します"], why="Noun + に関して + verb = regarding the noun."),
        reading=[
            dict(v=5, wrong=["gyoseki", "gyōzeki", "giyōseki"], why="ぎょう is a long sound: gyō. 績 is せき."),
            dict(v=4, wrong=["kento", "kendō", "kenntō"], why="とう is a long sound: tō."),
        ],
        dialogue=dict(
            lines=[("A", "先方からの ご提案は いかがでしょうか。", "How is the proposal from the other party?")],
            blank_speaker="B",
            opts=["前向きに 検討いたします。", "どういたしまして。", "さようなら。", "知らないよ。"],
            ans="前向きに 検討いたします。", why="A polite, formal reply: 'We will consider it positively.'", hints={},
        ),
        hear=3, speak=[1, 4, 5],
    ),
    "N1": dict(
        title="Nuance and Register",
        theme="Refined expressions: ならでは, を余儀なくされる",
        reviewed=False,
        show_romaji=False,
        vocab=[
            V("配慮", "はいりょ", "hairyo", "consideration; thoughtfulness"),
            V("懸念", "けねん", "kenen", "concern; apprehension"),
            V("妥協", "だきょう", "dakyō", "compromise"),
            V("把握", "はあく", "haaku", "grasp; understanding"),
            V("顕著", "けんちょ", "kencho", "remarkable; conspicuous"),
            V("余儀なくされる", "よぎなくされる", "yoginaku sareru", "to be forced to"),
        ],
        fill=[
            dict(s="京都 ___ の 味わいが ある。", gloss="There is a flavour unique to Kyoto.", opts=["ならでは", "ばかりでは", "どころでは", "はおろか"], ans="ならでは",
                 why="～ならでは = unique to; only possible with (a note of praise)."),
            dict(s="悪天候により、開催の 延期を ___。", gloss="Bad weather forced the event to be postponed.", opts=["余儀なくされた", "余儀なくした", "余儀なかった", "余儀ない"], ans="余儀なくされた",
                 why="～を余儀なくされる = be forced into (passive form)."),
        ],
        bank=dict(en="We were forced to postpone the plan.", tokens=["計画", "の", "延期", "を", "余儀なくされた", "が"],
                  ans=["計画", "の", "延期", "を", "余儀なくされた"], why="Noun + を余儀なくされた = was forced to do it."),
        reading=[
            dict(v=3, wrong=["hakku", "hawaku", "hagaku"], why="はあく is two separate あ sounds: ha-a-ku."),
            dict(v=4, wrong=["kenchō", "kensho", "genchō"], why="ちょ is short here: kencho."),
        ],
        dialogue=dict(
            lines=[("A", "この件について、ご懸念は ございませんか。", "Do you have any concerns about this matter?")],
            blank_speaker="B",
            opts=["特に 懸念は ございません。", "どういたしまして。", "さようなら。", "おはよう。"],
            ans="特に 懸念は ございません。", why="A formal, polite way to say 'No particular concerns.'", hints={},
        ),
        hear=1, speak=[0, 2, 3],
    ),
}


# Pronunciation (romaji) shown under every Japanese answer option and word-bank tile.
# Written by hand, never by an LLM. Vocabulary words are added automatically from the specs.
OPTION_ROMAJI: Dict[str, str] = {
    # particles and fill-in options
    "は": "wa", "が": "ga", "を": "o", "の": "no", "に": "ni", "で": "de",
    "飲んで": "nonde", "飲む": "nomu", "飲み": "nomi", "飲んだ": "nonda",
    "話して": "hanashite", "話す": "hanasu", "話さ": "hanasa", "話した": "hanashita",
    "ように": "yō ni", "ことに": "koto ni", "そうに": "sō ni", "ばかりに": "bakari ni",
    "ならでは": "naradewa", "ばかりでは": "bakari dewa", "どころでは": "dokoro dewa", "はおろか": "wa oroka",
    "余儀なくされた": "yoginaku sareta", "余儀なくした": "yoginaku shita", "余儀なかった": "yoginaku katta", "余儀ない": "yoginai",
    # dialogue replies
    "どういたしまして": "dō itashimashite", "おはよう": "ohayō", "はい": "hai", "さようなら": "sayōnara",
    "テレビを 見て います。": "terebi o mite imasu.", "テレビを 見る います。": "terebi o miru imasu.",
    "テレビを 見た います。": "terebi o mita imasu.", "テレビを 見ない います。": "terebi o minai imasu.",
    "いいですね。頑張ってください。": "ii desu ne. ganbatte kudasai.", "どういたしまして。": "dō itashimashite.",
    "さようなら。": "sayōnara.", "はじめまして。": "hajimemashite.",
    "前向きに 検討いたします。": "maemuki ni kentō itashimasu.", "知らないよ。": "shiranai yo.",
    "特に 懸念は ございません。": "toku ni kenen wa gozaimasen.", "おはよう。": "ohayō.",
    # word-bank tiles
    "わたし": "watashi", "がくせい": "gakusei", "です": "desu", "か": "ka",
    "食べて": "tabete", "ください": "kudasai", "ます": "masu",
    "毎日": "mainichi", "勉強する": "benkyō suru", "しました": "shimashita",
    "提案": "teian", "に関して": "ni kanshite", "検討します": "kentō shimasu",
    "計画": "keikaku", "延期": "enki",
}


def _hints(level: str, items: List[str]) -> Dict[str, str]:
    vocab = {v["jp"]: v["romaji"] for v in SPECS[level]["vocab"]}
    out = {}
    for it in items:
        r = OPTION_ROMAJI.get(it) or vocab.get(it)
        if r:
            out[it] = r
    return out


# ---------------------------------------------------------------- helpers
def _rng(*parts: str) -> random.Random:
    return random.Random(":".join(parts))


def romaji_variants(romaji: str) -> List[str]:
    """Accept macron-less and doubled-vowel spellings: ohayō -> ohayo, ohayou, ohayoo."""
    base = romaji.replace(" ", "")
    outs = {base}
    pairs = {"ō": ["o", "ou", "oo"], "ū": ["u", "uu"], "ā": ["a", "aa"], "ī": ["i", "ii"], "ē": ["e", "ei", "ee"]}
    for ch, reps in pairs.items():
        if ch in base:
            for o in list(outs):
                for rp in reps:
                    outs.add(o.replace(ch, rp))
    return sorted(outs)


def _opts(rng: random.Random, correct: str, pool: List[str], n: int = 4) -> List[str]:
    others = [p for p in pool if p != correct]
    rng.shuffle(others)
    opts = [correct] + others[: n - 1]
    rng.shuffle(opts)
    return opts


def _v(spec: Dict[str, Any], i: int) -> Dict[str, str]:
    return spec["vocab"][i % len(spec["vocab"])]


# ---------------------------------------------------------------- builder
@lru_cache(maxsize=None)
def build(level: str) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Return (public exercises, answer key by exercise id)."""
    spec = SPECS[level]
    vocab = spec["vocab"]
    jps = [v["jp"] for v in vocab]
    ens = [v["en"] for v in vocab]
    pub: List[Dict[str, Any]] = []
    key: Dict[str, Dict[str, Any]] = {}

    def add(type_: str, public: Dict[str, Any], k: Dict[str, Any]):
        eid = f"{level.lower()}-{len(pub) + 1:02d}"
        pub.append({"id": eid, "type": type_, **public})
        key[eid] = {"type": type_, **k}

    def intro(i):
        v = _v(spec, i)
        add("intro", dict(jp=v["jp"], kana=v["kana"], romaji=v["romaji"], en=v["en"], note=v["note"]), {})

    def mc(i):
        v = _v(spec, i)
        eid = f"{level}:mc:{i}"
        add("mc", dict(prompt="What does this mean?", jp=v["jp"], kana=v["kana"], romaji=v["romaji"],
                       options=_opts(_rng(eid), v["en"], ens)),
            dict(answer=v["en"], why=f"{v['jp']} ({v['romaji']}) means “{v['en']}”."))

    def reverse(i):
        v = _v(spec, i)
        opts = _opts(_rng(level, "rev", str(i)), v["jp"], jps)
        add("mc", dict(prompt=f"How do you say “{v['en']}”?", options=opts, hints=_hints(level, opts)),
            dict(answer=v["jp"], why=f"“{v['en']}” is {v['jp']} ({v['romaji']})."))

    def listen(i):
        v = _v(spec, i)
        opts = _opts(_rng(level, "ls", str(i)), v["jp"], jps)
        add("listen", dict(prompt="Tap what you hear", say=v["kana"], options=opts, hints=_hints(level, opts)),
            dict(answer=v["jp"], why=f"You heard {v['jp']} ({v['romaji']}): {v['en']}."))

    def match():
        picks = vocab[:5]
        right = [p["en"] for p in picks]
        _rng(level, "match").shuffle(right)
        add("match", dict(prompt="Tap the matching pairs", left=[p["jp"] for p in picks], right=right),
            dict(pairs={p["jp"]: p["en"] for p in picks}, why="Great matching!"))

    def bank():
        b = spec["bank"]
        toks = list(b["tokens"])
        _rng(level, "bank").shuffle(toks)
        add("word_bank", dict(prompt="Translate this sentence", en=b["en"], tokens=toks, hints=_hints(level, toks)),
            dict(answer=" ".join(b["ans"]), why=b["why"]))

    def hear(i):
        v = _v(spec, i)
        acc = {v["jp"], v["kana"], *romaji_variants(v["romaji"])}
        add("type_hear", dict(prompt="Type what you hear (kana or romaji)", say=v["kana"]),
            dict(accept=sorted(acc), answer=v["kana"], why=f"It was {v['kana']} ({v['romaji']}): {v['en']}."))

    def speak(i):
        v = _v(spec, i)
        add("speak", dict(prompt="Say it out loud", jp=v["jp"], kana=v["kana"], romaji=v["romaji"], en=v["en"]),
            dict(targets=sorted({v["jp"], v["kana"], *romaji_variants(v["romaji"])}), answer=v["kana"],
                 why=f"Aim for {v['kana']} ({v['romaji']})."))

    def fill(j):
        f = spec["fill"][j % len(spec["fill"])]
        opts = _rng(level, "fill", str(j)).sample(f["opts"], len(f["opts"]))
        add("fill", dict(prompt="Fill in the blank", sentence=f["s"], gloss=f["gloss"], options=opts, hints=_hints(level, opts)),
            dict(answer=f["ans"], why=f["why"]))

    def reading(j):
        r = spec["reading"][j % len(spec["reading"])]
        v = vocab[r["v"]]
        opts = [v["romaji"]] + r["wrong"]
        _rng(level, "rd", str(j)).shuffle(opts)
        add("reading", dict(prompt="Pick the correct reading", jp=v["jp"], kana=v["kana"], options=opts),
            dict(answer=v["romaji"], why=r["why"]))

    def dialogue():
        d = spec["dialogue"]
        opts = list(d["opts"])
        _rng(level, "dlg").shuffle(opts)
        add("dialogue", dict(prompt="Choose the best reply",
                             lines=[dict(who=w, jp=jp, en=en) for (w, jp, en) in d["lines"]],
                             blank_speaker=d["blank_speaker"], options=opts, hints=_hints(level, opts)),
            dict(answer=d["ans"], why=d["why"]))

    # Order: teach, check, mix skills. 10 types, 18 steps.
    intro(0); mc(0); intro(1); listen(1); intro(2); mc(2); match(); reading(0); fill(0)
    bank(); hear(spec["hear"]); speak(spec["speak"][0]); intro(3); listen(3); reverse(3)
    fill(1); dialogue(); reading(1); speak(spec["speak"][1])
    return pub, key


def public_lesson(level: str) -> Dict[str, Any]:
    spec = SPECS[level]
    pub, _ = build(level)
    return dict(level=level, lesson=1, title=spec["title"], theme=spec["theme"], beta=not spec["reviewed"],
                show_romaji=spec["show_romaji"], exercises=pub)


def answer_key(level: str) -> Dict[str, Dict[str, Any]]:
    return build(level)[1]


def _audio_list(level: str, pub: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Every clip a lesson can play, so the phone can download them once and play offline."""
    clips = set()
    for v in SPECS[level]["vocab"]:
        clips.add((v["kana"], False))
    for e in pub:
        for k in ("kana", "say"):
            if e.get(k):
                clips.add((e[k], False))
        if e["type"] == "type_hear":
            clips.add((e["say"], True))  # the slow button
        if e["type"] == "match":
            for w in e["left"]:
                clips.add((w, False))
    return [{"text": t, "slow": s} for t, s in sorted(clips)]


@lru_cache(maxsize=None)
def offline_pack(level: str) -> Dict[str, Any]:
    """The whole lesson including answer keys, for offline play. Scores are re-checked by the server on sync."""
    import hashlib
    import json

    spec = SPECS[level]
    pub, key = build(level)
    body = dict(level=level, lesson=1, title=spec["title"], theme=spec["theme"], beta=not spec["reviewed"],
                show_romaji=spec["show_romaji"], exercises=pub, keys=key, vocab=spec["vocab"], audio=_audio_list(level, pub))
    body["version"] = hashlib.sha1(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:12]
    return body
