#!/bin/bash
set -eu
cd "$(dirname "$0")"
exec bash Run-on-Mac.command --watch
