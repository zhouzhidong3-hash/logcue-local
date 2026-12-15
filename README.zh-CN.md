# Logcue · 本地构建日志对比

[用中文或英文反馈问题](https://github.com/zhouzhidong3-hash/logcue-local/issues/new?template=report.yml)。反馈内容会公开，请使用合成示例，去掉私人文件、路径和账号信息。

在 Python 3.10 及以上版本运行，无需第三方包。直接运行源码时，请把同一版本的 logcue.py 和 logcue_ci.py 放在一起。

## 单文件试用

[下载 logcue.pyz](https://github.com/zhouzhidong3-hash/logcue-local/releases/download/v0.5.0/logcue.pyz)（13 KB）。已有 Python 3.10 或更新版本即可。在文件所在目录运行以下命令，演示只用临时合成日志，不读取项目文件，也不联网。

    python logcue.pyz demo

两个任务都出现了新错误 C101，原来的 C100 仍出现一次。表格指出首次出现的位置，省略日志原文。

| 变化 | 类别 | 上次 | 本次 | 首次出现 |
| --- | --- | ---: | ---: | --- |
| 新增 | 编译 | 0 | 2 | 文件 1 第 2 行 |
| 不变 | 编译 | 1 | 1 | 文件 1 第 1 行 |

本地使用时，把文件名替换成自己的日志。scan 默认包含原文片段，仅查看统计时请保留 --counts-only。

    python logcue.pyz compare current.log --baseline prior.log --markdown
    python logcue.pyz scan current.log --counts-only

文件可按 ZIP 查看，包含 v0.5.0 的两个脚本、MIT 许可和另加的启动脚本。要复现该文件，请在[构建脚本所在提交](https://github.com/zhouzhidong3-hash/logcue-local/tree/8e5fd1cd1bb71d128888248c01f09a1af6f1f7f0)中运行 python build_portable.py。换行符统一为 LF。

SHA-256 `968eb9e5d60261750dab0f88070db0cb66815d0d14057a1f689981ec90a341b5`

## GitHub Actions

在构建步骤中把日志写到工作区，再把下面的步骤加到同一任务。运行环境要有名为 python 的 Python 3.10 或更新版本。无需安装 Python 包、提供令牌或上传日志。需要固定版本时可把标签替换成已核对的完整提交哈希。

~~~yaml
- name: Summarize failed build
  if: failure()
  id: summary
  uses: zhouzhidong3-hash/logcue-local@v0.5.0
  with:
    logs: |
      build/compile.log
      build/test.log
    limit: '10'
~~~

每行一个工作区相对路径，不展开通配符，只填写实际存在的文件。生成的任务摘要不含路径、日志原文或哈希。工作流配置和运行器诊断仍可能显示路径。保留原构建退出状态。

如需每次构建都比较，去掉 if 条件，用 baseline 逐行列出提前准备好的历史日志。工具不会下载历史记录。fail-on-new 设为 'true' 时仅新增分组触发失败，已有分组次数增加不触发。输入无效也会令步骤失败。limit 可设为 1 到 500，默认 20。encoding 支持 utf-8、gb18030、cp1252。输出 keyword-lines 和 groups 包含被截断的行和分组。没有基线时 new-groups 为空。

## 安装为命令行工具

在新的 Python 3.10 或更高版本虚拟环境中运行。安装后可在任意目录调用命令。已解压源码时也可在项目根目录运行 python -m pip install .。下文的脚本示例在源码目录中执行。

    python -m pip install "https://github.com/zhouzhidong3-hash/logcue-local/archive/refs/tags/v0.5.0.zip"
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
