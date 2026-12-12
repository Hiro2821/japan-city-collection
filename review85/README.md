# 東京 8.5 映像品質審査

左から旧版、前回審査、今回の等倍保証対策版。各画像を開いて原寸で比較する。過去の2列は fixed 指定、今回は通常動作。撮影時刻が異なるため窓の明滅を含む画素一致の試験には使わない。

|進行|旧版|前回|今回|確認点|
|---|---|---|---|---|
|0%|[PNG](before/scroll-0.png)|[PNG](after/scroll-0.png)|[PNG](current/scroll-0.png)|夕景の空の階調と建物の輪郭|
|25%|[PNG](before/scroll-0.25.png)|[PNG](after/scroll-0.25.png)|[PNG](current/scroll-0.25.png)|遠景の霞と奥行き|
|50%|[PNG](before/scroll-0.5.png)|[PNG](after/scroll-0.5.png)|[PNG](current/scroll-0.5.png)|塔の細線と窓の分離|
|75%|[PNG](before/scroll-0.75.png)|[PNG](after/scroll-0.75.png)|[PNG](current/scroll-0.75.png)|街路の光と暗部のつぶれ|
|100%|[PNG](before/scroll-1.png)|[PNG](after/scroll-1.png)|[PNG](current/scroll-1.png)|夜景の光量と字幕の可読性|

[今回の描画・カメラ計測](current/report.json) · [寸法差の再現ログ](resolution.jsonl) · [描画中の最低倍率](floor.jsonl) · [判定と実機値](../PROGRESS.md)

動画でのちらつきやスクロール追従は静止画では未確認。今回の tokyo-phase8-4.html を実機で開き、縦のまま全経路を往復し、アドレスバーの開閉、横向き、縦への復帰を試す。右上の FPS から結果をコピーし、minRatio の両軸が1以上、belowCssFrames が0、lost と failed が false であることを確認する。性能比較用の縦固定30秒走行は別途リロードして3回行う。画質の指摘には進行率、端末、向き、再現操作を添える。
