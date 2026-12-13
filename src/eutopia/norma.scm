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
;;; The contribution is two sections, placed apart, because a prompt cache is a prefix. The
;;; root's principles change only when the principles do, so they sit early. The principles
;;; for the declared scopes change whenever the model restates them, so they sit last: a
;;; scope that moves mid-session rewrites the tail and leaves the cached part alone.

(define-module (eutopia norma)
  #:use-module (srfi srfi-13)
  #:use-module (norma)
  #:export (norma-sections norma-contribute norma-contributed))

;;; Positions are the assembler's own ordering: a lower position appears earlier. The two are
;;; far enough apart that another contributor can sit between them.
(define %principles-position 20)
(define %scopes-position 90)

(define (norma-sections rules vocabulary scopes)
  "The contribution as sections for the assembler, each (name position text). With no
declaration the vocabulary tree is contributed instead, and does not change until a
declaration arrives."
  (if (null? scopes)
      (list (list 'norma-vocabulary %principles-position
                  (render-vocabulary vocabulary)))
      (list (list 'norma-principles %principles-position
                  (render-principles (select-principles rules '("all"))))
            (list 'norma-scopes %scopes-position
                  (render-principles (select-principles rules scopes))))))

(define *contributed* '())

(define (norma-contribute agent-entry rules vocabulary scopes)
  "Contribute principles to an agent's context, as one text. A caller that places sections
asks `norma-sections`; this is for a caller that only reads the text back."
  (let ((text (string-join (map caddr (norma-sections rules vocabulary scopes)) "\n\n")))
    (set! *contributed* (cons (list agent-entry text) *contributed*))
    (length *contributed*)))

(define (norma-contributed)
  "What has been contributed, so the assembler can read it."
  (reverse *contributed*))
