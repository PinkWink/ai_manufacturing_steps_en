#!/usr/bin/env bash
# Stop the plant runner, the gateway and the recorder (not the docker containers).
for name in run_plant gateway recorder; do
  pkill -INT -f "python.* -m datalayer\.$name" 2>/dev/null
done
exit 0
