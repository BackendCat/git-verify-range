#!/bin/bash
# Known ranges of public repositories, with the keys that signed there when they were looked at on 2026-12-26. That these keys
# belong to the named people was not checked: this is only about the program. GIT_VERIFY_RANGE names the script.
set -euo pipefail
script=$(realpath "$GIT_VERIFY_RANGE")
cd "$(mktemp -d)"
trap 'rm -rf "$PWD"' EXIT
export GIT_CONFIG_GLOBAL=/dev/null GIT_TERMINAL_PROMPT=0

range() {
  local repo=$1 range=$2 key=$3 count=$4 status=0
  git clone --quiet --bare "https://github.com/$repo.git" repo
  echo "somebody ssh-ed25519 $key" > signers
  "$script" "$range" --signers signers --repo repo > out || status=$?
  [[ $status == 1 && $(grep -c '^REFUSED .* signed with OpenPGP' out) == "$5" ]] || { cat out; echo "$repo: $status without merges"; exit 1; }
  "$script" "$range" --signers signers --repo repo --allow-clean-merges > out || { cat out; echo "$repo: refused"; exit 1; }
  grep -q "^APPROVED: $count new commits, up to ${range#*..}$" out
  echo "$repo: $count new commits, $5 of them merges by the button"
  rm -rf repo
}
range getsops/sops 4fcc93f97f1345337ecda621017f970a3c9a6156..caf7d56c7f946d0f26bfb48728cd7b68be3a4eb3 \
  AAAAC3NzaC1lZDI1NTE5AAAAIEFkQB9chFnrCYiO35TMt/oZQVvNWZ4/lE8+kn8I2Rca 28 16
range step-security/harden-runner a5ad31d6a139d249332a2605b85202e8c0b78450..b09bb98e06d4d774595224525879c09bc6e98c40 \
  AAAAC3NzaC1lZDI1NTE5AAAAIIJJ4Tq4L8nkRCBP56PYRUmzVKoN0nQ/h86KeKncDqP0 28 5
range helix-editor/helix 6345b7840961222b30f91316f953b7cfa51a19e2..08ee8b9443784ff53f5f0218372c6937598b68f6 \
  AAAAC3NzaC1lZDI1NTE5AAAAIM7lG1J2TQNaqJLKqAzTQQ8yHBArm4o9k/eeaYLSrDuo 21 1
