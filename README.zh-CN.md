# Logcue · 本地构建日志对比

[用中文或英文反馈问题](https://github.com/zhouzhidong3-hash/logcue-local/issues/new?template=report.yml)。反馈内容会公开，请使用合成示例，去掉私人文件、路径和账号信息。

在 Python 3.10 及以上版本运行，无需第三方包。请把同一版本的 logcue.py 和 logcue_ci.py 放在一起。

## 安装为命令行工具

在新的 Python 3.10 或更高版本虚拟环境中运行。安装后可在任意目录调用命令。已解压源码时也可在项目根目录运行 python -m pip install .。下文的脚本示例在源码目录中执行。

    python -m pip install "https://github.com/zhouzhidong3-hash/logcue-local/archive/refs/tags/v0.4.0.zip"
    logcue --help
    logcue-ci --help

## 多份日志合并

    python logcue_ci.py linux.log windows.log --markdown
    python logcue_ci.py linux.log windows.log --baseline old-linux.log --baseline old-windows.log -o local.json

第一条命令按命中行分组，第二条按两次构建的总次数比较。没有基线时只统计本次观察到的分组。对比时，new 表示此前没有，increased 和 decreased 表示次数变化，unchanged 表示次数相同，absent 表示本次未出现。不同输入文件的计数会合并，请确保比较的是同一批任务。

程序会去掉行首行尾空白、ANSI 颜色和开头的 ISO UTC 时间戳，保留错误码、路径与大小写。标准的 Rust 零失败摘要不计入。默认展示前 20 组，优先列出新增组。--limit 可调整行数。每侧最多 50000 组，超过时请调整 --max-groups 或拆分任务。解码失败请核对 --encoding，可选 utf-8、gb18030、cp1252。

Markdown 摘要只展示固定分类、计数和位置。JSON 另含文件摘要，建议留在本机。即使没有原文，计数也可能敏感。命令回显和错误参数可能暴露路径。

## 回到原文

File 1 指当前输入的第一份文件，行号从 1 开始。以下 PowerShell 示例读取第一条结果，文件变化时拒绝输出。原文可能有敏感信息。

    $r = Get-Content -Raw local.json | ConvertFrom-Json
    $hit = $r.rows[0]
    $paths = @("linux.log", "windows.log")
    python logcue.py $paths[$hit.file-1] --line $hit.line --expect-sha256 $r.files[$hit.file-1].sha256

## 接入构建

对比命令默认成功返回 0。加 --fail-on-new 且提供基线后，出现新组返回 1。参数错误、读写失败、编码错误或分组过多返回 2。关键词可能误报，保留原始构建退出码。GitHub Actions 示例见 [英文说明](README.md)。

    python logcue.py build.log --counts-only
    python logcue.py build.log --skip-clean-rust --limit 5 --tail 8
    python -m unittest discover -s tests -v
