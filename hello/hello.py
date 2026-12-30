#!/usr/local/bin/python --

import sys
import io

HTTP_RESPONSE = """
Content-Type: text/html; charset=utf-8

<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>hello</title>
</head>
<body>
<div style="font-size:400%;">
Hello, World!<br>
こんにちは、世界！<br>
</div>
</body>
</html>
""".strip()

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
print(HTTP_RESPONSE)
