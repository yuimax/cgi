# cgi/today

- 「今日は何の日」を表示するCGI
- Python製

## JSONデータファイルの更新

毎年1回(3月以降)に下記を実行すると、翌年のデータが取得できる
- Windows : `make-db.bat`
- Linux : `sh make-db.sh`

## 実際の稼動サンプル

- こちらです＞ https://www.yuimax.org/cgi/today/

## 日付データのチェック

URL引数として `?YYYY-MM-DD` で年月日を指定すると、その日の情報を表示する
- 例＞ https://www.yuimax.org/cgi/today/?2027-01-11
