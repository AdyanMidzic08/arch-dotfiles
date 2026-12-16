# ─────────────── History ───────────────
HISTFILE=~/.zsh_history
HISTSIZE=50000
SAVEHIST=50000
setopt SHARE_HISTORY HIST_IGNORE_ALL_DUPS HIST_IGNORE_SPACE HIST_REDUCE_BLANKS
setopt AUTO_CD INTERACTIVE_COMMENTS

# ─────────────── Completion ───────────────
autoload -Uz compinit && compinit -d ~/.cache/zcompdump
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Za-z}'          # case-insensitive
zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"
zstyle ':completion:*:descriptions' format '%F{magenta}── %d ──%f'

# Arrow keys search the history with what is already typed
autoload -U up-line-or-beginning-search down-line-or-beginning-search
zle -N up-line-or-beginning-search; zle -N down-line-or-beginning-search
bindkey '^[[A' up-line-or-beginning-search
bindkey '^[[B' down-line-or-beginning-search
bindkey '^[[1;5C' forward-word      # Ctrl+→
bindkey '^[[1;5D' backward-word     # Ctrl+←
bindkey '^[[3~' delete-char

# ─────────────── PATH ───────────────
export PATH="$HOME/.local/bin:$PATH:/var/lib/snapd/snap/bin"
export EDITOR=nvim

# ─────────────── Plugins ───────────────
source /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=#6c7086'

# fzf (Ctrl+R history, Ctrl+T files, Alt+C folders) in the Catppuccin look
if command -v fzf >/dev/null; then
  source <(fzf --zsh)
  export FZF_DEFAULT_OPTS=" \
    --height 45% --layout=reverse --border=rounded --info=inline \
    --color=bg+:#313244,bg:#1e1e2e,spinner:#f5e0dc,hl:#f38ba8 \
    --color=fg:#cdd6f4,header:#f38ba8,info:#cba6f7,pointer:#f5e0dc \
    --color=marker:#b4befe,fg+:#cdd6f4,prompt:#cba6f7,hl+:#f38ba8 \
    --color=selected-bg:#45475a,border:#6c7086"
  command -v fd >/dev/null && export FZF_DEFAULT_COMMAND='fd --type f --hidden --exclude .git' FZF_CTRL_T_COMMAND='fd --type f --hidden --exclude .git'
fi

# ─────────────── Aliases ───────────────
alias update="yay -Syu"
alias clean="sudo pacman -Sc && yay -Yc"
alias cls="clear"
alias ..="cd .."
alias ...="cd ../.."
alias grep="grep --color=auto"
alias v="nvim"
alias ff="fastfetch"
alias hc="nvim ~/.config/hypr/hyprland.lua"

if command -v eza >/dev/null; then
  alias ls="eza --icons --group-directories-first"
  alias ll="eza -lah --icons --git --group-directories-first"
  alias lt="eza --tree --level=2 --icons"
else
  alias ll="ls -lah --color=auto"
fi
command -v bat >/dev/null && alias cat="bat --paging=never --style=plain" && export MANPAGER="sh -c 'col -bx | bat -l man -p'"
command -v lazygit >/dev/null && alias lg="lazygit"

# yazi: change into the folder on exit
y() { local tmp="$(mktemp -t yazi-cwd.XXXXXX)" cwd; yazi "$@" --cwd-file="$tmp"; cwd="$(<"$tmp")"; [ -n "$cwd" ] && [ "$cwd" != "$PWD" ] && cd -- "$cwd"; rm -f -- "$tmp"; }

# ─────────────── Prompt & Navigation ───────────────
command -v zoxide >/dev/null && eval "$(zoxide init zsh --cmd cd)"   # "cd proj" jumps to frequently used folders
command -v atuin >/dev/null && eval "$(atuin init zsh --disable-up-arrow)"   # Ctrl+R = searchable history
eval "$(starship init zsh)"

# Syntax highlighting (always last)
source /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh

# Greeting: always the big Arch logo
fastfetch
export PATH=$PATH:~/go/bin

# cmatrix paints ANSI black → while it runs = kitty background, otherwise not transparent
if [[ -n $KITTY_WINDOW_ID ]]; then
  cmatrix() {
    printf '\e]4;0;%s\a' "$(awk '$1=="background"{print $2}' ~/.config/kitty/kitty.conf)"
    { command cmatrix "$@" } always { printf '\e]104;0\a' }
  }
fi
