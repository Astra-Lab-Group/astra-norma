;;; Contract tests for the session record.
;;;
;;; Each block names the FORMAT §4 rule it exercises. The record is the only
;;; parsed document this project writes, so the round trip is tested with the
;;; awkward shapes: one scope, empty scopes, repeated scopes.
;;;
;;;   make test

(use-modules (ice-9 textual-ports)
             (srfi srfi-1))

(use-modules (session)
             (norma))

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

(define tmp
  (string-append (or (getenv "TMPDIR") "/tmp") "/norma-session-test.scm"))

(define vocabulary
  (read-vocabulary "examples/SCOPES.scm"))

;;; ------------------------------------------------------------------
;;; FORMAT §4 — the document shape
;;; ------------------------------------------------------------------

(define sample
  '(session
    (schema 1)
    (session-id "20261202_115958_b27fbbbb")
    (scopes ("all/dev/lang/rust" "all/dev/git"))
    (declared-at "2026-12-02T19:10:00+08:00")))

(let ((written (write-session sample)))
  (check-true "a written record starts with the document head"
              (string-prefix? "(session" written))
  (check "a written record round-trips" sample (read-session written)))

;;; ------------------------------------------------------------------
;;; FORMAT §4 — the head shares no name with its fields
;;; ------------------------------------------------------------------

;;; A one-scope record is the shape a reader keyed on list arity gets wrong:
;;; the field holds a list of one element, which a length test mistakes for a
;;; plain value, and the collection then reads as empty.
(let* ((one '(session
              (schema 1)
              (session-id "s")
              (scopes ("all/dev/git"))
              (declared-at "t")))
       (round-tripped (read-session (write-session one))))
  (check "a one-scope record keeps its scope"
         '("all/dev/git")
         (car (cdr (assq 'scopes (cdr round-tripped)))))
  (check-true "a one-scope record is not read as empty"
              (pair? (car (cdr (assq 'scopes (cdr round-tripped)))))))

;;; ------------------------------------------------------------------
;;; FORMAT §4 — empty scopes is valid and means "nothing declared"
;;; ------------------------------------------------------------------

(let* ((empty '(session
                (schema 1)
                (session-id "s")
                (scopes ())
                (declared-at "t")))
       (round-tripped (read-session (write-session empty))))
  (check "an empty declaration round-trips as empty"
         '()
         (car (cdr (assq 'scopes (cdr round-tripped))))))

;;; ------------------------------------------------------------------
;;; FORMAT §4 — scopes are ordered, and order survives a round trip
;;; ------------------------------------------------------------------

(let* ((many '(session
               (schema 1)
               (session-id "s")
               (scopes ("all/dev/git" "all" "all/writing/doc"))
               (declared-at "t")))
       (round-tripped (read-session (write-session many))))
  (check "declaration order survives"
         '("all/dev/git" "all" "all/writing/doc")
         (car (cdr (assq 'scopes (cdr round-tripped))))))

;;; ------------------------------------------------------------------
;;; FORMAT §4 — every field is required
;;; ------------------------------------------------------------------

(define (without record key)
  "RECORD minus field KEY, keeping the session head."
  (cons 'session (filter (lambda (entry) (not (eq? (car entry) key)))
                         (cdr record))))

(for-each
 (lambda (field)
   (check (string-append "a record missing " (symbol->string field) " is rejected")
          #f
          (session-valid? (without sample field))))
 '(schema session-id scopes declared-at))

(check "a complete record is valid" #t (session-valid? sample))

;;; ------------------------------------------------------------------
;;; FORMAT §4 — an unknown schema version is rejected
;;; ------------------------------------------------------------------

(check "schema 2 is not accepted by a schema 1 reader"
       #f
       (session-valid? (acons 'schema 2 (cdr (without sample 'schema)))))

;;; ------------------------------------------------------------------
;;; FORMAT §4 — a malformed document is rejected, not silently emptied
;;; ------------------------------------------------------------------

(check "a non-session document is rejected"
       #f
       (read-session "(ledger (schema 1))"))

(check "unbalanced parentheses are rejected"
       #f
       (read-session "(session (schema 1)"))

;;; ------------------------------------------------------------------
;;; FORMAT §4 — a write is atomic and self-verified
;;; ------------------------------------------------------------------

(write-session sample tmp)
(check "a written file reads back unchanged" sample (read-session (read-file tmp)))

;;; An invalid record must not reach the file at all.
(check "writing an invalid record is refused" #f
       (write-session (without sample 'session-id) tmp))
(check "the refused write left the previous record in place"
       sample
       (read-session (read-file tmp)))

(delete-file tmp)

;;; ------------------------------------------------------------------
;;; FORMAT §4 — a rejected declaration writes nothing
;;; ------------------------------------------------------------------

(write-session sample tmp)
(check "an update with an unknown scope is rejected" #f
       (set-scopes! tmp '("all/nonexistent") vocabulary))
(check "the rejected update left the record unchanged"
       sample
       (read-session (read-file tmp)))

(check "an update with a known scope is accepted" #t
       (set-scopes! tmp '("all/dev/git") vocabulary))
(check "the accepted update landed"
       '("all/dev/git")
       (car (cdr (assq 'scopes (cdr (read-session (read-file tmp)))))))

(delete-file tmp)

;;; ------------------------------------------------------------------

(format #t "~a checks, ~a failure(s)~%" checks failures)
(exit (if (zero? failures) 0 1))
