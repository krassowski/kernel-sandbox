"""Stops a sandboxed kernelspec from starting without the sandbox.

Its argv starts with `python -m kernel_sandbox.guard --`. The provisioner
removes that part. A client that ignores kernel provisioners, such as VS Code,
runs it, and gets an error in place of a kernel.
"""

from __future__ import annotations

import sys

MESSAGE = (
    "This kernelspec starts its kernel in a sandbox, through jupyter_client's kernel provisioner kernel-sandbox. "
    "The program that started it does not use kernel provisioners, so the kernel would have run without the "
    "sandbox, and it was not started. Use JupyterLab or another client of Jupyter Server, or pick the kernel "
    "without the sandbox."
)


def main() -> int:
    print(MESSAGE, file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
