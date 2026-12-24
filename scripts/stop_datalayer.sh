#!/usr/bin/env bash
# Stop the plant runner, the gateway, the recorder and the helpers of episode 42 (not the docker containers).
for pid in $(pgrep -f -- "-m (datalayer\.(run_plant|gateway|recorder)|ml\.(predict|inspect)|fleet\.control)"); do
  case "$(cat /proc/$pid/comm 2>/dev/null)" in
    python*) kill -TERM "$pid" ;;          # only real Python processes, never the shell that typed the name
  esac
done
exit 0
