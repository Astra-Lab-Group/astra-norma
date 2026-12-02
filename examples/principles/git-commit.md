---
scopes:
  - all/dev/git
id: git.commit-identity
level: must
---

[MUST] 提交前核对仓库的 `user.name`、`user.email` 与 `signingkey`。

三者必须一致。签名显示 `Unverified` 多是 `user.email` 与 GPG key 的 uid
不匹配，而不是签名本身失败——先核对这两处，再怀疑密钥。

[MUST] 绝不使用工具或自动化身份提交。

提交身份是归属证据。用非人类身份提交会让历史无法追溯责任人，
而且一旦推送就难以干净修正。

### 向上游提交时

[MAY] 提交信息遵循上游 `CONTRIBUTING` 声明的惯例，即使与本仓库的约定不同。

这一条不降低整体义务：无论遵循哪一套惯例，上面两条都仍然成立。
