# 麻雀対戦結果記録アプリ

## 概要

麻雀をプレイした際の各プレイヤーの順位や点数, ポイントを記録するアプリ.(Mリーグルールに基づく)

## クイックスタート

手元のPCで試す手順です。データはSQLiteファイルに保存するため、MySQLのインストールや外部サービスのアカウントは不要です。

### 1. ソースコードとPythonを用意する

GitHubの **Code → Download ZIP** から取得して展開するか、Gitでクローンします。ターミナルで `manage.py` のあるフォルダを開き、以下のコマンドを実行してください。

Python 3.10を想定しています。プロジェクトはDjango 3.2.12を使用しています。この手順はローカルでの動作確認用です。

### 2. 仮想環境を作成する

**macOS・Linux**

```bash
python3.10 -m venv .venv
source .venv/bin/activate
```

**Windows（PowerShell）**

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

以降のコマンドは共通です。SQLiteでの起動に必要なパッケージをインストールします。

```sh
python -m pip install Django==3.2.12 dj-database-url==0.5.0 python-dotenv==0.21.1 whitenoise==6.0.0 numpy==1.21.6
```

### 3. ローカル用の設定を作成する

`manage.py` と同じ階層で `.env.example` を `.env` にコピーします。新規クローンではそのままSQLiteで動作します。

| OS | コマンド |
| --- | --- |
| macOS・Linux | `cp .env.example .env` |
| Windows（PowerShell） | `Copy-Item .env.example .env` |

既存環境では設定を上書きせず、`mahjong/local_settings.py` や環境変数も確認してください。`DATABASE_URL`、`MYSQL_DATABASE` を含むMySQL設定、既存の個別設定、SQLiteの順に接続先が決まります。既存DBを変更したくない場合は別の新規クローンで試してください。

### 4. データベースを初期化して起動する

```sh
python manage.py migrate
python manage.py runserver
```

ブラウザで [本日の対局](http://127.0.0.1:8000/mahjong_records/) を開きます。初回は「対局なし」と表示されます。

- **停止**はターミナルで Ctrl+C を押します。
- **再起動**は仮想環境を有効にし、上の `runserver` コマンドを実行します。
- **バックアップ**はサーバーを停止してからSQLiteファイルをコピーします。対局記録を含むファイルは公開しないでください。

## アプリ画面(ツールバー)

上のツールバーにて

* 当日の対局結果

* 当日の総合成績

* 過去の通算成績

* 対局結果の記録

* プレイヤーの登録

を実行できる.

## アプリ画面(成績)

成績の一覧表示では

* 名前

* 平均着順

* 総合ポイント

* 最大の点棒

* 平均の点棒

* トップ率

* 4着回避率

* 相対局数

がみられる