;;; norma session — the declared-scope record.
;;;
;;; FORMAT.md §4 defines the document. This module is both halves of its
;;; contract: read-session parses, write-session serialises, and write-session
;;; refuses to emit a document its own reader would reject.
;;;
;;; The record is small and rewritten whole, so the whole file is parsed every
;;; time. There is no append path and no partial update.

(define-module (session)
  #:use-module (ice-9 textual-ports)
  #:use-module (srfi srfi-1)
  #:use-module (srfi srfi-13)
  #:export (read-session
            write-session
            session-valid?
            set-scopes!
            get-scopes
            session-declared-at
            session-path
            plugin-data-root
            vocabulary-contains?
            read-file
            empty-session
            quote-string))

(define current-schema 1)
(define required-fields '(schema session-id scopes declared-at))

;;; ------------------------------------------------------------------
;;; Paths
;;; ------------------------------------------------------------------

(define (plugin-data-root)
  "The host's writable directory for plugin state.

Hermes: HERMES_HOME, defaulting to ~/.hermes.
AH/DSH: DSH_HOME, defaulting to ~/.dsh.

The host may expose this as an API rather than a path; the directory shape is
the same either way, so an adapter running as a subprocess can resolve it here."
  (let ((explicit (env-or "NORMA_PLUGIN_DATA" ""))
        (hermes (env-or "HERMES_HOME" ""))
        (dsh (env-or "DSH_HOME" "")))
    (cond
     ((not (string=? explicit "")) explicit)
     ((not (string=? hermes "")) (string-append hermes "/plugin-data"))
     ((not (string=? dsh "")) (string-append dsh "/storages"))
     (else (string-append (env-or "HOME" ".") "/.hermes/plugin-data")))))

(define (env-or name fallback)
  "NAME's value, or FALLBACK when unset or empty.

An empty environment variable is an unset one: FOO= is how a shell clears a
variable, and treating it as a path produced a record path with no directory."
  (let ((value (getenv name)))
    (if (or (not value) (string=? value "")) fallback value)))

(define (session-path session-id)
  "The record path for SESSION-ID under the plugin data root."
  (string-append
   (env-or "NORMA_STATE_DIR"
           (string-append (plugin-data-root) "/norma/sessions"))
   "/" session-id ".scm"))

;;; ------------------------------------------------------------------
;;; Reading
;;; ------------------------------------------------------------------

(define (document-head node)
  "The head symbol of a document, or #f when NODE is not a document."
  (and (pair? node) (symbol? (car node)) (car node)))

(define (raw-field node name)
  "Alias of field, kept for call sites that read the value slot directly."
  (field node name))

(define (field node name)
  "The value of field NAME in NODE, or #f when absent.

A field is written (name value) and reads back as a pair whose value slot holds
exactly one sexp — a string, a number, or a list of scopes. One accessor serves
all three: take the first element of the value slot. Returning the slot itself
is the mistake that makes a list field read one level too deep."
  (let ((entry (assq name (cdr node))))
    (and entry (pair? (cdr entry)) (car (cdr entry)))))

(define (read-session text)
  "Parse TEXT into a record, or return #f when it is not a valid session
document under the current schema."
  (and (string? text)
       (let ((node (false-if-exception
                    (with-input-from-string text read))))
         (and (eq? (document-head node) 'session)
              node
              (session-valid? node)
              node))))

(define (session-valid? node)
  "Whether NODE satisfies every field rule in FORMAT §4."
  (and (pair? node)
       (eq? (document-head node) 'session)
       (let ((schema (field node 'schema))
             (scopes (field node 'scopes)))
         (and (equal? schema current-schema)
              (every (lambda (name) (assq name (cdr node))) required-fields)
              (string? (field node 'session-id))
              (string? (field node 'declared-at))
              ;; scopes is a list of strings; an empty list is valid and means
              ;; "nothing declared". A list of one element must not be mistaken
              ;; for a single value — this predicate checks element type, not
              ;; list length, so one scope reads the same way as ten.
              (list? scopes)
              (every string? scopes)))))

;;; ------------------------------------------------------------------
;;; Writing
;;; ------------------------------------------------------------------

(define (quote-string text)
  "TEXT as a Scheme string literal. Every quote is escaped; a backslash is
escaped first so an existing escape is not doubled by the quote pass."
  (string-append "\""
                 (string-join
                  (map (lambda (chunk)
                         (string-join (string-split chunk #\") "\\\""))
                       (string-split text #\\))
                  "\\\\")
                 "\""))

(define (write-value value)
  "Serialise one field value. A field is (name value) where value is exactly
one sexp, so a list of scopes is written as (\"a\" \"b\") — inside the field's
own parentheses, which is where it reads back from."
  (cond
   ((string? value) (quote-string value))
   ((symbol? value) (symbol->string value))
   ((number? value) (number->string value))
   ((eq? value #t) "#t")
   ((eq? value #f) "#f")
   ((null? value) "()")
   ((list? value) (string-append "(" (string-join (map write-value value) " ") ")"))
   (else (error "cannot serialise" value))))

(define (write-session node . maybe-path)
  "Serialise NODE and, when a path is given, write it atomically.
Returns #f without touching the file when NODE is invalid."
  (if (not (session-valid? node))
      #f
      (let* ((fields (map (lambda (name)
                            (string-append "  (" (symbol->string name) " "
                                           (write-value (field node name)) ")"))
                          required-fields))
             (text (string-append "(session\n"
                                  (string-join fields "\n")
                                  ")\n")))
        ;; FORMAT §4: never emit a document this reader would reject.
        (if (not (session-valid? (read-session text)))
            #f
            (if (null? maybe-path)
                text
                (let ((path (car maybe-path)))
                  (make-parent-directories path)
                  (with-output-to-file (string-append path ".tmp")
                    (lambda () (display text)))
                  (rename-file (string-append path ".tmp") path)
                  #t))))))

;;; ------------------------------------------------------------------
;;; Updates
;;; ------------------------------------------------------------------

(define (empty-session path)
  "A record for PATH with no scopes yet."
  (list 'session
        (list 'schema current-schema)
        (list 'session-id (basename-of path))
        (list 'scopes '())
        (list 'declared-at (now-timestamp))))

(define (basename-of path)
  "The file name of PATH without its .scm suffix."
  (let* ((name (car (reverse (string-split path #\/)))))
    (if (string-suffix? ".scm" name)
        (substring name 0 (- (string-length name) 4))
        name)))

(define (make-parent-directories path)
  "Create every directory of PATH except the file itself."
  (let* ((parts (string-split path #\/))
         (dirs (cdr (reverse (cdr (reverse parts))))))   ; drop the file name
    (let loop ((prefix (if (string-prefix? "/" path) "" ""))
               (rest dirs))
      (if (null? rest)
          #t
          (let ((next (if (string=? prefix "")
                          (string-append "/" (car rest))
                          (string-append prefix "/" (car rest)))))
            (unless (file-exists? next) (mkdir next))
            (loop next (cdr rest)))))))

(define (read-file path)
  (if (file-exists? path)
      (call-with-input-file path get-string-all)
      #f))

(define (vocabulary-contains? vocabulary path)
  (and (list? vocabulary) (assoc path vocabulary) #t))

(define (set-scopes! path scopes . maybe-vocabulary)
  "Replace the scopes in the record at PATH, creating the record when the file
does not exist yet. Returns #f when a scope is outside the vocabulary or an
existing record is unreadable — in which case the file is left as it was, per
FORMAT §4."
  (let* ((vocabulary (if (null? maybe-vocabulary) '() (car maybe-vocabulary)))
         (text (read-file path))
         (node (cond
                ((not text) (empty-session path))
                (else (read-session text)))))
    (cond
     ((not node) #f)
     ((not (every (lambda (s) (vocabulary-contains? vocabulary s)) scopes)) #f)
     (else
      (let* ((replaced (map (lambda (entry)
                              (if (eq? (car entry) 'scopes)
                                  (cons 'scopes (list scopes))
                                  entry))
                            (cdr node)))
             (with-scopes (if (assq 'scopes replaced)
                              replaced
                              (append replaced (list (cons 'scopes (list scopes))))))
             (final-body (map (lambda (entry)
                                (if (eq? (car entry) 'declared-at)
                                    (list 'declared-at (now-timestamp))
                                    entry))
                              with-scopes))
             (updated (cons 'session final-body)))
        (write-session updated path))))))

(define (session-declared-at path)
  "The declared-at timestamp in the record at PATH, or #f."
  (let* ((text (read-file path))
         (node (and text (read-session text))))
    (and node (field node 'declared-at))))

(define (get-scopes path)
  "The declared scopes at PATH, or #f when there is no readable record."
  (let* ((text (read-file path))
         (node (and text (read-session text))))
    (and node (field node 'scopes))))

(define (now-timestamp)
  (let* ((t (localtime (current-time)))
         (pad (lambda (n w) (let ((s (number->string n)))
                              (string-append (make-string (max 0 (- w (string-length s))) #\0) s)))))
    (string-append (pad (+ 1900 (tm:year t)) 4) "-"
                   (pad (1+ (tm:mon t)) 2) "-"
                   (pad (tm:mday t) 2) "T"
                   (pad (tm:hour t) 2) ":"
                   (pad (tm:min t) 2) ":"
                   (pad (tm:sec t) 2)
                   (let ((zone (tm:gmtoff t)))
                     (if zone
                         (string-append (if (negative? zone) "-" "+")
                                        (pad (quotient (abs zone) 3600) 2)
                                        (pad (quotient (remainder (abs zone) 3600) 60) 2))
                         "Z")))))
