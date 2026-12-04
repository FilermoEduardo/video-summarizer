#!/bin/bash
# Bloqueia edição de segredos e, com .claude/FIX_MODE presente, de arquivos de teste.
input=$(cat)
path=$(echo "$input" | jq -r '.tool_input.file_path // empty')
[ -z "$path" ] && exit 0

case "$path" in
  *.env.example) ;;  # modelo sem segredos pode ser editado [Convenção]
  *.env|*/.env|*/.env.*|*/secrets/*)
    echo "Edição de segredos bloqueada. Peça ao humano para configurar variáveis e secrets." >&2
    exit 2 ;;
esac

if [ -f "${CLAUDE_PROJECT_DIR}/.claude/FIX_MODE" ]; then
  case "$path" in
    */tests/*|*/test/*|*/test_*|*_test.*|*.spec.*|*.test.*)
      echo "Modo de correção: edição de testes bloqueada. Corrija o código, não o teste. Se o teste estiver errado, peça aprovação ao humano." >&2
      exit 2 ;;
  esac
fi
exit 0
