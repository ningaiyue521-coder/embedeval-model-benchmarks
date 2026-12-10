"""Windows server executable entry. No model calls and no automatic browser launch."""
import sys
from arena.__main__ import main

if __name__ == "__main__":
    if len(sys.argv) == 1:
        sys.argv.append("serve")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
