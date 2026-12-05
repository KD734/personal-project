"""
第一个单元测试：测 `strip_external_links`（清洗模型输出里的外部链接）

═══════════════════════════════════════════════════════════════════
这个文件在做什么
═══════════════════════════════════════════════════════════════════
`strip_external_links` 是后端的一个纯函数：给一段文字，把里面的
Markdown 外链（例如 `[某篇博客](https://blog.csdn.net/xxx)`）降级成
纯文本标题，避免模型编造的链接看起来像真的参考来源。

纯函数 = 不连数据库、不调大模型、不发网络请求，所以最适合做第一个测试。

═══════════════════════════════════════════════════════════════════
在 VS Code 里怎么跑
═══════════════════════════════════════════════════════════════════
方式一（推荐，图形化）：
  1. 左侧活动栏点「测试」图标（一个带烧杯/试管的图标）
  2. 第一次会让你选测试框架 → 选 pytest
  3. 选择解释器：backend/.venv/Scripts/python.exe
  4. 在列表里点 ▶ 运行，或点「Run All Tests」
  5. 绿色对勾 = 通过；红色叉 = 失败，点开能看到哪一行断言没成立

方式二（终端）：
  cd backend
  .venv/Scripts/python.exe -m pytest -v tests/test_text_utils.py

  `-v` 会打印每个测试的名字和 PASSED/FAILED。

═══════════════════════════════════════════════════════════════════
一个测试的固定结构：准备 → 执行 → 断言（Arrange / Act / Assert）
═══════════════════════════════════════════════════════════════════
  准备：写出输入数据
  执行：调用被测函数，拿到结果
  断言：用 assert 判断结果是否等于预期；不等于就报错
"""

import sys
from pathlib import Path

# ── 让测试能 import 到 backend/app 下的代码 ──────────────────────
# 测试文件在 backend/tests/ 下，而代码在 backend/app/ 下。
# Python 默认只从「当前运行目录」找模块，直接 import app 可能找不到，
# 所以这里把 backend/ 目录（tests 的上一级）临时加进模块搜索路径。
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.text_utils import strip_external_links  # noqa: E402


def test_markdown_link_becomes_plain_text():
    """普通 Markdown 外链：保留标题文字，去掉链接地址。

    输入：参考 [Selenium 实践](https://blog.csdn.net/a/b)
    预期：参考 Selenium 实践

    为什么这样设计：模型经常在「参考来源」里编链接，标题可能有用，
    地址不可信，所以只保留标题。
    """
    # 准备：一段带 Markdown 外链的文字
    raw = "参考 [Selenium 实践](https://blog.csdn.net/a/b)"

    # 执行：调用被测函数
    result = strip_external_links(raw)

    # 断言：链接语法消失，标题还在
    assert result == "参考 Selenium 实践"


def test_link_inside_code_block_is_kept():
    """代码块里的链接必须原样保留。

    输入：一段 ```python 代码，里面有 url = "https://example.com"
    预期：代码一个字都不变

    为什么：代码里的 URL 是示例/配置，不是模型编的参考来源，
    清洗时误伤代码会让用户复制到坏代码。
    """
    raw = '```python\nurl = "https://example.com"\nprint("[x](https://inside.code)")\n```'

    result = strip_external_links(raw)

    # 整个代码块应该和输入完全一致
    assert result == raw


def test_angle_bracket_link_loses_only_brackets():
    """尖括号链接 <https://...>：只去掉尖括号，URL 本身保留。

    输入：见 <https://example.org/post>
    预期：见 https://example.org/post

    为什么保留 URL：这种写法通常是用户/模型明确给出的裸地址，
    没有伪装成「标题」，保留下来仍然可用。
    """
    raw = "见 <https://example.org/post>"

    result = strip_external_links(raw)

    assert result == "见 https://example.org/post"


def test_plain_text_is_unchanged():
    """普通文字（没有链接）应该原样返回。

    输入：一句正常的话
    预期：一个字都不变

    为什么：清洗函数不能把正常中文、标点、代码标识符改坏。
    """
    raw = "列表的增删改查：append、remove、索引访问。"

    result = strip_external_links(raw)

    assert result == raw


def test_multiple_links_in_one_sentence():
    """一句话里有多个链接：每个都只保留标题。

    输入：先看 [A](https://a.com)，再看 [B](https://b.com)。
    预期：先看 A，再看 B。

    为什么要测多个：正则替换容易只处理第一个，或者把两个链接
    之间的文字一起吃掉，这条用例专门防这个。
    """
    raw = "先看 [A](https://a.com)，再看 [B](https://b.com)。"

    result = strip_external_links(raw)

    assert result == "先看 A，再看 B。"
