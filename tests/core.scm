;;; Contract tests for the core.
;;;
;;; Each block names the requirement it exercises. Run with:
;;;   make test

(use-modules (ice-9 match)
             (ice-9 regex)
             (srfi srfi-1)
             (srfi srfi-13))

(use-modules (norma))

(define failures 0)
(define checks 0)

(define (check name expected actual)
  (set! checks (+ checks 1))
  (unless (equal? expected actual)
    (set! failures (+ failures 1))
    (format (current-error-port) "FAIL ~a~%  expected: ~s~%  actual:   ~s~%"
            name expected actual)))

(define (check-true name value)
  (check name #t (and value #t)))

(define (without alist key)
  "ALIST without the entry named KEY."
  (filter (lambda (entry) (not (eq? (car entry) key))) alist))

;;; ------------------------------------------------------------------
;;; SPEC §3.1 — a single root, path-shaped nodes
;;; ------------------------------------------------------------------

(let ((v (read-vocabulary "examples/SCOPES.scm")))
  (check "root exists" "跨领域通用的原则" (assoc-ref v "all"))
  (check "nested path" "Rust 项目" (assoc-ref v "all/dev/lang/rust"))
  (check "autumn path" "版本控制" (assoc-ref v "all/dev/git"))
  (check "every node registered" 14 (length v)))

;;; ------------------------------------------------------------------
;;; SPEC §3.2 — a rule is injected when its scope is an ancestor
;;; ------------------------------------------------------------------

(check-true "self matches" (prefix-of? "all/dev/lang/rust" "all/dev/lang/rust"))
(check-true "ancestor matches" (prefix-of? "all/dev" "all/dev/lang/rust"))
(check-true "root matches" (prefix-of? "all" "all/dev/lang/rust"))
(check "sibling does not match" #f
       (prefix-of? "all/dev/lang/python" "all/dev/lang/rust"))
(check "descendant is not pulled" #f
       (prefix-of? "all/dev/lang/rust/unsafe" "all/dev/lang/rust"))
(check "prefix without boundary does not match" #f
       (prefix-of? "all/dev/lang/ru" "all/dev/lang/rust"))

;;; ------------------------------------------------------------------
;;; SPEC §3.2 — the root is always active
;;; ------------------------------------------------------------------

(let* ((root-rule (list (cons 'path "r") (cons 'scopes '("all"))
                        (cons 'id "integrity.one") (cons 'level "must")
                        (cons 'body "[MUST] one")))
       (dev-rule (list (cons 'path "d") (cons 'scopes '("all/dev"))
                       (cons 'id "dev.two") (cons 'level "should")
                       (cons 'body "[SHOULD] two")))
       (rules (list root-rule dev-rule)))
  (check "empty active keeps only the root rule"
         "## Scope: all\n[MUST] one"
         (render-for-scopes rules '()))
  (check-true "active dev adds the dev rule"
              (string-contains (render-for-scopes rules '("all/dev")) "[SHOULD] two")))

;;; ------------------------------------------------------------------
;;; SPEC §3.3 — several scopes mean or; everything matched is injected
;;; ------------------------------------------------------------------

(let ((rule (list (cons 'path "x") (cons 'scopes '("all/dev/lang/rust" "all/dev/lang/python"))
                  (cons 'id "rust.contract") (cons 'level "must") (cons 'body "[MUST] shared"))))
  (check-true "rust matches" (rule-scope-for rule '("all/dev/lang/rust")))
  (check-true "python matches" (rule-scope-for rule '("all/dev/lang/python")))
  (check "neither matches" #f (rule-scope-for rule '("all/writing")))
  (check "a shared rule appears once" 1
         (length (select-principles (list rule) (list "all/dev/lang/rust" "all/dev/lang/python")))))

;;; ------------------------------------------------------------------
;;; SPEC §6 — ordering: deeper scope first, then id in byte order
;;; ------------------------------------------------------------------

(let* ((rules (list (list (cons 'scopes '("all/dev")) (cons 'id "dev.b")
                           (cons 'body "B"))
                    (list (cons 'scopes '("all/dev")) (cons 'id "dev.a")
                          (cons 'body "A"))
                    (list (cons 'scopes '("all/dev/lang/rust")) (cons 'id "rust.z")
                          (cons 'body "Z"))))
       (rendered (render-for-scopes rules '("all/dev/lang/rust"))))
  (check-true "deeper scope renders first"
              (< (string-contains rendered "Z") (string-contains rendered "A")))
  (check-true "same depth orders by id"
              (< (string-contains rendered "A") (string-contains rendered "B"))))

;;; ------------------------------------------------------------------
;;; FORMAT §1.2 — frontmatter fields
;;; ------------------------------------------------------------------

(let ((rule (read-principle "examples/principles/git-commit.md")))
  (check "scopes parsed" '("all/dev/git") (assoc-ref rule 'scopes))
  (check "id parsed" "git.commit-identity" (assoc-ref rule 'id))
  (check "level parsed" "must" (assoc-ref rule 'level))
  (check-true "body carries the rule" (string-contains (assoc-ref rule 'body) "[MUST]")))

;;; ------------------------------------------------------------------
;;; FORMAT §3.1 — hard failures
;;; ------------------------------------------------------------------

(let* ((v (read-vocabulary "examples/SCOPES.scm"))
       (good (list (cons 'path "p") (cons 'scopes '("all/dev/git"))
                   (cons 'id "git.x") (cons 'level "must") (cons 'body "text"))))
  (check "a conforming rule passes" '() (car (check-principle good v '())))

  (check "unknown scope is rejected" #t
         (pair? (car (check-principle
                      (cons (cons 'scopes '("all/nope")) (without good 'scopes))
                      v '()))))
  (check "missing id is rejected" 1
         (length (car (check-principle
                       (cons (cons 'id #f) (without good 'id)) v '()))))
  (check "bad level is rejected" 1
         (length (car (check-principle
                       (cons (cons 'level "high") (without good 'level)) v '()))))
  (check "first segment absent from scopes is rejected" 1
         (length (car (check-principle
                       (cons (cons 'id "rust.x") (without good 'id)) v '()))))
  (check "empty body is rejected" 1
         (length (car (check-principle
                       (cons (cons 'body "  ") (without good 'body)) v '()))))
  (check "uppercase id is rejected" #t
         (pair? (car (check-principle
                      (cons (cons 'id "Git.x") (without good 'id)) v '())))))

;;; ------------------------------------------------------------------
;;; FORMAT §3.2 — warnings do not block
;;; ------------------------------------------------------------------

(let* ((v (read-vocabulary "examples/SCOPES.scm"))
       (repeated (list (cons 'path "p") (cons 'scopes '("all/dev/git" "all/dev/git"))
                       (cons 'id "git.x") (cons 'level "must") (cons 'body "text")))
       (result (check-principle repeated v '())))
  (check "repeated scope passes" '() (car result))
  (check-true "repeated scope warns" (pair? (cdr result))))

;;; ------------------------------------------------------------------
;;; FORMAT §3.1 #8 — id unique per scope
;;; ------------------------------------------------------------------

(let* ((v (read-vocabulary "examples/SCOPES.scm"))
       (rule (list (cons 'path "p") (cons 'scopes '("all/dev/git"))
                   (cons 'id "git.x") (cons 'level "must") (cons 'body "text")))
       (seen (list (cons "all/dev/git\tgit.x" #t))))
  (check "a duplicate id under one scope is rejected" 1
         (length (car (check-principle rule v seen)))))

;;; ------------------------------------------------------------------
;;; SPEC §4 — merging a local vocabulary over the master
;;; ------------------------------------------------------------------

(let* ((master (read-vocabulary "examples/SCOPES.scm"))
       (local (list (cons "all" "overridden")
                    (cons "all/dev/container/oci" "OCI images")))
       (merged (call-with-values (lambda () (merge-vocabularies master local)) cons)))
  (check "override applies" "overridden" (assoc-ref (car merged) "all"))
  (check "addition applies" "OCI images" (assoc-ref (car merged) "all/dev/container/oci"))
  (check "override reported" '("all") (cdr merged)))

;;; ------------------------------------------------------------------

(format #t "~a checks, ~a failure(s)~%" checks failures)
(exit (if (zero? failures) 0 1))
