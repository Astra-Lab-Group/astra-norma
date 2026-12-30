;;; eutopia-norma — principles contributed, never assembled.
;;;
;;; Written from docs/reference/norma.md.
;;;
;;; This component contributes the principles a session's declared scopes select. Which
;;; principles apply, and how they render, belong to the shared core — the `(norma)` module
;;; this repository also publishes — so that a principle written for one host is a principle
;;; the others can deliver. This module only decides what goes into the context and hands it
;;; over. It does not build a prompt: the assembler is the only thing that does, and a second
;;; assembler would be a second answer to what the prompt is.
;;;
;;; The contribution is two parts, and where each goes is the point. A prompt cache matches a
;;; prefix, and the prefix runs from the first token of the prompt through every message that
;;; came before. Text that changes during a session therefore cannot sit in the prompt at all:
;;; changing it would make everything after it a different prefix, the whole conversation
;;; included. So the part that does not change — the root's principles, which change only when
;;; the principles do — goes in the prompt, and the part that follows a declaration goes in
;;; the turn, after everything it could invalidate.

(define-module (eutopia norma)
  #:use-module (srfi srfi-1)
  #:use-module (srfi srfi-13)
  #:use-module (ice-9 ftw)
  #:use-module (ice-9 textual-ports)
  #:use-module (norma)
  #:use-module (session)
  #:export (component-provides component-version component-config
            norma-service norma-effect-body norma-load
            norma-sections norma-turn-text norma-contribute norma-contributed))

;;; A position in the assembler's ordering: a lower position appears earlier. The root's
;;; principles are the only part stable enough to be worth placing.
(define %principles-position 20)

