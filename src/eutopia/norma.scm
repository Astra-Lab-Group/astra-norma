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
  #:use-module (srfi srfi-13)
  #:use-module (norma)
  #:export (norma-sections norma-turn-text norma-contribute norma-contributed))

;;; A position in the assembler's ordering: a lower position appears earlier. The root's
;;; principles are the only part stable enough to be worth placing.
(define %principles-position 20)

(define (norma-sections rules vocabulary scopes)
  "What belongs in the prompt, as sections: (name position text) each. With no declaration
the vocabulary tree is contributed instead. Nothing here changes while the session runs."
  (if (null? scopes)
      (list (list 'norma-vocabulary %principles-position
                  (render-vocabulary vocabulary)))
      (list (list 'norma-principles %principles-position
                  (render-principles (select-principles rules '("all")))))))

(define (norma-turn-text rules scopes)
  "What belongs in the current turn: the principles the declared scopes select. It goes after
the messages, because it changes when the declaration does, and anything placed before it
would be re-read with it."
  (if (null? scopes)
      ""
      (render-principles (select-principles rules scopes))))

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
