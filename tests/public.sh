#!/bin/bash
# Run in a disposable folder containing the three pre-fetched bare repositories.
set -eu -o pipefail
ulimit -f 400000
export HOME="$PWD" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
tool=$(realpath "$(dirname "$0")/../gitrange")

verify_range() {
    local repo=$1 range=$2 status=0
    timeout 30 "$tool" "$range" --repo "$repo" --signers release --json >"$repo.json" || status=$?
    test "$status" = 1
    jq -e '.complete and .ancestor and (.approved|not)' "$repo.json" >/dev/null
    timeout 20 git -C "$repo" rev-list "$range" | sort >expected
    jq -r '.commits[].oid' "$repo.json" | sort >reported
    diff -u expected reported

    status=0
    timeout 60 "$tool-static" "$range" "$repo" release >gate || status=$?
    test "$status" = 1
    sed '$d' gate | cut -d' ' -f1 | sort >reported
    diff -u expected reported

    timeout 20 git -C "$repo" rev-list --parents "$range" | sort >expected
    jq -r '.commits[] | ([.oid] + .parents) | join(" ")' "$repo.json" | sort >reported
    diff -u expected reported

    timeout 20 git -C "$repo" rev-list --objects --no-object-names "${range%..*}" "${range#*..}" |
        timeout 20 git -C "$repo" cat-file --batch-check='%(objecttype) %(objectsize)' |
        awk '$1=="tree" || $1=="blob" {count[$1]++; size+=$2}
             END {print count["tree"], count["blob"], size}' >expected
    jq -r '.contents | [.trees, .blobs, .bytes] | join(" ")' "$repo.json" >reported
    diff -u expected reported

    timeout 30 git -C "$repo" -c gpg.program=/usr/bin/false \
        -c gpg.ssh.allowedSignersFile="$PWD/release" log --format='%H %G? %GF' "$range" |
        awk '$2=="U" {print $1, $3}' | sort >expected
    jq -r '.commits[] | select(.fingerprint != null) | [.oid,.fingerprint] | join(" ")' "$repo.json" |
        sort >reported
    diff -u expected reported
    echo "$repo"
    jq -r '.commits | group_by([.algorithm,.status])[] | [.[0].algorithm,.[0].status,length] | @tsv' "$repo.json"
}

verify_range repasar.git 8c1b25e7868d58924b04939bdede73e8e306a4e6..f8f45916781cd5c4a54cbed4dd44ff8ea508769b
verify_range log.git 7d19ba62207c9a7c72bb1fa467d1f3e3cef4631a..06903032c32849defe4b55a504b99ebd4685761c
verify_range go-gh.git e0cc44022dfffe4a3769b484243e4c1def741dc0..0ffb6537d8fd07d107560ab33d094c415ed06a5e

# Synthetic policy for interoperability. No release authority is inferred.
tip=f8f45916781cd5c4a54cbed4dd44ff8ea508769b
base=8fc85e9a16702d272af8272b22504aa86a4cd309
git -C repasar.git cat-file commit "$tip" >sample
sed -n '/^gpgsig /,/^ -----END SSH SIGNATURE-----$/ {s/^gpgsig //;s/^ //;p;}' sample >sample.sig
sed '/^gpgsig /,/^ -----END SSH SIGNATURE-----$/d' sample |
    ssh-keygen -Y check-novalidate -n git -s sample.sig -O print-pubkey |
    awk '$1=="ssh-ed25519" {print "fixture", $1, $2}' >fixture
git -C repasar.git -c gpg.ssh.allowedSignersFile="$PWD/fixture" log --format='%G?' "$base..$tip" >statuses
test "$(grep -cx G statuses)" = 8
timeout 30 "$tool" "$base..$tip" --repo repasar.git --signers fixture --json |
    jq -e '.approved and (.commits | length == 8 and all(.allowed))'
timeout 30 "$tool-static" "$base..$tip" repasar.git fixture | grep '^APPROVE 8 commits'
