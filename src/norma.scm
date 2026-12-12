;;; norma — scope-aware rule delivery.
;;;
;;; This module is the whole core: it reads a scope vocabulary and a set of
;;; rule files, validates them, selects what applies to a set of active
;;; scopes, orders the result, and renders it. Deciding which scopes are
;;; active belongs to the caller.

(define-module (norma)
  #:use-module (ice-9 textual-ports)
  #:use-module (srfi srfi-1)
  #:use-module (srfi srfi-13)
  #:use-module (ice-9 regex)
  #:export (read-vocabulary
            read-vocabulary-file
            merge-vocabularies
            read-principle
            check-principle
            select-principles
            render-principles
            render-for-scopes
            render-vocabulary
            scope->path
            scope-depth
            prefix-of?
            rule-scope-for))

;;; ---------------------------------------------------------------------
;;; Vocabulary
;;; ---------------------------------------------------------------------

(define (scope->path segments)
  "Join SEGMENTS into a dotted scope path."
  (string-join segments "/"))

(define (scope-depth path)
  "Number of segments in PATH — one for the root."
  (length (string-split path #\/)))

(define (read-vocabulary-file path)
  "Read one SCOPES file and return an alist of (path . description)."
  (call-with-input-file path
    (lambda (port)
      (let loop ((node (read port)) (prefix '()))
        (if (eof-object? node)
            '()
            (tree->entries node prefix))))))

(define (tree->entries node prefix)
  "Flatten one node of the vocabulary tree under PREFIX."
  (unless (and (pair? node) (symbol? (car node)))
    (error "vocabulary node must start with a symbol" node))
  (let* ((name (symbol->string (car node)))
         (rest (cdr node))
         (segments (append prefix (list name)))
         (path (scope->path segments))
         (description (if (and (pair? rest) (string? (car rest))) (car rest) ""))
         (children (if (and (pair? rest) (string? (car rest))) (cdr rest) rest)))
    (cons (cons path description)
          (append-map (lambda (child) (tree->entries child segments)) children))))

(define (read-vocabulary master-path)
  "Read the master vocabulary at MASTER-PATH."
  (read-vocabulary-file master-path))

(define (merge-vocabularies master local)
  "Merge LOCAL over MASTER. A shared path takes the local description and
the result reports every override so the caller can log it."
  (let ((result (map (lambda (entry) (cons (car entry) (cdr entry))) master))
        (overrides '()))
    (for-each
     (lambda (entry)
       (let ((existing (assoc (car entry) result)))
         (cond
          ((not existing) (set! result (append result (list entry))))
          ((not (string=? (cdr existing) (cdr entry)))
           (set! overrides (cons (car entry) overrides))
           (set-cdr! existing (cdr entry))))))
     local)
    (values result (reverse overrides))))

;;; ---------------------------------------------------------------------
;;; Principle files
;;; ---------------------------------------------------------------------

(define (split-frontmatter text)
  "Split TEXT into a (frontmatter-lines . body) pair. The frontmatter is
delimited by a leading --- line and the next --- line."
  (let ((lines (string-split text #\newline)))
    (if (or (null? lines) (not (string=? (string-trim-right (car lines)) "---")))
        (values '() text)
        (let loop ((rest (cdr lines)) (acc '()))
          (cond
           ((null? rest) (values acc (string-join rest "\n")))
           ((string=? (string-trim-right (car rest)) "---")
            (values (reverse acc)
                    (string-join (cdr rest) "\n")))
           (else (loop (cdr rest) (cons (car rest) acc))))))))

(define (parse-frontmatter lines)
  "Parse the restricted YAML subset the format uses: `key: value` and
`key:` followed by `  - item` lines. Returns an alist of string keys."
  (let loop ((rest lines) (acc '()) (current #f))
    (cond
     ((null? rest) (reverse acc))
     (else
      (let* ((line (car rest))
             (trimmed (string-trim line)))
        (cond
         ((string=? trimmed "") (loop (cdr rest) acc #f))
         ((string-prefix? "- " trimmed)
          (unless current
            (error "list item outside a key" trimmed))
          (let ((entry (assoc current acc)))
            (set-cdr! entry (append (cdr entry)
                                    (list (string-trim (substring trimmed 2))))))
          (loop (cdr rest) acc current))
         ((string-index line #\:)
          (let* ((colon (string-index line #\:))
                 (key (string-trim (substring line 0 colon)))
                 (value (string-trim (substring line (+ colon 1)))))
            (if (string=? value "")
                (begin
                  (set! acc (append acc (list (cons key '()))))
                  (loop (cdr rest) acc key))
                (begin
                  (set! acc (append acc (list (cons key (list value)))))
                  (loop (cdr rest) acc #f)))))
         (else (loop (cdr rest) acc #f))))))))

(define (field fields name)
  "Return the list of values recorded for NAME, or #f."
  (let ((entry (assoc name fields)))
    (and entry (cdr entry))))

(define (read-principle path)
  "Read one PRINCIPLES file into a record."
  (let* ((text (call-with-input-file path get-string-all))
         (values-pair (call-with-values (lambda () (split-frontmatter text)) cons))
         (fields (parse-frontmatter (car values-pair)))
         (body (cdr values-pair)))
    (list (cons 'path path)
          (cons 'scopes (or (field fields "scopes") '()))
          (cons 'id (let ((v (field fields "id"))) (and v (car v))))
          (cons 'level (let ((v (field fields "level"))) (and v (car v))))
          (cons 'body body))))

;;; ---------------------------------------------------------------------
;;; Validation
;;; ---------------------------------------------------------------------

(define id-pattern (make-regexp "^[a-z0-9]+(-[a-z0-9]+)*(\\.[a-z0-9]+(-[a-z0-9]+)*)*$"))
(define levels '("must" "should" "may" "unspecified"))

(define (last-segment path)
  "The final segment of a dotted scope PATH."
  (car (last-pair (string-split path #\/))))

(define (regexp-match? pattern text)
  (and text (regexp-exec pattern text)))

(define (check-principle rule vocabulary depth-table)
  "Validate RULE against VOCABULARY. Returns (errors . warnings)."
  (let ((errors '()) (warnings '()))
    (define (fail! message) (set! errors (cons message errors)))
    (define (warn! message) (set! warnings (cons message warnings)))

    (let* ((scopes (assoc-ref rule 'scopes))
           (id (assoc-ref rule 'id))
           (level (assoc-ref rule 'level))
           (body (assoc-ref rule 'body)))

      ;; 2 — scopes present
      (when (null? scopes)
        (fail! "scopes: missing or empty"))

      ;; 3 — id present
      (unless id
        (fail! "id: missing"))

      ;; 4 — level present and valid
      (cond
       ((not level) (fail! "level: missing"))
       ((not (member level levels)) (fail! (string-append "level: " level " is not one of must/should/may/unspecified"))))

      ;; 6 — id shape
      (when (and id (not (regexp-match? id-pattern id)))
        (fail! (string-append "id: " id " does not match the naming pattern")))

      ;; 5 — every scope exists
      (for-each
       (lambda (scope)
         (unless (assoc scope vocabulary)
           (fail! (string-append "scopes: " scope " is not in the vocabulary"))))
       scopes)

      ;; 7 — id first segment belongs to this file's scopes
      (when (and id (pair? scopes))
        (let ((first (car (string-split id #\.)))
              (leaves (map last-segment scopes)))
          (unless (member first leaves)
            (fail! (string-append "id: first segment " first
                                  " is none of this file's scope leaves ("
                                  (string-join leaves ", ") ")")))))

      ;; 8 — id unique within a scope
      (when id
        (let ((checked '()))
          (for-each
           (lambda (scope)
             ;; A scope repeated inside one file is reported as a warning
             ;; elsewhere; it must not read as another rule claiming the id.
             (unless (member scope checked)
               (set! checked (cons scope checked))
               (let* ((key (string-append scope "\t" id))
                      (seen (assoc key depth-table)))
                 (when seen
                   (fail! (string-append "id: " id " is already used under " scope)))
                 (set! depth-table (cons (cons key #t) depth-table)))))
           scopes)))

      ;; 9 — body non-empty
      (when (string=? (string-trim body) "")
        (fail! "body: empty"))

      ;; B — repeated scope in one file
      (let ((seen '()))
        (for-each
         (lambda (scope)
           (when (member scope seen)
             (warn! (string-append "scopes: " scope " repeated")))
           (set! seen (cons scope seen)))
         scopes))

      ;; B — id length
      (when (and id (> (string-length id) 64))
        (warn! (string-append "id: " id " exceeds 64 characters"))))

    (cons (reverse errors) (reverse warnings))))

;;; ---------------------------------------------------------------------
;;; Selection, ordering, rendering
;;; ---------------------------------------------------------------------

(define (prefix-of? candidate path)
  "Whether CANDIDATE equals PATH or is an ancestor of it."
  (or (string=? candidate path)
      (and (string-prefix? candidate path)
           (let ((n (string-length candidate)))
             (and (< n (string-length path))
                  (char=? (string-ref path n) #\/))))))

(define (rule-scope-for rule active)
  "The deepest declared scope of RULE that applies under ACTIVE, or #f."
  (let ((hits (filter (lambda (scope)
                        (any (lambda (a) (prefix-of? scope a)) active))
                      (assoc-ref rule 'scopes))))
    (and (pair? hits)
         (car (sort hits (lambda (a b) (> (scope-depth a) (scope-depth b))))))))

(define (select-principles rules active)
  "Rules whose scope applies under ACTIVE, each paired with the scope it
matched. Every rule appears at most once."
  (filter-map
   (lambda (rule)
     (and (let ((scope (rule-scope-for rule active)))
            scope)
          (cons (rule-scope-for rule active) rule)))
   rules))

(define (render-principles selected)
  "Render SELECTED as sections ordered by scope depth, then by id."
  (let* ((with-depth (map (lambda (pair)
                            (list (scope-depth (car pair)) (car pair) (cdr pair)))
                          selected))
         (sorted (stable-sort with-depth
                              (lambda (a b)
                                (cond
                                 ((not (= (car a) (car b))) (> (car a) (car b)))
                                 (else (string<? (assoc-ref (caddr a) 'id)
                                                 (assoc-ref (caddr b) 'id)))))))
         (sections '()))
    (for-each
     (lambda (entry)
       (let* ((scope (cadr entry))
              (rule (caddr entry))
              (existing (assoc scope sections)))
         (if existing
             (set-cdr! existing (append (cdr existing) (list rule)))
             (set! sections (append sections (list (cons scope (list rule))))))))
     sorted)
    (string-join
     (map (lambda (section)
            (string-append
             "## Scope: " (car section) "\n"
             (string-join
              (map (lambda (rule) (string-trim-both (assoc-ref rule 'body)))
                   (cdr section))
              "\n\n")))
          sections)
     "\n\n")))

(define (render-for-scopes rules active)
  "Select and render RULES for ACTIVE. The root scope is always active."
  (render-principles (select-principles rules (cons "all" active))))

(define (render-vocabulary vocabulary)
  "Render VOCABULARY as text, one line per node. This is what a context is given when
no scope has been declared: the scaffold of scopes that exist, so a decision about
where a principle belongs can be made from what is there."
  (with-output-to-string
    (lambda ()
      (for-each
       (lambda (entry)
         (let ((path (car entry))
               (description (cdr entry)))
           (display path)
           (display (make-string (max 1 (- 20 (string-length path))) #\space))
           (display (if (string=? description "") "(no description)" description))
           (newline)))
       vocabulary))))
