# 接入

[English](INTEGRATION.md) | 中文

> 本文说明如何把 norma 接到一个宿主上。核心与宿主无关：它接收活跃作用域，返回
> 规则。本文只谈两件事——作用域从哪来，文本怎么进上下文。

---

## 1. 两半

```
detect_active_scopes() -> [ "all/dev/lang/rust", ... ]
deliver(text) -> void
```

| 一半 | 回答什么 | 谁能提供 |
|:--|:--|:--|
| `detect_active_scopes()` | 现在活跃的是什么 | 模型，通过显式声明 |
| `deliver(text)` | 文本怎么进上下文 | 宿主的钩子；没有钩子时用工具调用 |

第一半是难点，§2 说明原因。

## 2. 活跃作用域来自声明，不来自观察

一个智能体是在做 `astra-norma`，还是在回答一个纯知识问题，**无法**从工作目录、
文件类型或工具调用的形态推导出来。这三种信号都拿真实会话记录检验过，全部失效：

| 信号 | 为什么失效 |
|:--|:--|
| 工作目录 | 进程目录跨任务存活，常与当前工作无关 |
| 读过的文件 | 会话可能写入一个从未读过的仓库，也可能读很多从不碰的 |
| 写过的文件 | 只在写入之后才可见，而那次写入正是规则该约束的 |
| 工具调用形态 | 终端命令与文件编辑在任何工作里都出现 |
| 由模型做任务分类 | 为工作模型已持有的判断再加一次推理 |

这份知识只存在于一处：模型对自己在做什么的理解。所以协议请它把这份理解说出来
一次，用宿主能读的形式：

```
[norma-scope: all/dev/lang/rust]
[norma-scope: all/dev/lang/rust, all/dev/git]
```

因此 adapter **从不猜测**。它读一条声明、按词表校验、记录结果。

### 2.1 词表从哪来

模型只能命名它看得见的作用域，所以 adapter 在尚未知道声明的每一轮注入词表树。
这棵树按构造就很小——每行一个作用域路径——一旦有了声明，它就从注入里消失。

## 3. 失效行为

三种状态，各有确定结果。都不是宿主需要处理的错误。

| 状态 | 注入内容 | 日志 |
|:--|:--|:--|
| 尚未声明 | `all` 下的全部规则，加一句提示去声明 | info，每会话一次 |
| 声明中含词表外的路径 | **整条声明被拒绝**；保留上一个值 | error，指明该路径 |
| 声明被接受 | 声明的作用域对应的规则 | info，指明作用域 |

整条拒绝而不是部分接受，是有意的：部分接受在模型看来像是成功，而它静默丢掉
的那些规则，恰恰是没有人会注意到缺失的那些。

提示只出现一次。重复声明当前值的声明是空操作，不写文件。

### 3.1 声明替换，从不合并

同一会话中后一条声明**替换**前一条。模型重述作用域通常是在纠正自己，而合并会让
旧值留在那里、没有办法移除。

同一轮内，循环中途出现的声明对该轮剩余迭代生效；最终文本里的声明记录给下一轮。

## 4. 投递

| 宿主 | 机制 | 是否自动 |
|:--|:--|:--:|
| Hermes | `pre_llm_call` 上的 shell hook，返回 `{"context": ...}` | 是 |
| AH/DSH | 其提示词装配的稳定层 | 是 |
| 任何支持工具调用的宿主 | 一个 `norma` 工具，描述里刊登词表 | 否——模型自己调 |

第三行是可移植的那一行：除工具调用外不向宿主索取任何东西，而且它**失败可见**——
漏调是看得见的，而不是规则静默缺席。

shell hook 是配置，不是插件：profile 的 `config.yaml` 中 `hooks:` 块把脚本作为
子进程运行，从它的 stdout 读 JSON。完全不想用钩子的部署退回工具。

## 5. 会话状态

已声明的作用域每会话一个文件：

