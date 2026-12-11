#!/bin/zsh
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cd -- "${0:a:h}" || exit 1
exec node ./server.mjs
