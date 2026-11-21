
import sys
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

import receive_flows

real_connect = receive_flows.connect_ssh
attempts = 0


def simulated_connection():
    global attempts
    attempts += 1

    if attempts == 1:
        raise OSError("Simulated SSH interruption")

    if attempts == 3:
        raise KeyboardInterrupt

    return real_connect()


with patch.object(
    receive_flows,
    "connect_ssh",
    side_effect=simulated_connection,
), patch.object(
    receive_flows,
    "receive_all_files",
    wraps=receive_flows.receive_all_files,
) as successful_poll:

    receive_flows.main()

    poll_count = successful_poll.call_count


print("Connection attempts:", attempts)
print("Successful retrieval cycles:", poll_count)

passed = attempts == 3 and poll_count == 1
print("RESULT:", "PASS" if passed else "FAIL")
