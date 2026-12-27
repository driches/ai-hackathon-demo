# Optional, from the project directory in Bash or Zsh
if [ -f .venv/bin/activate ]; then
    . .venv/bin/activate
else
    echo "Run make setup from the project directory first." >&2
    return 1
fi
