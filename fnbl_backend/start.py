"""Where FNBL starts, also when the file manager calls it. Imports as little as possible:
Explorer waits until the command answers, and loading Qt would take too long."""

import sys
from pathlib import Path

if __name__ == "__main__":
    # Run as a file, which works without being installed. The modules of this folder must
    # not hide others with the same name.
    sys.path[0] = str(Path(__file__).resolve().parent.parent)

EXPLORER_OPTION = "--explorer-command"  # only used by the registration on Windows


def main() -> int:
    files = None
    if EXPLORER_OPTION in sys.argv[1:]:
        from fnbl_backend.explorer_command import receive_files

        files = receive_files()
        if not files:
            return 0

    from fnbl_backend.app import main as run

    return run(files)


if __name__ == "__main__":
    sys.exit(main())