```
~/.local/state/norma/sessions/<session-id>.scm
```

```scheme
(session
  (schema 1)
  (session-id "20261202_115958_b27fbbbb")
  (scopes ("all/dev/lang/rust" "all/dev/git"))
  (declared-at "2026-12-02T19:10:00+08:00"))
```

文件很小且每次声明整体重写，所以存储格式用 Scheme，读写都由 Guile 负责。
adapter 把 session id 与作用域列表交给 `norma session set`，自己**不解析 Scheme**。

注入文本会写明当前作用域，模型因此能发现它已不再匹配：

```
Scope: all/dev/lang/rust, all/dev/git (declared 12m ago)
```

时长由记录中已有的 `declared-at` 算出。刻意用经过的时间而不是轮次：宿主的轮次
标识对 norma 不透明，数轮次就得再维护一个可能与记录漂移的计数器。

这一行是模型自我纠正的依据。没有它，模型无法看出声明已经过期，因为没有别的
地方报告当前值。

### 5.1 注入的内容

两种形态，取决于是否已有声明。

尚无声明：

```
[norma] No scope declared. Name the ones that apply, then continue:
[norma-scope: <path>[, <path>...]]

Vocabulary:
  all                 Principles that hold in every context
  all/dev             All development work
  all/dev/lang/rust   Rust projects
  ...
```

已有声明：

```
## Scope: all/dev/lang/rust
<rules for that scope>

## Scope: all/dev
<rules for that scope>

[norma] Scope: all/dev/lang/rust (declared 12m ago). Restate with
[norma-scope: ...] if this no longer applies.
```

词表只在「尚无声明」的形态里列出。一旦有了声明，模型已经命名过自己的作用域，
每轮重复整棵树等于把上下文花在它刚用过的清单上。

末行始终写明当前作用域与其时长，这是过期声明唯一可见的地方。

声明了却没有贡献任何规则的作用域，会在末行中被点名：

```
[norma] Scope: all/writing, all/dev/git (declared 4m ago).
        No rules for all/writing. Restate with [norma-scope: ...] to correct this.
```

没有这句话，两种情况在模型看来完全一样——声明了一个有规则的作用域，和声明了一个
没有规则的——因为两者都只产出 `## Scope: all` 一段。**一个什么都没改变的声明必须
说出来**，否则模型会一直以为它生效了。

这一点在父节点上最要紧。后代从不自动拉取，所以当所有规则都在 `all/writing/doc`
下时，声明 `all/writing` 除根规则外一无所获。点名这个空作用域，才是告诉模型它的
声明粒度太粗的那句话。

## 6. 要求

- 每轮调用前重新求值，不缓存过期结果
- 注入内容稳定可复现，否则提示缓存无法命中
- 单次失败不影响宿主启动
- 输出顺序遵循规格 §6，绝不依赖哈希序遍历

## 7. 路径解析

```
environment variable (when set) > in-deployment default > recommended shared path (never automatic)
```

| 部署形态 | 默认路径 |
|:--|:--|
| 根 profile（如 Hermes） | `~/.hermes/norma/` |
| 独立 profile 目录的方案 | `<profile dir>/norma/` |
| 推荐（跨智能体共享） | `~/.agents/norma/` — **需显式设定，不自动回退** |

推荐路径不设为默认，是为了让共享成为一个明确的选择：默认情形下各智能体互不干扰，
避免一处修改意外影响全部。

## 8. 实现 checklist

- [ ] 从循环中途文本与最终文本两处读取声明
- [ ] 声明含词表外路径时整条拒绝，保留上一个值
- [ ] 尚无声明时注入词表树
- [ ] 每会话只提示声明一次，不是每轮
- [ ] 注入文本写明当前作用域
- [ ] 会话状态经 Guile 读写，adapter 不解析 Scheme
- [ ] 单文件校验失败不中断宿主
- [ ] 日志记录声明、拒绝、词表描述覆盖
