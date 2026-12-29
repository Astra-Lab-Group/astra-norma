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

`AH` 指 Astra Harness——我们正在开发的发行版；`DSH` 指 DeepSeek Harness，是它的上游。
两者共享同一提示词装配层，因此本表把它们当作同一个宿主。

| 宿主 | 机制 | 是否自动 |
|:--|:--|:--:|
| Hermes | `pre_llm_call` 上的 shell hook，返回 `{"context": ...}` | 是 |
| AH/DSH | 其提示词装配的稳定层 | 是 |
| 任何支持工具调用的宿主 | 一个 `norma` 工具，描述里刊登词表 | 否——模型自己调 |

第三行是可移植的那一行：除工具调用外不向宿主索取任何东西，而且它**失败可见**——
漏调是看得见的，而不是规则静默缺席。

shell hook 是配置，不是插件：profile 的 `config.yaml` 中 `hooks:` 块把脚本作为
子进程运行，从它的 stdout 读 JSON。完全不想用钩子的部署退回工具。

## 5. 目录布局

norma 保存三类数据，每一类只有一个标准位置。宿主的插件数据根，是宿主保证不会被
自身更新破坏的唯一可写位置，所以 norma 拥有的一切都放在它下面，以 norma 命名，
按用途分开：

```
<plugin data root>/norma/
├── scope/         the vocabulary
├── principle/     rule files, searched recursively
└── sessions/      one declaration record per session
```

| 宿主 | 插件数据根 |
|:--|:--|
| Hermes | `<hermes home>/plugin-data/`，即 `plugin_data_dir()` 的根 |
| AH/DSH | `~/.dsh/storages/`，经 `ctx.storageDomain` 到达 |

宿主可能把根以 API 而非路径的形式暴露；目录形状仍然成立，因为那个 API 解析到的
就是这个形状。

### 5.1 规则共享，状态不共享

`scope/` 与 `principle/` 装的是用户资产：手写、评审、进版本控制。`sessions/` 装的
是宿主的运行时状态，离开产生它的那个会话即无意义。

一台机器跑多个智能体时，共用一套规则是有益的，所以前两者的推荐位置是一个在所有
部署之外的共享目录：

```
~/.agents/astra-norma/
├── scope/
└── principle/
```

默认值是插件数据根，因此一个部署不做任何配置就能用。把 `NORMA_DIR` 指向
`~/.agents/astra-norma` 是一个显式的共享选择，而这个选择从不隐式发生——一个智能体的
修改不得静默改变另一个的规则。

`sessions/` 从不共享：它绑定一个宿主与一个会话标识。

### 5.2 `principle/` 之内

该目录**递归**查找，每个 `.md` 文件都是候选规则文件。目录结构不承载任何语义：
一条规则的身份是它的 `scope` 加 `id`，因此用户可以按主题、按团队、按作者组织，
也可以完全平铺。

有两个名字刻意在这个约定之外：

| 名字 | 角色 |
|:--|:--|
| `PRINCIPLES.md` | 对外接口：其他工具读取的固定名字 |
| `PRINCIPLES.local.md` | 该接口的私有半边 |

它们位于 `principle/` 旁边，而不是里面。当其中一个出现在 `principle/` **内部**
时，它仍会被加载——拒绝它会打断一个本来就把它当规则文件用的用户——同时输出一条
点名重叠的警告：

```
warning: principle/PRINCIPLES.md is loaded as a rule file; this name is the
external interface and normally sits beside principle/, not inside it.
```

没有 frontmatter 的 `.md` 会被跳过并输出 info 行，而不是被拒绝。一个目录里放一份
说明自己组织方式的 `README.md` 是合理的。

## 6. 会话状态

已声明的作用域每会话一个文件：

