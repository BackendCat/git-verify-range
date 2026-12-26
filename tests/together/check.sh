#!/bin/bash
set -euo pipefail
program=$(realpath "${1:?path to mix}")
actual=$("${program:?}")
printf '%s\n' "$actual"
[[ $actual == 'count 5  iY8duIuvqpzUc39nHyjcW0gxxked1gG6dXwQbFyqMnk' ]]
