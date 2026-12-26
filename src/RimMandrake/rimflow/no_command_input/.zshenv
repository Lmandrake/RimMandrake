# The zsh half of bashenv.sh: agy on macOS starts its commands with `zsh -c`, and zsh reads no BASH_ENV
# (ZDOTDIR, set by agy_transport.command_env). The caller's ZDOTDIR comes back first, then the caller's own .zshenv
# runs, then a terminal as input is replaced by an empty input.
if [[ -n ${RM_ZDOTDIR_BEFORE-} ]]; then ZDOTDIR=$RM_ZDOTDIR_BEFORE; else unset ZDOTDIR; fi
if [[ -f ${ZDOTDIR:-$HOME}/.zshenv ]]; then source "${ZDOTDIR:-$HOME}/.zshenv"; fi
if [[ -t 0 ]]; then exec </dev/null; fi
