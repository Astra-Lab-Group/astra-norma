# astra-norma

[English](README.md) | 中文

> 按作用域向 AI 智能体投递工程原则的层。

<div align="center">

[![License](https://badgen.net/github/license/Astra-Lab-Group/astra-norma)](LICENSE)
[![Stars](https://badgen.net/github/stars/Astra-Lab-Group/astra-norma)](https://github.com/Astra-Lab-Group/astra-norma)
[![Last commit](https://badgen.net/github/last-commit/Astra-Lab-Group/astra-norma)](https://github.com/Astra-Lab-Group/astra-norma)
[![Star history](https://api.star-history.com/svg?repos=Astra-Lab-Group/astra-norma&type=Date)](https://star-history.com/#Astra-Lab-Group/astra-norma&Date)

</div>

---

## 概述

智能体需要遵守的原则不是一份扁平清单。有些只在写 Rust 时成立，有些只在写文档
时成立，有些在任何场合都成立。astra-norma 让你把每条原则写成独立的 Markdown
片段、各自声明适用范围，并在正确的时候把正确的那一批送到模型面前。

现有三种做法各有代价。全部常驻，会让无关规则稀释真正适用的规则；依赖技能触发，
投递是概率的，漏了没有信号；按目录划分，一个仓库多语言时就失效。

astra-norma 用一个显式的作用域树取代猜测：规则自己声明属于哪些节点，调用方报告
当前活跃的节点，匹配是确定的。

## 三个名字

| 名字 | 是什么 |
|:--|:--|
| **PRINCIPLES.md** | 规则片段。frontmatter 声明作用域、id 与整体义务级别；正文写规则。 |
| **SCOPES.scm** | 作用域词表。一棵严格的树，定义哪些节点存在。 |
| **astra-norma** | 这个项目。决定哪些规则在什么时候送出。 |

使用者只接触前两个名字。

## 架构

```
adapter/<host>/            core (host-independent)
  detect_active_scopes() →  parse → validate → match → order → render
  deliver(text)           →
```

核心从不判断你在做什么。它接收一组活跃作用域路径，返回作用域是这些路径或其祖先
的规则。

活跃作用域来自**模型做出的声明**，而不是对行为的观察。工作目录、碰过的文件、
工具调用的形态都无法说明一个会话在做哪个项目——这三者都拿真实会话记录验证过，
全部失效。这份知识只存在于一处：模型对自己在做什么的理解。所以协议请它把这份
理解说出来一次，用宿主能读的形式：

```
[norma-scope: all/dev/lang/rust]
```

因此每个宿主的适配器都很小：读声明、调核心、送出文本。`adapters/hermes/` 存
shell hook 脚本；需要 Cordis 插件的宿主见 `docs/INTEGRATION.md`。

## 用法

```sh
norma render all/dev/lang/rust     # rules that apply to those scopes
norma check                        # validate every principle file
```

两者都读取 `NORMA_DIR` 下的 `SCOPES.scm` 与 `principles/`，该变量默认为
`~/.hermes/norma`。`NORMA_SCOPES` 指向另外的词表文件，`NORMA_PRINCIPLES`
指向另外的规则目录，多个目录以 `:` 分隔。

`norma check` 遇到任何硬失败都以非零退出。`norma render` 按作用域分组输出
适用规则，深的在前；即使根节点之外无规则适用也以零退出，因为根永远激活。

## 文档

| 文档 | 回答什么 |
|:--|:--|
| [docs/SPEC.zh.md](docs/SPEC.zh.md) | 机制如何运作 |
| [docs/FORMAT.zh.md](docs/FORMAT.zh.md) | 字段定义与校验集合 |
| [docs/INTEGRATION.zh.md](docs/INTEGRATION.zh.md) | adapter 契约，以及每个宿主必须提供什么 |
| [docs/BOUNDARIES.zh.md](docs/BOUNDARIES.zh.md) | 它不做什么，以及为什么 |

每份文档都有对应的英文版本。同一批页面会构建成一个可浏览的站点：

```sh
make site     # both languages, strict mode
```

## 开发

文档决定测试，测试约束实现。契约先写，测试由契约导出，代码满足测试。顺序不反过来。
见 [AGENTS.md](AGENTS.md)。

```sh
make check    # pairing gate, gate probes, Scheme syntax, contract tests
make test     # contract tests only
```

核心与 Hermes 适配器依赖 Guile 3 与 Python 3。DSH 适配器是一个 TypeScript 包，
有自己的一套工具链：

```sh
cd adapters/dsh && pnpm install && pnpm test
```

**配对门的可信度由探针证明，不由一次通过证明。** `make check-pairing-probes`
从五个方向改动一侧——表格行、正文句子、标题层级、语言切换行、围栏代码块——
要求配对门逐一拒绝，再恢复文件。逐行实现的校验器通常会把表格行漏在哈希之外，
于是只改表格也能静默通过；探针就是为这类缺陷准备的。

## 许可证

AGPL-3.0-or-later — 见 [LICENSE](LICENSE)。
