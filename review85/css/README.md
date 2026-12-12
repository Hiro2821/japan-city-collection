# Tokyo 8.5 映像審査用資料（99c31d2）

[Actions 48983472497](https://github.com/Hiro2821/japan-city-collection/actions/runs/48983472497) は成功。以下はローカル Chromium SwiftShader 390×844 DPR 1 の通常描画（tools/review85.mjs）。各画像を開いて原寸確認する。静止画での時間方向のちらつき・実機の色・操作追従は未確認。

|夕景 0%|25%|薄暮 50%|75%|夜景 100%|
|---|---|---|---|---|
|![0](scroll-0.png)|![25](scroll-0.25.png)|![50](scroll-0.5.png)|![75](scroll-0.75.png)|![100](scroll-1.png)|

- 夕景は塔の輪郭・空の階調、薄暮は近景の遮蔽・窓の密度、夜景は光の白飛び・道路と建物の分離を確認。全地点で見出しとの重なりと細線の欠けを確認。最終審査は保留。
- [通常計測](report.json) と [寸法不一致の再現試験](../resolution.jsonl) は別条件。後者では撮影を行わない。旧版を git show 585a7c7:tokyo-phase8-4.html で保存し、リポジトリ直下で localhost のポート8765を配信、CHROMIUM_PATH を設定して node tools/resolution85.mjs 旧版ファイル を実行。
- iPhone再試験は指定ブランチの tokyo-phase8-4.html を使用。診断JSONの requested と dpr で新版を識別。初回と同じ端末・Safari・表示設定・向き・操作・計測時間でCSS 402×714を確認し、起動から前面を維持。FPS表示をタップして結果をコピーし、各回のJSONを保存。初回の正確な操作履歴は未確認。別途ツールバー開閉・回転後の倍率も確認。各軸1以上、平均30以上（理想60）、1% Low 24以上、定常100ms超0、初期3000ms以内を各回で確認。

## 共通処理の設計案（本編への変更なし）

都市側はカメラと描画を担当し、共通側は canvas と GL を受け取る。ResizeObserver、window と visualViewport の resize、復帰時にCSS実寸から要求寸法を再計算。各軸を切り上げ、寸法変更時だけ再確保し、実バッファを viewport に反映。DPR上限・画素予算は等倍優先。実バッファ不足や context loss は失敗として記録する。破棄時に監視とイベントを解除する。診断は要求値・実値・CSS・inner・DPRを分離し、起動と定常を分計。移行前に各都市で固定時刻の画素比較とUI回帰を行う。共通コードへの適用は承認待ち。
