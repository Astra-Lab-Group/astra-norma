# astra-norma

> Scope-aware delivery of engineering principles to AI agents.
> 按作用域向 AI 智能体投递工程原则的层。

<div align="center">

[![License](https://badgen.net/github/license/alrcatraz/astra-norma)](LICENSE)
[![Stars](https://badgen.net/github/stars/alrcatraz/astra-norma)](https://github.com/alrcatraz/astra-norma)
[![Last commit](https://badgen.net/github/last-commit/alrcatraz/astra-norma)](https://github.com/alrcatraz/astra-norma)
[![Star history](https://api.star-history.com/svg?repos=alrcatraz/astra-norma&type=Date)](https://star-history.com/#alrcatraz/astra-norma&Date)

</div>

---

## Overview

An agent's principles are not a flat list. Some hold only when writing Rust,
some only when writing documentation, some in every situation. astra-norma
lets you write each principle as its own Markdown fragment, declare where it
applies, and have the right subset reach the model at the right time.

Three existing approaches each pay a price. Keeping every rule resident
dilutes the ones that matter with ones that do not. Relying on skill triggers
makes delivery probabilistic, and a miss leaves no signal. Splitting by
directory breaks down as soon as one repository carries more than one
language.

astra-norma replaces the guesswork with an explicit scope tree. Rules declare
their own scopes, the caller reports which scopes are active, and matching is
deterministic.

## Names

| Name | What it is |
|:--|:--|
| **PRINCIPLES.md** | A rule fragment. Frontmatter declares scopes, an id and an obligation level; the body carries the rules. |
| **SCOPES.scm** | The scope vocabulary. A strict tree defining which nodes exist. |
| **astra-norma** | The project. Decides which rules go out, and when. |

Callers only ever touch the first two names.

## Architecture

```
adapter (per host)         core (host-independent)
  detect_active_scopes() →  parse → validate → match → order → render
  deliver(text)           →
```

The core never decides what you are doing. It receives a set of active scope
paths and returns the rules whose scopes are those paths or their ancestors.
Deciding what is active belongs to the adapter, because that signal depends on
what a host can observe — tool calls, file types, execution phase — and those
differ between harnesses.

## Documentation

| Document | Answers |
|:--|:--|
| [docs/SPEC.md](docs/SPEC.md) | How the mechanism works |
| [docs/FORMAT.md](docs/FORMAT.md) | Field definitions and the validation set |
| [docs/INTEGRATION.md](docs/INTEGRATION.md) | Adapter contract, and what each host supplies |
| [docs/BOUNDARIES.md](docs/BOUNDARIES.md) | What it does not do, and why |

## Development

Documents decide tests; tests constrain implementation. Contracts are written
first, tests derive from them, and code satisfies the tests. The order does not
reverse. See [AGENTS.md](AGENTS.md).

Dependencies are declared in `guix.scm` and built through GNU Make:

```sh
guix shell -m manifest.scm -- make check
```

## Licence

AGPL-3.0-or-later — see [LICENSE](LICENSE).

---

# astra-norma（中文）

> 按作用域向 AI 智能体投递工程原则的层。

## 概述

智能体需要遵守的原则不是一份扁平清单。有些只在写 Rust 时成立，有些只在写
文档时成立，有些在任何场合都成立。astra-norma 让你把每条原则写成独立的
Markdown 片段、各自声明适用范围，并在正确的时候把正确的那一批送到模型面前。

现有三种做法各有代价。全部常驻，会让无关规则稀释真正适用的规则；依赖技能
触发，投递是概率的，漏了没有信号；按目录划分，一个仓库多语言时就失效。

astra-norma 用一个显式的作用域树取代猜测：规则自己声明属于哪些节点，调用方
报告当前活跃的节点，匹配是确定的。

## 三个名字

| 名字 | 是什么 |
|:--|:--|
| **PRINCIPLES.md** | 规则片段。frontmatter 声明作用域、id 与整体义务级别；正文写规则。 |
| **SCOPES.scm** | 作用域词表。一棵严格的树，定义哪些节点存在。 |
| **astra-norma** | 这个项目。决定哪些规则在什么时候送出。 |

使用者只接触前两个名字。

## 架构

```
adapter（每宿主一份）      core（宿主无关）
  detect_active_scopes() → 解析 → 校验 → 匹配 → 排序 → 拼装
  deliver(text)          →
```

核心从不判断你在做什么。它接收一组活跃作用域路径，返回作用域是这些路径或
其祖先的规则。判断什么是活跃的，是 adapter 的职责——该信号取决于宿主能观测
到什么（工具调用、文件类型、执行阶段），而这在各 harness 之间不同。

## 文档

| 文档 | 回答什么 |
|:--|:--|
| [docs/SPEC.md](docs/SPEC.md) | 机制如何运作 |
| [docs/FORMAT.md](docs/FORMAT.md) | 字段定义与校验集合 |
| [docs/INTEGRATION.md](docs/INTEGRATION.md) | adapter 契约，以及每个宿主必须提供什么 |
| [docs/BOUNDARIES.md](docs/BOUNDARIES.md) | 它不做什么，以及为什么 |

## 开发

文档决定测试，测试约束实现。契约先写，测试由契约导出，代码满足测试。顺序
不反过来。见 [AGENTS.md](AGENTS.md)。

依赖声明在 `guix.scm`，经 GNU Make 构建：

```sh
guix shell -m manifest.scm -- make check
```

## 许可证

AGPL-3.0-or-later — 见 [LICENSE](LICENSE)。
