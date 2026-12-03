;;; .guix/pnpm.scm — pnpm 11.28.5 for norma's gates, fetched rather than carried.
;;;
;;; Why this file exists at all: the harness's pnpm lives in a fleet channel
;;; (`my-pkgs') that is served from an internal forge, so a GitHub-hosted job
;;; cannot resolve it — the module simply is not there, and the failure reads
;;; as `Module named (my-pkgs pnpm) has no public interface`. Rather than make
;;; the release depend on an internal host, norma carries the one package it
;;; needs. The definition is the same as the fleet's, so the two can be
;;; compared rather than allowed to drift apart.
;;;
;;; The source is the public release asset. It is a single-file executable
;;; (Node's single-executable-application build), so there is one ELF, one
;;; sha256 and no registry lookup — which is the whole point: a shim that
;;; resolves a package manager at run time would leave the version a build
;;; uses unpinned by this repository.
;;;
;;; The 11.x binary must NOT be patched. patchelf rewrites the ELF that the
;;; embedded SEA payload locates itself from, and the result SIGSEGVs on start
;;; (measured in-container: raw run answers 11.28.5, patched run dies with
;;; 139). The executor image provides /lib64, so the shipped interpreter is
;;; kept.

(define-module (pnpm)
  #:use-module (guix gexp)
  #:use-module (guix packages)
  #:use-module (guix download)
  #:use-module (guix build-system trivial)
  #:use-module (guix licenses)
  #:use-module (gnu packages base)                 ; tar, gzip
  #:use-module (gnu packages compression))

(define-public pnpm-11
  (package
    (name "pnpm")
    (version "11.28.5")
    ;; sha256 8cfc53d32a38d3c5e89777a5c097d910b4a79e660e1988045d05cd81449e42d9,
    ;; verified by downloading the release asset twice and hashing both copies.
    ;; The tarball carries dist/ as well as the binary; the 11.x executable
    ;; resolves it relative to itself, so it ships too.
    (source (origin
              (method url-fetch)
              (uri (string-append
                    "https://github.com/pnpm/pnpm/releases/download/v"
                    version "/pnpm-linux-x64.tar.gz"))
              (sha256
               (base32 "1na2kr283k85bl28h68fcsgagd0hv6bw19bpjzlcblrq5b9m7z4c"))))
    (build-system trivial-build-system)
    (arguments
     (list
      #:modules '((guix build utils))
      #:builder
      #~(begin
          (use-modules (guix build utils))
          (let* ((out #$output)
                 (tar-bin #$(file-append tar "/bin/tar"))
                 (gzip-bin #$(file-append gzip "/bin/gzip"))
                 (work (string-append (getcwd) "/pnpm-work")))
            (mkdir work)
            (chdir work)
            (invoke tar-bin "-xf" (assoc-ref %build-inputs "source")
                    (string-append "--use-compress-program=" gzip-bin))
            (copy-recursively "." out)
            (mkdir-p (string-append out "/bin"))
            (symlink (string-append out "/pnpm")
                     (string-append out "/bin/pnpm"))))))
    (native-inputs (list tar gzip))
    (synopsis "Fast, disk space efficient package manager (11.x binary)")
    (description "pnpm 11.x, installed from the upstream single-file release
binary, unmodified so its embedded payload stays intact.")
    (home-page "https://pnpm.io")
    (license expat)))

;; guix build -f .guix/pnpm.scm builds the last expression, so the file must
;; end with a package value rather than a define-public.
pnpm-11
