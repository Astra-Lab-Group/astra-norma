;; SCOPES.scm — 示例词表
;;
;; 每个节点：(段名 "说明")
;; 路径由嵌套位置决定，引用时写点分路径，例如 all/dev/lang/rust

(all "跨领域通用的原则"
  (dev "所有开发工作"
    (lang "编程语言相关"
      (rust "Rust 项目")
      (python "Python 项目")
      (csharp "C# 项目"))
    (git "版本控制")
    (container "容器与镜像"))
  (writing "文档与写作"
    (doc "技术文档")
    (presentation "演示与汇报"))
  (ops "运维与基础设施"
    (network "网络")
    (credential "凭据管理")))