```
<plugin data root>/norma/sessions/<session-id>.scm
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

### 6.1 注入的内容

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

## 7. 要求

- 每轮调用前重新求值，不缓存过期结果
- 注入内容稳定可复现，否则提示缓存无法命中
- 单次失败不影响宿主启动
- 输出顺序遵循规格 §6，绝不依赖哈希序遍历

## 8. 宿主适配器

存在两个适配器。它们共用核心，只在三处不同：提示词多久装配一次、哪个事件携带模型
的文本、运行时状态写到哪里。

| | Hermes | AH/DSH |
|:--|:--|:--|
| 注入 | `pre_llm_call` 返回 `{"context": ...}` | `systemPrompt.section({text: fn})` |
| 装配频率 | 每轮一次 | **每个模型步一次** |
| 声明来源 | `on_interim_message`、`post_llm_call` | `session/event` → `assistant/message` |
| 运行时状态 | `plugin_data_dir("norma")` | `ctx.storageDomain` |
| 隔离 | `session_id` | `agent` 及其 `scope` |
| 语言 | Python shell hook | TypeScript Cordis 插件 |

频率差异是有后果的。Hermes 每轮装配一次，所以轮中途做出的声明需要第二个事件
——`on_interim_message`——才能在本轮结束前落地。DSH 每一步装配一次，并且每一步都
追加一个 `assistant/message` 事件，所以声明在下一步就可见，不需要任何补偿机制。

### 8.1 Hermes

两个 shell hook 脚本，在 profile 的 `config.yaml` 中声明：

```yaml
hooks:
  pre_llm_call:
    - command: "<astra-norma>/adapters/hermes/norma-inject.py"
      timeout: 10
  on_interim_message:
    - command: "<astra-norma>/adapters/hermes/norma-scope.py"
      timeout: 10
  post_llm_call:
    - command: "<astra-norma>/adapters/hermes/norma-scope.py"
      timeout: 10
```

shell hook 是配置而非插件安装：`hermes hooks list` 能看到它们，每条命令首次运行时
询问一次同意。

状态写在 `plugin_data_dir("norma")` 下。shell hook 作为子进程运行，调不到那个函数，
因此它从 `HERMES_HOME` 解析同一个路径；两者必须一致，而 CLI 拥有全部读写。

### 8.2 AH/DSH

一个 Cordis 插件按 agent 注册一段提示词：

```ts
agent.ctx.inject(['systemPrompt'], (scope) => {
  scope.systemPrompt.section({
    name: 'norma:principles',
    order: scope.systemPrompt.getSectionOrder('NORMA_PRINCIPLES'),
    interpolate: false,
    text: () => renderFor(agent),
  })
})
```

`text` 是一个函数，所以每次装配都会执行，没有需要失效的缓存。`interpolate: false`
防止规则里的 `{{…}}` 被当成提示词变量。

声明经会话事件流到达：

```ts
ctx.on('session/event', (session, event) => {
  if (event.type !== 'assistant/message') return
  const text = event.data.message.content
    .flatMap(block => (block.type === 'text' ? [block.text] : []))
    .join('')
  // the same `[norma-scope: …]` protocol the Hermes adapter reads
})
```

每一步在它的工具调用执行前都会追加一个 `assistant/message` 事件，因此声明在下次
装配之前落地。

状态位于宿主的插件数据根之下，**CLI 是它唯一的写入者**：适配器传入
`NORMA_PLUGIN_DATA`，自己从不碰记录。`storageDomain` 不是本插件的依赖——一个声明
了却从不读取的值，会让宿主等待一个适配器并不使用的服务，而子进程本来也够不到那个
API。

根是宿主的，所以它的路径、profile 绑定与后端仍由宿主决定；norma 只在其中命名一个
子目录。

### 8.3 适配器包

DSH 适配器是本仓库内的一个包，位于 `adapters/dsh/`，因为它是同一个项目的一个部件，
而不是一个独立产品：

```
adapters/
├── hermes/          shell-hook scripts (Python)
└── dsh/             Cordis plugin (TypeScript)
    ├── package.json
    ├── tsconfig.json
    └── src/index.ts
```

装进一个 profile：

```sh
dsh plugin --profile <name> add file:<astra-norma>/adapters/dsh
```

插件**不得**做三件事：

| 不得 | 原因 |
|:--|:--|
| 重新实现作用域匹配 | 核心是唯一实现；两份必然漂移 |
| 缓存渲染结果 | 宿主每步装配；陈旧缓冲正好抵消这个设计的意义 |
| 让装配失败 | 缺词表或规则不可读时必须退到根规则，而不是把提示词弄坏 |

适配器通过 shell 调 CLI，命令面与 Hermes 适配器相同。`guile` 缺失时每个进程只报
一次，并按「无声明」处理——该会话于是拿到根规则，与从未声明过的会话结果相同。

## 9. 实现 checklist

- [ ] 从循环中途文本与最终文本两处读取声明
- [ ] 声明含词表外路径时整条拒绝，保留上一个值
- [ ] 尚无声明时注入词表树
- [ ] 每会话只提示声明一次，不是每轮
- [ ] 注入文本写明当前作用域
- [ ] 会话状态经 Guile 读写，adapter 不解析 Scheme
- [ ] 单文件校验失败不中断宿主
- [ ] 日志记录声明、拒绝、词表描述覆盖
