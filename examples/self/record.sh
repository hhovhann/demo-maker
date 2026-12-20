#!/bin/sh
# Records the film in an empty home folder, with a copy of the project in it. So the installation is a real first one,
# and every path in the pictures begins with ~, never with the name of a person. From the folder of the project:
#   examples/self/record.sh check       dry run, one picture for each step, in demo-out/
#   examples/self/record.sh make        the film, in docs/demo/
set -e
project=$(pwd -P)
home=$(mktemp -d)
trap 'rm -rf "$home"' EXIT
home=$(cd "$home" && pwd -P)
mkdir "$home/.claude" "$home/demo-maker"
git ls-files -co --exclude-standard | tar -cf - -T - | tar -xf - -C "$home/demo-maker"

case $(uname) in Darwin) caches=$HOME/Library/Caches ;; *) caches=$HOME/.cache ;; esac
PLAYWRIGHT_BROWSERS_PATH=$caches/ms-playwright
UV_CACHE_DIR=$(uv cache dir)
UV_PYTHON_INSTALL_DIR=$(uv python dir)
export PLAYWRIGHT_BROWSERS_PATH UV_CACHE_DIR UV_PYTHON_INSTALL_DIR
maker=$(uv run -q python -c 'import shutil; print(shutil.which("demo-maker"))')

# The film needs its sentences before the setup in it has installed the voice. So they are spoken first, with the voice of this computer.
DEMO_MAKER_CLIPS_DIR=${DEMO_MAKER_CLIPS_DIR:-$HOME/.cache/demo-maker/clips}
export DEMO_MAKER_CLIPS_DIR
if [ "$1" = make ]; then "$maker" make examples/self/demo.yaml --to audio --out "$home/spoken"; fi
unset DEMO_MAKER_VOICE_DIR
case $1 in
  check) set -- check --out "$project/demo-out" ;;
  make) set -- make --to video audio md --out "$project/docs/demo" ;;
  *) echo "check or make?" >&2; exit 2 ;;
esac
command=$1
shift
cd "$home/demo-maker"
HOME=$home PATH="$home/.local/bin:$PATH" "$maker" "$command" examples/self/demo.yaml --allow-commands "$@"