(define (norma-sections rules vocabulary scopes)
  "What belongs in the prompt, as sections: (name position text) each. With no declaration
the vocabulary tree is contributed instead. Nothing here changes while the session runs."
  (cond
   ((not vocabulary) '())
   ((null? scopes)
    (list (list 'norma-vocabulary %principles-position (render-vocabulary vocabulary))))
   (else
    (list (list 'norma-principles %principles-position
                (render-principles (select-principles rules '("all"))))))))

(define (norma-turn-text rules scopes)
  "What belongs in the current turn: the principles the declared scopes select, without the
root's. The root is always active, so it is in the prompt already; sending it again would pay
for the same text on every turn."
  (if (or (null? scopes) (null? rules))
      ""
      (let ((selected (select-principles rules scopes)))
        (if (null? selected)
            ""
            (render-principles
             (filter (lambda (pair) (not (string=? (car pair) "all"))) selected))))))

;;; A file is accepted whole or refused whole: one that fails its check stops the load, so a
;;; deployment learns a principle is wrong rather than running with the ones that parsed.
;;; `file-is-directory?` exists in this Guile and `file-is-regular?` does not, so the other
;;; half of the pair is asked of `stat` instead of guessed at.
(define (regular-file? path)
  (catch #t
    (lambda () (eq? (stat:type (stat path)) 'regular))
    (lambda (key . args) #f)))

(define (markdown-files directory)
  (if (not (file-exists? directory))
      '()
      (let loop ((pending (list directory)) (found '()))
        (if (null? pending)
            (reverse found)
            (let* ((current (car pending))
                   (entries (catch #t (lambda () (scandir current)) (lambda _ '())))
                   (paths (map (lambda (name) (string-append current "/" name))
                               (filter (lambda (name) (not (member name '("." ".."))))
                                       entries))))
              (loop (append (cdr pending) (filter (lambda (p) (file-is-directory? p)) paths))
                    (append (reverse (filter (lambda (p)
                                               (and (regular-file? p)
                                                    (string-suffix? ".md" p)))
                                             paths))
                            found)))))))

(define (has-frontmatter? path)
  "Whether PATH starts with a frontmatter block.

   A directory under the principles root may hold a README explaining how it is organised.
   A file is a rule because it declares one, not because it ends in `.md`: the CLI's own
   loader already filters by frontmatter, and a component that read every markdown file
   aborted the whole load on a README (`scopes: missing or empty`)."
  (catch #t
    (lambda ()
      (let* ((text (call-with-input-file path get-string-all))
             (first (car (string-split text #\newline))))
        (string=? (string-trim-right first) "---")))
    (lambda (key . args) #f)))

(define (principle-files directory)
  "The markdown files under DIRECTORY that are rules: those that carry frontmatter."
  (filter has-frontmatter? (markdown-files directory)))

(define (norma-load directory vocabulary)
  "Read and check every principle under DIRECTORY."
  (let* ((rules (map read-principle (principle-files directory)))
         (depth-table '()))
    (for-each (lambda (rule)
                (let ((failures (car (check-principle rule vocabulary depth-table))))
                  (unless (null? failures)
                    (error "norma: a principle failed its check"
                           (assq-ref rule 'path) failures))))
              rules)
    rules))

;;; ---------------------------------------------------------------------------
;;; Vocabulary: the master file and a deployment's overlay
;;; ---------------------------------------------------------------------------

(define (local-vocabulary-path vocabulary-path)
  "The deployment's overlay beside the master vocabulary: `SCOPES.local.scm` in the same
   directory. SPEC.md §Vocabulary says a deployment layers its own scopes over the master
   file; a vocabulary read without the overlay silently drops every scope the deployment
   added."
  (let* ((dir (dirname vocabulary-path))
         (local (string-append dir "/SCOPES.local.scm")))
    (and (file-exists? local) local)))

(define (read-vocabulary-with-overlay vocabulary-path)
  "Read the master vocabulary at VOCABULARY-PATH, merging `SCOPES.local.scm` over it when
   one sits beside it. Answers the merged alist."
  (let ((master (read-vocabulary vocabulary-path))
        (local-path (local-vocabulary-path vocabulary-path)))
    (if (not local-path)
        master
        (call-with-values
            (lambda ()
              (merge-vocabularies master (read-vocabulary-file local-path)))
          (lambda (merged overrides) merged)))))

;;; ---------------------------------------------------------------------------
;;; The component
;;; ---------------------------------------------------------------------------

(define (norma-service rules vocabulary)
  "What a consumer of this component may call. The scopes are passed per call: a declaration
can change between turns, and the turn text follows it."
  (list 'service
        (cons 'sections (lambda (scopes) (norma-sections rules vocabulary scopes)))
        (cons 'turn (lambda (scopes) (norma-turn-text rules scopes)))
        (cons 'scopes
              (lambda (session-id)
                (get-scopes (session-path (if (symbol? session-id)
                                              (symbol->string session-id)
                                              session-id)))))))

(define (field fields key)
  (let ((pair (and (list? fields) (assq key fields))))
    (and pair (cadr pair))))

;;; The context is reached by name, not by import: this module is loaded into a harness that
;;; already carries cordis, and a compile-time import would make every repository that tests
;;; norma carry the harness too.
(define (provide-into-context! ctx key value)
  (let ((module (resolve-module '(eutopia cordis) #:ensure #f)))
    (unless module
      (error "norma: no (eutopia cordis) to provide into"))
    ((module-ref module 'ctx-provide) ctx key value)))

(define (norma-effect-body ctx config)
  "The component's effect body. The principles are read once: re-reading them per turn would
change the prompt for a reason the model cannot see, and a prompt that changes is a prefix a
cache cannot match. A deployment that names neither path carries no principle layer."
  (let* ((vocabulary-path (or (field config 'vocabulary) (getenv "NORMA_SCOPES")))
         (directory (or (field config 'principles) (getenv "NORMA_PRINCIPLES")))
         (vocabulary (and vocabulary-path (file-exists? vocabulary-path)
                          (read-vocabulary-with-overlay vocabulary-path)))
         (rules (and vocabulary directory (norma-load directory vocabulary))))
    (provide-into-context! ctx 'eutopia-norma (norma-service rules vocabulary))
    (list 'provided 'eutopia-norma)))

;;; ---------------------------------------------------------------------------
;;; The contract, as the assembler reads it
;;; ---------------------------------------------------------------------------

(define *contributed* '())

(define (norma-contribute agent-entry rules vocabulary scopes)
  "Contribute principles to an agent's context, as one text, for a caller that reads the text
back rather than placing it. A caller that places it asks `norma-sections` for the prompt and
`norma-turn-text` for the turn."
  (let ((text (string-join (append (map caddr (norma-sections rules vocabulary scopes))
                                   (list (norma-turn-text rules scopes)))
                           "\n\n")))
    (set! *contributed* (cons (list agent-entry text) *contributed*))
    (length *contributed*)))

(define (norma-contributed)
  "What has been contributed, so the assembler can read it."
  (reverse *contributed*))

(define (component-provides) '(eutopia-norma))
(define (component-version) "0.1.1")

(define (component-config)
  "What this component's configuration fields are (configuration.md §What a field accepts).

   `vocabulary` is the path to the deployment's SCOPES file and `principles` the directory
   its principles live in. Both are declared here because a settings surface draws a
   control from the declaration, and without it the fields were invisible to one."
  '((vocabulary ((type text)))
    (principles ((type text)))))
