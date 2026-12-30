# 内製AT5エンジン：ライセンス確認メモ（2026-12-30）

対象コード: 7ed41fdad63dafaea6f6a801d26d0eb7ec8ff874。実機互換性の判定とは独立した公開前の確認項目。

## 現時点で確認できたこと
- リポジトリのLICENSEはMIT。内製側（at5_native.py、at5_writer.py、at5_integrity.py、at5_raster.py、at5_decoder.py、at5_validator.py、at5_map_viewer.py、at5_output.py）のインポートを確認した範囲では、Python標準ライブラリ、Pillow、リポジトリ内モジュールを使用。内製処理でSeaBathyの実行・リンクは不要。外部検証器を選択した場合は別経路となる。
- seabathy_backend.pyは別プロセスの実行とファイルの受け渡しによる任意バックエンド。SeaBathyバイナリ・GPLソースを配布物に含めない運用を維持する。
- AT5_NATIVE.mdおよびat5_integrity.py、at5_decoder.pyの記録で、SeaBathyのGPL実装や技術文書を参照した経緯が明示されている。人工データによる実測も行っているが、クリーンルームとしての独立性は証明できていない。
- アルゴリズムや規約等と具体的なコードの表現は別の論点。日本著作権法10条3項、米国17 USC 102(b)等を参照したが、個別の実装の適法性・MIT配布可否をこれだけで判断できない。
- GPLコードをリンクしないことや異なる言語で書くことだけでは、派生コードに関する問題を解決したとはいえない。外部プロセスの分離に関しても個別判断が必要。

## 保留事項（正式公開の条件）
- 特に書式の整合性・索引処理（at5_integrity.py、at5_decoder.py、at5_writer.py）の由来を確認。形式上不可欠な事実と創作的な表現の転用を区別し、独立したレビューを行う。
- 必要なら権利者による明示的なMIT互換許諾又は、適法な形式情報・入出力観測に基づく独立実装を検討する。単にコメント・変数名を変更するのは独立性の証明にならない。
- v1.0パッケージ化では実際に同梱するPython/Pillow、依存ネイティブライブラリ等の版ごとのライセンスと表示義務も確認する。
- このメモは法的な許諾や非侵害を保証するものではない。独立性・配布条件の確認が完了するまでは正式対応への判定を保留する。既存ブランチの公開状態を変更したり、LICENSEを一方的に変更したりしない。

参考： https://laws.e-gov.go.jp/law/345AC0000000048 、 https://www.copyright.gov/title17/92chap1.html 、 https://www.gnu.org/licenses/gpl-faq.html#MereAggregation 、 [既存の由来記録](AT5_NATIVE.md)。

English summary: Native execution does not need the external SeaBathy binary; the source provenance is a separate unresolved question. Source and technical documentation were consulted, so clean-room independence cannot be claimed. A focused independent review or explicit compatible authorization is required prior to treating the MIT distribution question as resolved. Packaging dependency notices also require version-specific review.
