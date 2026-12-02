# 格式

[English](FORMAT.md) | 中文

> 两个文件：`PRINCIPLES.md`（规则）与 `SCOPES.scm`（词表）。
> 本文是它们的权威定义；机制见 [`SPEC.md`](SPEC.md)。

---

## 1. PRINCIPLES.md

### 1.1 结构

YAML frontmatter + Markdown 正文。

```markdown
---
scopes:
  - all/dev/git
id: git.commit-identity
level: must
---

[MUST] Verify the repository's user.name, user.email and signingkey before committing.
[MUST] Never commit under an agent identity.

[SHOULD] Write the commit message as what the change does, not which files it touched.
```

### 1.2 字段

| 字段 | 必填 | 取值 | 变更性质 |
|:--|:--:|:--|:--|
| `scopes` | ✅ | 词表路径，一个或多个 | 生效范围变化 |
| `id` | ✅ | `<scope 末段>.<topic>` | 身份与排序位置变化 |
| `level` | ✅ | `must` / `should` / `may` / `unspecified` | 整体义务变化 |

#### `scopes`

- 必须是 `SCOPES.scm` 中存在的路径
- 多个值语义为**或**：任一命中即注入
- 同一文件内不得重复（重复输出警告）

#### `id`

形态：`<scope 末段>.<topic>`，例如 `git.commit-identity`、`rust.unsafe-policy`。

字符集沿用 Linux 路径惯例：

```
^[a-z0-9]+(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*)*$
```

- 只允许 `a-z` `0-9` `-`，段间用 `.`
- 禁止大写、空格、下划线、非 ASCII、段首尾的 `-`
- 仅存在于 frontmatter，**正文中不出现**

**首节约束**：`id` 第一节必须 ∈ 本文件 `scopes` 的末段集合。

| scopes | id | 结果 |
|:--|:--|:--|
| `[all/dev/git]` | `git.commit-identity` | ✅ |
| `[all/dev/lang/rust]` | `rust.unsafe-policy` | ✅ |
| `[all/dev/lang/rust]` | `git.commit-identity` | ❌ 首节不在 scopes |
| `[all/dev/git, all/dev/lang/rust]` | `git.commit-identity` | ✅ 匹配任一 |

多作用域文件的 id 只能反映其中一个，这是刻意取舍：id 只负责排序与身份，
不承担归属表达——归属由 `scopes` 完整表达。

**唯一性**：加载身份是 `(scope, id)`。同一 `id` 可以出现在不同 scope 下。

**改 `id` 是行为变更**：它会改变排序位置，并在审计记录中表现为一条规则消失、
另一条出现。因此改 id 应当经过人工判断（用户、审计或 RSI），不能作为编辑副产物。

#### `level`

描述**整份文件作为整体**的遵守义务，不钳制条目措辞。

| 值 | 含义 | 作者判断 |
|:--|:--|:--|
| `must` | 整体强制 | 我确信必须遵守 |
| `should` | 整体推荐 | 我确信应当遵守 |
| `may` | 整体可选 | 我确信只是可选 |
| `unspecified` | 未指定 | 我说不好它有多重要 |

**`unspecified` 是本项目的扩展。** RFC 2119 定义的关键词只有
`MUST` / `MUST NOT` / `REQUIRED` / `SHALL` / `SHALL NOT` / `SHOULD` /
`SHOULD NOT` / `RECOMMENDED` / `MAY` / `OPTIONAL`，全部施加某种义务，没有
"不施加"的档——RFC 把"不使用关键词"当作表达无要求的方式。本项目把这一状态
显式化，专用于文档级，使"忘了填写"能被校验捕获，而不是被静默解读为"不重要"。

**`level` 与条目关键词不要求一致。** 一份 `must` 文件内部可以包含按条件分支
适用的条目，也可以有 `[MAY]` 条目——同一份规范里，"自有项目"与"上游项目"
适用不同条目，两者都是整体必须遵守的。这种情况合理，因此不做一致性校验。

### 1.3 正文

条目或板块**前**用 RFC 2119 大写关键词标注义务强度：

```markdown
[MUST] Verify the repository's user.name, user.email and signingkey.

### Upstream projects

[MAY] When contributing upstream, follow the commit conventions declared in the upstream CONTRIBUTING file.
```

| 关键词 | 强度 |
|:--|:--|
| `MUST` / `MUST NOT` / `REQUIRED` / `SHALL` / `SHALL NOT` | 不可违反 |
| `SHOULD` / `SHOULD NOT` / `RECOMMENDED` | 偏离需有理由并权衡后果 |
| `MAY` / `OPTIONAL` | 可选 |

- 只认**全大写**（RFC 8174：小写形式按普通英语理解）
- 标注可以作用于单个条目，也可以作用于一个板块（`###` 标题下统一声明）
- 中文正文不另设关键词，沿用英文大写

正文写作要求：

| 要求 | 理由 |
|:--|:--|
| 祈使句 + 理由 | 让人知道做什么与为什么 |
| 判据前置 | 读者能当场判断适用与否 |
| 给反例 | 正例常被误读，反例划定边界 |
| 声明不适用的情况 | 防止规则被过度泛化 |
| 剔除不改变动作的内容 | 沿革与感想会淹没真正的规则 |

判据：**读完这一段，下一次执行会不会不一样？** 不会就该删。

## 2. SCOPES.scm

### 2.1 形态

嵌套的 s-expression 树。每个节点是 `(路径段 "说明")`，子节点嵌套其中。

