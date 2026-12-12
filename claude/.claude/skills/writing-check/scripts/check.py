#!/usr/bin/env python3
"""日本語の文書から、AI の書き癖として指摘されやすい箇所を数えて示す。

指摘は疑いで、直すかどうかは文脈で決める。終了コードは常に 0。
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

BENRI = [
    "支え", "つなぐ", "つなげ", "つなが", "届け", "となりで", "土台", "形にする", "形にし", "仕組み",
    "底上げ", "第一歩", "架け橋", "追い風", "起爆剤", "羅針盤", "屋台骨", "盤石",
]
ENSHUTSU = [
    "徹底的", "圧倒的", "劇的", "非常に", "極めて", "まさに", "本質的", "革新的", "包括的", "多角的",
    "画期的", "飛躍的", "シームレス", "例外なく", "一切", "他ならない", "不可欠", "鍵となる", "鍵を握る",
    "重要なのは", "と言えるでしょう", "ではないでしょうか", "過言ではな", "過言ではありません",
    "抜本的", "格段に", "著しく", "桁違い", "爆速", "革命的", "驚くべきことに",
]
MAEOKI = [
    "本資料では", "本記事では", "本稿では", "本ドキュメントでは", "本ページでは", "以下で詳しく", "見ていきましょう",
    "見ていきます", "まとめると", "要するに", "一般的に", "結論から言うと", "言うまでもなく", "ご存知の通り",
    "ご存じの通り", "以上のように", "以上を踏まえ", "このように、", "いかがでした", "大切なのは", "正直に言うと",
    "注目すべきは", "ご紹介します", "ここまで見てきました", "結局のところ", "総じて",
]
NAGORI = [
    "ご質問ありがとうございます", "ご希望があれば", "ご希望であれば", "必要であれば次に", "必要なら次に",
    "お気軽にお知らせ", "お気軽にお申し付け", "お役に立てれば", "お役に立てば", "参考になれば幸い",
]
JOUCHOU = [
    "することができ", "することが可能", "という形で", "という形に", "というような", "といった形",
    "を行う", "を行い", "を行っ", "を実施する", "を実施し", "していく必要があ", "と思われます", "と考えられます",
    "を図る", "を図り", "を図っ", "に資する", "が可能です",
    "という点で", "という観点", "することによって", "であることは間違いな", "を持つ存在",
]
HIYU = [
    "拾う", "拾い", "拾っ", "効く", "効い", "響く", "響い", "刺さる", "刺さっ", "潰す", "潰し", "吐く", "吐い",
    "投げる", "投げて", "宙に浮", "浮かび上が", "育ってい", "育てていく", "語ってい", "物語ってい", "入口", "受け口",
    "真実の源", "一級市民", "低くぶら下が", "重心を", "解像度", "腹落ち", "言語化", "深掘り", "紐づ", "紐付",
    "落とし込", "寄与", "担保", "醸成", "溶かし", "側に倒", "素通り", "落とし穴", "勝ち筋", "両輪", "浮き彫り",
    "手触り", "肌感", "温度感", "紐解", "潜む", "潜ん", "見立て", "多岐にわた", "欠かせない存在", "前提が崩れ",
    "真実源", "根因", "基準線", "関心ごと", "関心事",
]
KATAKANA_GO = ["シナジー", "ソリューション", "ケイパビリティ", "レバレッジ", "アライメント", "エコシステム", "パーパス"]
# 「比べ方」「並べ替え」のような語の一部を拾わないよう、後ろが助詞か句読点か行末のときだけ数える
RENYOU = re.compile(
    r"の(?:確かめ|知らせ|突き合わせ|取り込み直し|読み直し|書き直し|比べ|補い|整え|揃え|測り|減らし|増やし|削り)"
    r"(?=[はがをにもでと、。）)]|$)"
)
UCHIKESHI = ["ではなく", "ではありません。", "ではない。", "わけではな", "だけではな", "にとどまら", "に留まら"]

EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⬀-⯿]")
BOLD = re.compile(r"\*\*[^*\n]+\*\*")
BOLD_LABEL = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\*\*[^*\n]+\*\*\s*[:：]")
PLAIN_LABEL = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+[^\s:：。、]{2,12}[:：]\s*\S")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(.*)$")
PAUSE_COMMA = re.compile(r"(?:^|[。！？\n])\s*(?:(?:[-*+]|\d+[.)])\s+)?[^\s、。]{1,6}(?:は|も|には|では|とは|を)、")
PAREN = re.compile(r"[（(]([^（）()]{16,})[）)]")
SENT_END = re.compile(r"[^。！？\n]*[。！？]")
NUM = re.compile(r"\d[\d,.]*\s*(?:%|％|人|名|件|社|円|万|億|回|本|枚|週|日|月|年|時間|分|倍|割|点|ページ|p)?")
LATIN = re.compile(r"[A-Za-z][A-Za-z0-9_.+-]{2,}")
KATAKANA = re.compile(r"[ァ-ヴー]{4,}")
QUOTED = re.compile(r"「[^」]*」|『[^』]*』")
KANJI_HOJO = re.compile(
    r"[てで]下さい|出来(?:る|ます|ませ|な[いか]|た|て)|[てで]頂[くきけい]"
    r"|[るたいな]事(?=[がをはもにで、。]|です|だ)|[るたの]為(?=[にの、。]|です|だ)"
)
KARIOKI = re.compile(r"〇〇|○○|××|XXX|xxx|TBD|【[^】]*(?:要確認|未記入|ここに)[^】]*】|\[TODO\]")
KOUKA = re.compile(
    r"(?:向上|改善|短縮|削減|軽減|高速化|効率化|最適化)(?:しました|します|しています|されました|されます|できます|できました|した。|する。)"
    r"|大幅に|大きく(?:向上|改善|短縮|削減|軽減)"
)
KOUKA_NOZOKU = re.compile(r"\d|[〇一二三四五六七八九十百千万]+[%％倍割件秒分]|見込み|予定|かもしれ|だろう|でしょう|はず|[？?]$")
KAZU_YOKOKU = re.compile(r"[はが]\s*[2-9２-９二三四五六七八九]\s*(?:つ|点)(?:あります|です|ある|だ|。)")
NIJUU_HITEI = re.compile(r"ないわけではな|ないとは言え|ないとはいえ|なくはな|ないことはな|ないとも限ら|なくもな")
KANJI_RENZOKU = re.compile(r"[一-龥]{7,}")
NO_RENZOKU = re.compile(r"(?:[一-龥ァ-ヴーA-Za-z0-9]{1,8}の){3}[一-龥ァ-ヴーA-Za-z0-9]{1,8}")
PAREN_KUTEN = re.compile(r"[（(]([^（）()]*。[^（）()]*)[）)]")
RYAKUGO = re.compile(r"(?<![A-Za-z0-9_./-])[A-Z]{2,6}(?![A-Za-z0-9_./-])")
RYAKUGO_NOZOKU = {"ID", "OK", "NG", "URL", "PDF", "AI", "PC", "TODO", "TBD", "XXX"}
MATOME = re.compile(r"^(?:まとめ|おわりに|終わりに|最後に|結論|総括)$")
KAKUDO = [
    "未定", "検討中", "予定", "見込み", "暫定", "かもしれ", "調査中", "未確認", "おそらく", "たぶん",
    "と思い", "と思う", "方向で", "まだ決ま", "次回", "相談", "仮に", "想定",
]
KAKUDO_NOZOKU = re.compile(r"未定義|想定外")
DANTEI = ["必ず", "確実に", "保証", "合意し", "決定し", "決まりました", "確定し", "約束", "お約束", "いたしません", "かかりません"]
TANTOU = re.compile(r"[一-龥ァ-ヴー]{1,6}(?:さん|氏|様)|担当者|責任者|[一-龥]{1,3}(?:部長|課長|マネージャー|リーダー)|[一-龥ァ-ヴー]{1,6}チーム")
GENTEI = re.compile(r"([^。、]{0,8}?)([^。、]{2}(?:だけ|のみ|までに|以内|以上|以下|未満|を除[きくい]|に限[りるっ]))")


@dataclass
class Finding:
    kind: str
    line: int
    text: str
    hint: str


@dataclass
class Doc:
    body: list[tuple[int, str]] = field(default_factory=list)
    headings: list[tuple[int, str]] = field(default_factory=list)
    items: list[tuple[int, str]] = field(default_factory=list)
    paragraphs: list[tuple[int, str]] = field(default_factory=list)


def parse(text: str) -> Doc:
    """コード、frontmatter、HTML コメント、引用、表の区切りを除いて行を分類する。"""
    doc = Doc()
    lines = text.splitlines()
    in_front = in_comment = False
    fence = ""
    has_front_end = any(ln.strip() == "---" for ln in lines[1:])
    para: list[str] = []
    para_start = 0

    def flush() -> None:
        nonlocal para
        if para:
            doc.paragraphs.append((para_start, "".join(para)))
            para = []

    for i, raw in enumerate(lines, 1):
        s = raw.strip()
        if i == 1 and s == "---" and has_front_end:
            in_front = True
            continue
        if in_front:
            in_front = s != "---"
            continue
        m = re.match(r"(`{3,}|~{3,})", s)
        if m and not fence:
            fence = m.group(1)
            flush()
            continue
        if fence:
            # 中に短い囲みを含むコードを途中で閉じないよう、開きと同じ記号で同じ長さ以上の行だけを閉じとする
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and s == m.group(1):
                fence = ""
            continue
        if "<!--" in s:
            in_comment = "-->" not in s
            s = s.split("<!--")[0].strip()
            if not s:
                continue
        elif in_comment:
            in_comment = "-->" not in s
            continue
        if not s:
            flush()
            continue
        if s.startswith(">") or re.fullmatch(r"[|\-:\s]+", s):
            flush()
            continue
        s = re.sub(r"`[^`]*`", "", s)
        s = re.sub(r"\]\([^)]*\)", "]", s)
        s = re.sub(r"<https?://[^>]*>|https?://\S+", "", s)
        s = re.sub(r"</?[A-Za-z][^>]*>", "", s)
        m = HEADING.match(s)
        if m:
            flush()
            doc.headings.append((i, m.group(2).strip()))
            continue
        doc.body.append((i, s))
        m = LIST_ITEM.match(raw)
        if m:
            flush()
            doc.items.append((i, m.group(1).strip()))
        elif s.startswith("|"):
            flush()
        else:
            if not para:
                para_start = i
            para.append(s)
    flush()
    return doc


def sentences(doc: Doc) -> list[tuple[int, str]]:
    out = []
    for line, s in doc.body:
        for m in SENT_END.finditer(s):
            out.append((line, m.group(0).strip()))
    return out


def count_words(doc: Doc, words: list[str], skip_quoted: bool = False) -> dict[str, list[int]]:
    hits: dict[str, list[int]] = {}
    for line, s in doc.body + doc.headings:
        if skip_quoted:
            s = QUOTED.sub("", s)
        for w in words:
            n = s.count(w)
            if n:
                hits.setdefault(w, []).extend([line] * n)
    return hits


def is_mark(ch: str) -> bool:
    return unicodedata.category(ch)[0] in "PS"


def broken_bold(line: str) -> list[str]:
    """GitHub などで太字にならず `**` がそのまま出る書き方を返す。"""
    out = []
    for m in BOLD.finditer(line):
        inner = m.group(0)[2:-2]
        before = line[m.start() - 1] if m.start() else " "
        after = line[m.end()] if m.end() < len(line) else " "
        open_bad = is_mark(inner[0]) and not before.isspace() and not is_mark(before)
        close_bad = is_mark(inner[-1]) and not after.isspace() and not is_mark(after)
        if open_bad or close_bad:
            out.append(line[max(0, m.start() - 2): m.end() + 2])
    return out


def check(text: str, audience: str) -> tuple[list[Finding], dict[str, int]]:
    doc = parse(text)
    f: list[Finding] = []
    counts: dict[str, int] = {}
    sents = sentences(doc)

    bold = [(ln, m.group(0)) for ln, s in doc.body + doc.headings for m in BOLD.finditer(s)]
    counts["太字"] = len(bold)
    if len(bold) > 2:
        f.append(Finding("太字", bold[0][0], f"{len(bold)}か所（例: {bold[0][1]}）", "強調が本当に要る1〜2か所に絞る"))

    broken = [(ln, b) for ln, s in doc.body + doc.headings for b in broken_bold(s)]
    counts["太字にならない **"] = len(broken)
    for ln, b in broken[:5]:
        f.append(Finding("太字にならない **", ln, b, "約物に接した ** は太字にならず記号のまま出る。太字を外すか、** を約物の外か内へ動かす"))

    labels = [(ln, s) for ln, s in doc.body if BOLD_LABEL.match(s)]
    counts["太字ラベルとコロンの箇条"] = len(labels)
    for ln, s in labels[:5]:
        f.append(Finding("太字ラベルとコロンの箇条", ln, s[:40], "値のラベルは太字なしで残し、説明文のラベルは文に溶かす"))
    plain = [(ln, s) for ln, s in doc.body if PLAIN_LABEL.match(s) and not BOLD_LABEL.match(s)]
    counts["ラベルとコロンの箇条"] = len(plain)
    if len(plain) >= 4:
        f.append(Finding("ラベルとコロンの箇条", plain[0][0], f"{len(plain)}項目（例: {plain[0][1][:30]}）", "値でない説明文のラベルが並んでいないか確かめる"))

    hyougo = [(ln, h) for ln, h in doc.headings if "、" in h or h.endswith("。") or re.search(r"から.+へ$", h)]
    counts["読点や句点のある見出し"] = len(hyougo)
    for ln, h in hyougo[:8]:
        f.append(Finding("読点や句点のある見出し", ln, h, "言い切りの一文か、何の節かが分かる項目名にする"))
    for ln, h in doc.headings:
        if (h.endswith("について") and h != "このページについて") or "ではなく" in h or re.search(r"[（(][^0-9（）()]+[）)]$", h):
            f.append(Finding("見出しの形", ln, h, "「〜について」・打ち消し・後ろの括弧を外し、節の中身が分かる語にする"))

    for kind, words, limit, hint in [
        ("打ち消し", UCHIKESHI, 2, "誤解を正す・意味を絞る・注意を促すもの以外は肯定の文にする。直したあと、打ち消していた側が並列や優先に変わっていないか確かめる"),
        ("便利な語", BENRI, 3, "何が起きるかを書く。同じ語を繰り返さない"),
        ("調子を強める語", ENSHUTSU, 1, "削っても文が成り立つなら削る。言い換えない"),
        ("前置きや締めの定型", MAEOKI, 1, "いきなり中身から書く"),
        ("冗長な言い回し", JOUCHOU, 2, "「〜できる」「〜で進める」のように縮める"),
        ("比喩や直訳の候補", HIYU, 1, "指しているものを具体的な語で言えるなら、その語で書く。定着した言い方なら残す"),
        ("意味の薄いカタカナ語", KATAKANA_GO, 1, "指している物事を素材の語で書く"),
        ("チャット応答の名残", NAGORI, 1, "文書には要らない。メールの結びとして書いたものなら残す"),
    ]:
        hits = count_words(doc, words, skip_quoted=kind == "打ち消し")
        total = sum(len(v) for v in hits.values())
        counts[kind] = total
        if total >= limit:
            detail = "、".join(f"{w}×{len(v)}（{','.join(map(str, v[:4]))}行）" for w, v in sorted(hits.items(), key=lambda x: -len(x[1])))
            f.append(Finding(kind, min(v[0] for v in hits.values()), detail, hint))

    for kind, pat, hint in [
        ("動詞を名詞にした言い方", RENYOU, "「〜の確認」か「〜を確かめる」にする"),
        ("補助動詞や「事」「為」の漢字", KANJI_HOJO, "ください・できる・いただく・こと・ため、とひらがなで書く。中身のある名詞の「事」は残す"),
        ("仮置きの文字", KARIOKI, "書き出す前に埋めるか、未定と書く"),
        ("数の予告", KAZU_YOKOKU, "素材にある数か、項目の数と合うかを確かめる。予告だけの文なら続く文にまとめる"),
        ("二重否定", NIJUU_HITEI, "肯定の形に直せるなら直す。直したあと、真偽と条件の対応が元と同じかを確かめる"),
        ("漢字が7字以上続く箇所", KANJI_RENZOKU, "助詞と動詞を補ってほどく。正式な名称や定着した複合語なら残す"),
        ("「の」が3つ続く箇所", NO_RENZOKU, "どの語がどの語に掛かるかを、動詞を使った言い方に開く"),
    ]:
        hits2 = [(ln, m.group(0)) for ln, s in doc.body + doc.headings for m in pat.finditer(s)]
        counts[kind] = len(hits2)
        if hits2:
            detail = "、".join(f"{w}（{ln}行）" for ln, w in hits2[:6])
            f.append(Finding(kind, hits2[0][0], detail, hint))

    kouka = [(ln, s) for ln, s in sents if KOUKA.search(s) and not KOUKA_NOZOKU.search(s)]
    counts["値のない効果や変化の文"] = len(kouka)
    for ln, s in kouka[:5]:
        f.append(Finding("値のない効果や変化の文", ln, s[:40], "何が何から何へ変わったかを素材の値で書く。素材に値がなければ足さず、報告で伝える"))

    seen_abbr: dict[str, int] = {}
    for ln, s in sorted(doc.headings + doc.body):
        for m in RYAKUGO.finditer(s):
            w = m.group(0)
            if w in seen_abbr or w in RYAKUGO_NOZOKU:
                continue
            around = s[max(0, m.start() - 40): m.end() + 40]
            explained = s[m.end(): m.end() + 1] in "（(" or re.search(r"とは|と呼|という|の略|[（(]" + w + r"[）)]", around)
            seen_abbr[w] = 0 if explained else ln
    unexplained = [(ln, w) for w, ln in seen_abbr.items() if ln]
    counts["初出で説明のない英略語"] = len(unexplained)
    if unexplained:
        f.append(Finding("初出で説明のない英略語", unexplained[0][0], "、".join(f"{w}（{ln}行）" for ln, w in unexplained[:10]), "読み手が知らない語なら、初出で何をするものかを短く書く。読み手がふだん使う語なら残す"))

    body_chars_all = sum(len(s) for _, s in doc.body)
    if body_chars_all < 2000:
        for ln, h in doc.headings:
            if MATOME.match(h):
                f.append(Finding("短い文書のまとめの節", ln, h, "本文を同じ強さで言い直すだけなら節ごと削る。そこにしかない数値・条件・次の予定があれば残すか本文へ移す"))

    counts["読点"] = sum(s.count("、") for _, s in doc.body)

    for i in range(len(sents) - 1):
        a, b = sents[i][1], sents[i + 1][1]
        if re.search(r"では(?:ない|ありません)。$", a) and re.search(r"(?:です|だ|である|でした|だった)。$", b):
            f.append(Finding("2文に分けた否定対比", sents[i][0], f"{a} {b}"[:60], "打ち消しを削って肯定の1文にする。誤解を正す打ち消しなら残す"))

    dash = [(ln, s) for ln, s in doc.body + doc.headings if not s.startswith("|") and re.search(r"——|──|—|―{2}", QUOTED.sub("", s))]
    counts["ダッシュ"] = len(dash)
    for ln, s in dash[:3]:
        f.append(Finding("ダッシュ", ln, s[:40], "文として組み込むか、2文に分ける"))

    emoji = [(ln, s) for ln, s in doc.body + doc.headings if EMOJI.search(s)]
    counts["絵文字のある行"] = len(emoji)
    if len(emoji) >= 3:
        f.append(Finding("絵文字", emoji[0][0], f"{len(emoji)}行", "凡例のように役割があるものだけ残す"))

    parens = [(ln, m.group(0)) for ln, s in doc.body for m in PAREN.finditer(s) if re.search(r"[、。]", m.group(1)) and not m.group(1)[0].isdigit()]
    parens += [(ln, m.group(0)) for ln, s in doc.body for m in PAREN_KUTEN.finditer(QUOTED.sub("", s)) if (ln, m.group(0)) not in parens]
    counts["文や列挙の入った括弧"] = len(parens)
    for ln, p in parens[:5]:
        f.append(Finding("文や列挙の入った括弧", ln, p[:50], "括弧の中身を本文に出す"))

    pause = [(ln, m.group(0).strip("。！？\n ")) for ln, s in doc.body for m in PAUSE_COMMA.finditer(s)]
    counts["短い主題の直後の読点"] = len(pause)
    if len(pause) >= 3:
        f.append(Finding("短い主題の直後の読点", pause[0][0], "、".join(p for _, p in pause[:6]), "誤読を防ぐ読点だけ残す"))

    long_s = [(ln, s) for ln, s in sents if len(s) > 90]
    counts["90字を超える文"] = len(long_s)
    for ln, s in long_s[:5]:
        f.append(Finding("90字を超える文", ln, f"{len(s)}字: {s[:30]}…", "主張が2つ以上なら分ける。長さだけを理由に削らない"))

    para_sents = [m.group(0) for _, p in doc.paragraphs for m in SENT_END.finditer(p)]
    keitai_re = re.compile(r"(?:です|ます|でした|ました|ません|でしょう|ください)[。！？]$")
    keitai = sum(1 for s in para_sents if keitai_re.search(s))
    joutai = sum(1 for s in para_sents if not keitai_re.search(s) and re.search(r"(?:だ|である|だった|ない|た|る|い)。$", s))
    counts["段落の文: です・ます"] = keitai
    counts["段落の文: だ・である"] = joutai
    if keitai and joutai and min(keitai, joutai) / (keitai + joutai) >= 0.15:
        f.append(Finding("文体の混在", doc.paragraphs[0][0], f"です・ます {keitai}文／だ・である {joutai}文", "文書の中でそろえる"))

    for label, seq in [("箇条", doc.items), ("段落", doc.paragraphs)]:
        run = 1
        for i in range(1, len(seq)):
            # 先頭の記法や数字が同じだけの項目を、同じ書き出しとして数えない
            a, b = (re.sub(r"^[\s*`_\d.,()（）]+", "", x[1]) for x in (seq[i], seq[i - 1]))
            same = bool(a[:3]) and a[:3] == b[:3] and len(a) > 8
            run = run + 1 if same else 1
            if run == 3:
                f.append(Finding("同じ書き出しの3連続", seq[i - 2][0], f"{label}が「{seq[i][1][:6]}…」で続く", "文の順序や主語を入れ替える。体言止めや疑問形で崩さない"))

    if audience == "external":
        lens = [len(p) for _, p in doc.paragraphs if len(p) >= 40]
        if len(lens) >= 5:
            cv = statistics.pstdev(lens) / statistics.mean(lens)
            counts["段落の長さのばらつき×100"] = round(cv * 100)
            if cv < 0.25:
                f.append(Finding("段落の長さがそろっている", doc.paragraphs[0][0], f"変動係数 {cv:.2f}（{len(lens)}段落）", "話題を均等に割り振らず、関心のあるところを厚く書く"))
        counts["箇条書きの行"] = len(doc.items)
        body_chars = sum(len(s) for _, s in doc.body) or 1
        if sum(len(s) for _, s in doc.items) / body_chars > 0.4:
            f.append(Finding("箇条書きが多い", doc.items[0][0], f"{len(doc.items)}項目", "社外発信の本文は段落で書く"))
        marks = sum(s.count("→") + s.count("：") + s.count("（") for _, s in doc.paragraphs)
        counts["段落内の矢印・コロン・丸括弧"] = marks
        if marks >= 5:
            f.append(Finding("記号が多い", doc.paragraphs[0][0], f"{marks}か所", "文として組み込む。消して不自然になるなら残す"))
    else:
        prose = [(ln, p) for ln, p in doc.paragraphs if len(p) >= 200]
        counts["200字を超える段落"] = len(prose)
        for ln, p in prose[:3]:
            f.append(Finding("長い段落", ln, f"{len(p)}字: {p[:25]}…", "論点が複数あるなら箇条に切り分ける。経緯や因果を文でつないでいるなら残す"))

    return sorted(f, key=lambda x: x.line), counts


def norm(text: str) -> str:
    return re.sub(r"[\s,*]", "", unicodedata.normalize("NFKC", text))


def tokens(text: str) -> set[str]:
    text = unicodedata.normalize("NFKC", text)
    out = {re.sub(r"[\s,]", "", m.group(0)) for m in NUM.finditer(text)}
    out |= {m.group(0) for m in LATIN.finditer(text)}
    out |= {m.group(0) for m in KATAKANA.finditer(text)}
    return out


def in_source(token: str, src_text: str) -> bool:
    # 「Java」を「JavaScript」の中に、「10」を「100」の中に見つけない
    if re.match(r"[A-Za-z]", token):
        return re.search(rf"(?<![A-Za-z0-9]){re.escape(token)}(?![A-Za-z0-9])", src_text, re.IGNORECASE) is not None
    if token[0].isdigit():
        # 「3営業日」と「3日」のような単位の書き方の違いは挙げず、数字が素材にあるかだけを見る
        num = re.match(r"[\d.]+", token).group(0).rstrip(".")
        return re.search(rf"(?<![\d.]){re.escape(num)}(?![\d]|\.\d)", src_text) is not None
    return token in src_text


def new_facts(source: str, draft: str) -> list[str]:
    src = tokens(source)
    src_text = norm(source)
    return sorted(t for t in tokens(draft) - src if not in_source(t, src_text) and not re.fullmatch(r"\d", t))


def compare(source: str, draft: str, revise: bool) -> dict[str, list[str]]:
    """素材と草稿を比べ、足した疑いと落とした疑いを種類ごとに返す。"""
    src, drf = norm(source), norm(parse_text(draft))
    src_k = KAKUDO_NOZOKU.sub("", src)
    out = {
        "素材にない数値・英字・カタカナ語": new_facts(source, parse_text(draft)),
        "素材にない言い切りや約束の語": [w for w in DANTEI if w in drf and w not in src],
        "素材にない人や担当": sorted({m.group(0) for m in TANTOU.finditer(drf)} - {m.group(0) for m in TANTOU.finditer(src)}),
        "素材にあって草稿にない確度の語": [w for w in KAKUDO if w in src_k and w not in drf],
    }
    out["素材にない人や担当"] = [w for w in out["素材にない人や担当"] if w not in src]
    if revise:
        seen: list[str] = []
        for m in GENTEI.finditer(src):
            if m.group(2) not in drf and m.group(0) not in seen:
                seen.append(m.group(0))
        out["元の文書にあって草稿にない限定の語"] = seen[:15]
    return out


def parse_text(text: str) -> str:
    doc = parse(text)
    return "\n".join(s for _, s in sorted(doc.body + doc.headings))


def sheet(text: str) -> list[str]:
    """見出し、箇条の1項目、段落に番号を振った一覧を返す。"""
    doc = parse(text)
    units = [(ln, "見出し", h) for ln, h in doc.headings] + [(ln, "箇条", it) for ln, it in doc.items] + [(ln, "段落", pg) for ln, pg in doc.paragraphs]
    return [f"{i}: {ln}行 {kind} {body[:24]}" for i, (ln, kind, body) in enumerate(sorted(units), 1)]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("file", help="点検する文書。- で標準入力")
    ap.add_argument("--audience", choices=["internal", "external"], default="internal", help="社内の資料か社外発信か")
    ap.add_argument("--source", action="append", default=[], help="素材や元の文書。草稿にだけある数値・英字・カタカナ語を挙げる。複数指定できる")
    ap.add_argument("--revise", action="store_true", help="--source が直す前の文書のとき。落とした限定の語も挙げる")
    ap.add_argument("--no-sheet", action="store_true", help="番号を振った一覧を出さない")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    text = sys.stdin.read() if a.file == "-" else Path(a.file).read_text(encoding="utf-8")
    findings, counts = check(text, a.audience)
    diff = compare("\n".join(Path(p).read_text(encoding="utf-8") for p in a.source), text, a.revise) if a.source else None

    if a.json:
        json.dump({"findings": [vars(x) for x in findings], "counts": counts, "compare": diff}, sys.stdout, ensure_ascii=False, indent=1)
        return

    print(f"# 指摘 {len(findings)}件（疑い。直すか残すかは文脈で決める）")
    for x in findings:
        print(f"- {x.line}行 [{x.kind}] {x.text}\n    → {x.hint}")
    if diff is not None:
        print("\n# 素材との比較（足した事実、変えた確信の度合い、落とした条件でないか確かめる）")
        for k, v in diff.items():
            print(f"- {k} {len(v)}件" + (": " + "、".join(v) if v else ""))
    print("\n# 数の一覧（直す前後の比較に使う。減った数は読みやすくなった証拠にならない）")
    for k, v in counts.items():
        print(f"- {k}: {v}")
    if not a.no_sheet:
        rows = sheet(text)
        print(f"\n# 番号を振った一覧 {len(rows)}件（番号ごとに「言い回し → 指しているもの」か「なし」を書いてから直す）")
        for r in rows:
            print(r)


if __name__ == "__main__":
    main()
