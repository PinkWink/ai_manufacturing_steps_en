#!/usr/bin/env bash
# Stop the plant runner, the gateway and the recorder (not the docker containers).
for pid in $(pgrep -f -- "-m datalayer\.(run_plant|gateway|recorder)"); do
  case "$(cat /proc/$pid/comm 2>/dev/null)" in
    python*) kill -TERM "$pid" ;;          # only real Python processes, never the shell that typed the name
  esac
done
exit 0
