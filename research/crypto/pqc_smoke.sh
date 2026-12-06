#!/bin/bash
# Disposable local compatibility checks. No production keys or configuration.
set -euo pipefail
umask 077
p=${1:?absolute OpenSSL installation prefix}
[[ "$p" = /* ]]
export LD_LIBRARY_PATH="$p/lib" OPENSSL_MODULES="$p/lib/ossl-modules"
o="$p/bin/openssl"
d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
cd "$d"
"$o" version
printf 'SedravaOS synthetic update manifest v1\n' > manifest
"$o" genpkey -algorithm ML-DSA-65 -out sign.pem
"$o" pkey -in sign.pem -pubout -out verify.pem
"$o" pkeyutl -sign -rawin -inkey sign.pem -in manifest -out manifest.sig
"$o" pkeyutl -verify -rawin -pubin -inkey verify.pem -in manifest -sigfile manifest.sig
printf 'modified\n' > altered
if "$o" pkeyutl -verify -rawin -pubin -inkey verify.pem -in altered -sigfile manifest.sig >/dev/null 2>&1; then exit 1; fi
echo 'PASS ML-DSA-65 valid signature and altered manifest rejection'
"$o" genpkey -algorithm ML-KEM-768 -out kem.pem
"$o" pkey -in kem.pem -pubout -out kem-pub.pem
"$o" pkeyutl -encap -pubin -inkey kem-pub.pem -out encapsulated -secret secret-a
"$o" pkeyutl -decap -inkey kem.pem -in encapsulated -secret secret-b
cmp -s secret-a secret-b
test "$(wc -c < secret-a)" -eq 32
test "$(wc -c < encapsulated)" -eq 1088
echo 'PASS ML-KEM-768 encapsulation and decapsulation; 32-byte shared secret'
"$o" genpkey -algorithm SLH-DSA-SHA2-128s -out slh.pem
"$o" pkey -in slh.pem -pubout -out slh-pub.pem
"$o" pkeyutl -sign -rawin -inkey slh.pem -in manifest -out slh.sig
"$o" pkeyutl -verify -rawin -pubin -inkey slh-pub.pem -in manifest -sigfile slh.sig
if "$o" pkeyutl -verify -rawin -pubin -inkey slh-pub.pem -in altered -sigfile slh.sig >/dev/null 2>&1; then exit 1; fi
echo 'PASS SLH-DSA-SHA2-128s valid signature and altered manifest rejection'