```scheme
;; SCOPES.scm — scope master copy
(all "Principles that hold in every context"
  (dev "All development work"
    (lang "Programming languages"
      (rust "Rust projects")
      (python "Python projects")
      (csharp "C# projects"))
    (git "Version control")
    (container "Containers and images"))
  (writing "Documents and writing"
    (doc "Technical documentation")
    (presentation "Presentations"))
  (ops "Operations and infrastructure"
    (network "Networking")
    (credential "Credential management")))
```

- 单根 `all`
- 路径由嵌套位置决定，不由节点内字符串重复表达
- 引用时用点分路径：`all/dev/lang/rust`

### 2.2 母版与本地

| 文件 | 归属 | 可写 |
|:--|:--|:--|
| `SCOPES.scm` | 随程序发布 | ❌ 只读 |
| `SCOPES.local.scm` | 部署侧 | ✅ |

合并：母版 ∪ 本地。

| 情形 | 行为 |
|:--|:--|
| 本地新增节点 | 生效 |
| 本地声明母版已有路径 | 本地描述覆盖母版，输出 **info** 级日志 |
| 本地想移除节点 | 不支持；其下无规则即无输出，效果等同于禁用 |

允许覆盖描述是因为描述只服务阅读；真正决定行为的是路径是否存在。

### 2.3 说明文字

每个节点 SHOULD 带一句说明。缺失输出警告，不阻塞。

说明是节点唯一的自解释手段——不加日期字段、不加理由字段，变更历史归 git。
这与"文档不写 changelog"是同一条纪律。

### 2.4 结构保证

- 嵌套结构使**环在形式上不可能**，不需要环检测
- 仍需检查同一路径是否重复出现

## 3. 校验

### 3.1 硬失败

单文件硬失败 → 跳过该文件、写日志、宿主继续运行；`norma check` 下非零退出。

| # | 校验 |
|:--:|:--|
| 1 | frontmatter 可解析 |
| 2 | `scopes` 存在且非空 |
| 3 | `id` 存在 |
| 4 | `level` 存在且值 ∈ 四档 |
| 5 | 每个 scope 均存在于词表 |
| 6 | `id` 匹配命名正则 |
| 7 | `id` 首节 ∈ 本文件 scopes 的末段集合 |
| 8 | 同 scope 内 `id` 不重复 |
| 9 | 正文非空 |
| 10 | 词表同一路径不重复 |
| 11 | 双向验证：首节在 scopes 内 ∧ 每个 scope 在词表内 |

### 3.2 警告

| 项 | 输出 |
|:--|:--|
| 同文件 `scopes` 重复 | 警告 |
| 词表节点缺说明文字 | 警告 |
| `id` 总长 > 64 | 警告（id 只做身份，主题描述属于正文） |
| 文件可达性 / 符号链接环 | 警告（为多路径部署预备） |
| 本地覆盖母版描述 | **info** |

### 3.3 明确不做

| 项 | 原因 |
|:--|:--|
| `level` 与条目关键词的一致性 | 上游例外等情况是合理的，机器无法判断 |
| 规则质量、措辞好坏 | 属于审计与评审 |
| scope 划分是否合理 | 属于设计判断 |
| 规则语义重复或冲突 | 不可由格式判定 |

## 4. 会话记录

adapter 把一个会话中智能体已声明的作用域存下来。记录很小，每次声明整体重写，
所以存储格式用 Scheme，读写都由 Guile 负责；adapter 从不解析它。

位置：

```
<plugin data root>/norma/sessions/<session-id>.scm
```

插件数据根是宿主为插件状态提供的可写目录——Hermes 上是 `plugin_data_dir()`，
AH/DSH 上是 `ctx.storageDomain`。完整布局见 INTEGRATION §5；本记录是其中唯一
由宿主拥有的部分。

形状：

```scheme
(session
  (schema 1)
  (session-id "20261202_115958_b27fbbbb")
  (scopes ("all/dev/lang/rust" "all/dev/git"))
  (declared-at "2026-12-02T19:10:00+08:00"))
```

| 字段 | 必填 | 含义 |
|:--|:--:|:--|
| `schema` | ✅ | 记录格式版本；本文对应 `1` |
| `session-id` | ✅ | 宿主的会话标识，对 norma 不透明 |
| `scopes` | ✅ | 已声明的作用域路径，按声明顺序；可为空 |
| `declared-at` | ✅ | 最后一次被接受的声明的时间戳，ISO 8601 |

规则：

- **文档头与字段不同名。** `session` 是文档，`scopes` 是字段；只有一条作用域的
  记录仍须读作集合而不是单值。按列表长度判断的读者会把单元素集合读成空集合。
- **`scopes` 有序。** 保留声明顺序；渲染时按深度排序，因此记录本身不必排。
- **空的 `scopes` 是合法值**，含义是尚未声明。
- **写入是原子的。** 先序列化、再经读者读回验证、最后替换文件。能写出自己读者
  拒绝的文档的写入器，会把一次坏写变成下一次运行时的崩溃，而那时没人在看。
- **被拒绝的声明不写文件。** 上一条记录原样保留。

## 5. 完整示例

```markdown
---
scopes:
  - all/dev/git
id: git.commit-identity
level: must
---

[MUST] Verify the repository's `user.name`, `user.email` and `signingkey`.

The three must agree. A signature shown as `Unverified` usually means
`user.email` does not match the GPG key's uid — check those two before
suspecting the key.

[MUST] Never commit under a tool or automation identity.

Commit identity is attribution evidence. A non-human identity makes the history
untraceable to a responsible person, and once pushed it is hard to correct
cleanly.

### Upstream projects

[MAY] Follow the commit conventions declared in the upstream `CONTRIBUTING`
file when contributing upstream.
```
