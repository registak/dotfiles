# ルールの育て方

`~/.claude/rules/japanese-writing.md` に指摘を足すときの決まり。

- 足すときは、どの読み手向けのルールかを決めて該当の節に入れる。特定のリポジトリでだけ通じる指摘は、そのリポジトリの `.claude/rules/` に入れる
- 機械的に数えられる指摘は、writing-check スキルの `scripts/check.py` にも足す
- 観点の出典: yomiyasu（github.com/nanaism/yomiyasu）と natural-japanese（github.com/coji/natural-japanese）。新しい観点を探すときはこの2つを見る
- yomiyasu は v3.5.1 まで、natural-japanese は v2.0.0 までを照らした。次に見るときは、それより後の変更から読む
- 語の一覧と指摘の回数は、ルールに沿わない書き方を拾うために決めている。AI が書いた文かを見分ける目的では調整しない
