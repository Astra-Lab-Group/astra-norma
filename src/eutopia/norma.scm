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

(define-module (eutopia norma)
  #:use-module (norma)
  #:export (norma-contribute norma-contributed))

(define *contributed* '())

(define (norma-contribute agent-entry rules vocabulary scopes)
  "Contribute principles to an agent's context. RULES are the principles loaded, VOCABULARY
the scope tree they are written against, and SCOPES the ones the session declared. With no
declaration the vocabulary tree is contributed instead, so that a decision about where a
principle belongs is made from the scopes that exist rather than from memory."
  (let ((text (if (null? scopes)
                  (render-vocabulary vocabulary)
                  (render-for-scopes rules scopes))))
    (set! *contributed* (cons (list agent-entry text) *contributed*))
    (length *contributed*)))

(define (norma-contributed)
  "What has been contributed, so the assembler can read it."
  (reverse *contributed*))
