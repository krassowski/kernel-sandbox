# Sandboxed Jupyter kernels

[![Tests](https://github.com/krassowski/kernel-sandbox/actions/workflows/tests.yml/badge.svg)](https://github.com/krassowski/kernel-sandbox/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/kernel-sandbox)](https://pypi.org/project/kernel-sandbox/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](https://github.com/krassowski/kernel-sandbox/blob/main/LICENSE)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/krassowski/kernel-sandbox/main?urlpath=lab/tree/binder/demo.ipynb)

Run any Jupyter kernel inside the operating system's own sandbox. Code in a notebook can read and write the notebook's folder, but it cannot read the rest of your home folder, reach the Internet, or see the Jupyter server's tokens.

![A plain kernel and a sandboxed kernel run the same four cells side by side in JupyterLab. Both list the notebook's folder. Only the plain kernel lists the folders next to it, prints the SSH key from the home folder, and reaches example.com.](https://raw.githubusercontent.com/krassowski/kernel-sandbox/main/screenshots/sandbox-kernels.gif)

A kernel provisioner starts the kernel's own command under bubblewrap or Landlock on Linux, Seatbelt (through `sandbox-exec`) on macOS, or a process security environment on Windows 11, so there is no container, virtual machine or image to set up. The kernel sees:

- the notebook's folder and a cache folder of its own, read-write;
- its environment and the system, read-only;
- an empty home folder and an empty `/tmp`.

Under bubblewrap and on macOS the kernel has no network access. On Windows it cannot reach other computers, but it can reach servers on your own computer. Under Landlock it can send UDP packets to any address. See [Limitations](#limitations) for both.

## Requirements

The sandbox needs a supported operating system and a Jupyter client that starts kernels through [kernel provisioners](https://jupyter-client.readthedocs.io/en/latest/provisioning.html).

The supported operating systems are:

- Linux, with one of:
  - bubblewrap. On Ubuntu 24.04, an administrator has to enable bubblewrap's AppArmor profile once. Ubuntu 25.04 and later enable it by default.
  - Landlock, on Linux 6.7 or later, for containers where bubblewrap cannot run: see [Containers where bubblewrap cannot run](#containers-where-bubblewrap-cannot-run).
- macOS.
- Windows 11 24H2 or 25H2, with the update of September 2026 or a later one (build 26100.9550 or 26200.9550).
  - On Windows 10, or without that update, run JupyterLab in WSL2.

<details>
<summary>How to enable bubblewrap's AppArmor profile on Ubuntu 24.04</summary>

Ubuntu 24.04 ships the profile disabled, in the `apparmor-profiles` package:

```bash
sudo apt install apparmor-profiles
sudo cp /usr/share/apparmor/extra-profiles/bwrap-userns-restrict /etc/apparmor.d/
sudo apparmor_parser -r /etc/apparmor.d/bwrap-userns-restrict
```

The profile denies capabilities to the programs that bubblewrap starts, so it keeps the protection of Ubuntu's [restriction on user namespaces](https://documentation.ubuntu.com/release-notes/24.04/). An unconfined profile for bubblewrap, or the sysctl `kernel.apparmor_restrict_unprivileged_userns=0`, lets any program [bypass that restriction](https://bugs.launchpad.net/ubuntu/+source/apparmor/+bug/2046844).

</details>

Jupyter clients that start kernels through kernel provisioners include:

- Jupyter Server 2.13 or later, which runs JupyterLab, Jupyter Notebook 7, nbclassic, Voilà and JupyterLab Desktop;
- tools that run notebooks with nbclient, such as `jupyter nbconvert --execute`, papermill and Quarto;
- an editor that is connected to a Jupyter server, such as VS Code with "Existing Jupyter Server".

VS Code with a local kernel, Positron, Zed, nteract, emacs-jupyter and CoCalc's own notebooks start the kernel's command themselves and ignore kernel provisioners, so the sandbox does **not** work in them.
A sandboxed kernelspec fails to start there with an error, instead of running without the sandbox.
Spyder starts only its own kernel, so it cannot use a sandboxed kernelspec.

## Usage

Install the package in the environment of the Jupyter server:

```bash
pip install kernel-sandbox
```

To sandbox an installed kernel, make a sandboxed copy of its kernelspec:

```bash
python -m kernel_sandbox python3
python -m kernel_sandbox xr
```

This adds "Python 3 (ipykernel, sandboxed)" next to "Python 3 (ipykernel)", and "R 4.4.3 (xr, sandboxed)" next to "R 4.4.3 (xr)".

To let a sandboxed kernel read a folder outside the notebook's folder, such as a shared data folder, pass the folder with `--read-only` when you make the copy:

```bash
python -m kernel_sandbox python3 --read-only ~/data
```

Repeat the option for each additional folder. The copy keeps the list in `metadata.kernel_provisioner.config.read_only` of its `kernel.json`, where you can edit it later.

The sandbox ignores three folders even when you list them, and logs a warning: the home folder itself, `/tmp`, and any folder that holds Jupyter's runtime folder.

<details>
<summary>How to write a sandboxed kernelspec by hand</summary>

A sandboxed kernelspec needs two entries in its `kernel.json`:

- `metadata.kernel_provisioner.provisioner_name` names the provisioner `kernel-sandbox`, which starts the kernel in the sandbox.
- `argv` starts with the guard, `kernel_sandbox.guard`. In a client that ignores kernel provisioners, the guard makes the kernel fail to start instead of running without the sandbox (see [Requirements](#requirements)).

Replace `/path/to/python` with the Python that has kernel-sandbox installed:

```json
"argv": [
  "/path/to/python", "-m", "kernel_sandbox.guard", "--",
  "python", "-m", "ipykernel_launcher", "-f", "{connection_file}"
],
"metadata": {
  "kernel_provisioner": {
    "provisioner_name": "kernel-sandbox"
  }
}
```

</details>

### Containers where bubblewrap cannot run

bubblewrap mounts folders, and many containers refuse mounts, as the containers of mybinder.org do. There the kernel can run under [Landlock](https://docs.kernel.org/userspace-api/landlock.html), a security module of the Linux kernel that needs no mounts and no privileges. Landlock needs Linux 6.7 or later. Set it in the configuration of the Jupyter server:

```python
c.SandboxProvisioner.linux_sandbox = "landlock"
```

Landlock confines the kernel less than bubblewrap, and some programs do not work under it: see [Limitations](#limitations).

## Limitations

The sandboxed kernel cannot yet:
- install packages (e.g. `%pip install`), because the environment is read-only,
- download data or call web APIs,
- use a GPU.

Each of these widens the attack surface that the sandbox has to protect, so they are planned as options, off by default: see [Future plans](#future-plans).

On Linux and macOS the kernel has to listen on Unix sockets (ZeroMQ's IPC transport), as ipykernel, IRkernel, the xeus kernels and IJulia can.
A kernel that supports only TCP, such as IHaskell or Deno's kernel, does not work in the sandbox on these systems.

Under Landlock, in containers where bubblewrap cannot run:

- The kernel can send UDP packets, which DNS uses, to any address, and it can reach more of the system than under bubblewrap: see the table below.
- `multiprocessing` pools do not work, because the kernel cannot use `/dev/shm`, which every program of the user shares.
- The kernel does not start when the notebook's folder holds a `.git`, or the environment of the kernel or of the Jupyter server. A Landlock rule can only add rights, so these cannot stay read-only inside a folder that the kernel writes. The error says why.

<details>
<summary>What the kernel can reach under Landlock</summary>

| What the kernel can reach | Under bubblewrap | Under Landlock |
|--|--|--|
| The user's files outside the notebook's folder | none | none to read or list, but it can tell whether a file exists, and its size |
| Other processes | none | their command lines, not their environment |
| TCP | none | none |
| UDP, which DNS uses | none | any address |
| Unix sockets of other programs, such as the D-Bus session bus | none | those it can name by their path |
| Abstract Unix sockets, and signals to other processes | none | any, before Linux 6.12 |
| `/tmp` and the home folder | its own, empty | none: temporary files go to its private folder |
| `/dev/shm`, which `multiprocessing` pools need | its own | none, because every program of the user shares it |

</details>

On macOS, the sandbox depends on `sandbox-exec`, which Apple has deprecated. macOS 26 still ships it, and the Seatbelt sandbox under it also confines every App Store app and Chromium's renderers.

<details>
<summary>Why the App Sandbox does not replace it</summary>

The [man page of `sandbox-exec`](https://keith.github.io/xcode-man-pages/sandbox-exec.1.html) recommends the App Sandbox instead. The App Sandbox confines an app that is signed with its entitlements, and fixes what the app can reach when the app is built. A kernel is any program of the user's environment, such as Python or R, and the folder that it needs changes with each notebook.

The deprecation covers the command and the functions of `<sandbox.h>`, while Seatbelt itself stays in use. [apple/containerization#737](https://github.com/apple/containerization/issues/737) asks Apple for a timeline and a replacement, and Feedback `FB24765111` tracks the request.

</details>

On Windows:

- The kernel can reach every server on your own computer's loopback address (127.0.0.1), such as a local model server.
- Interrupts reach Python kernels that run a module, as ipykernel does. Another kernel stops at an interrupt only if it handles interrupt messages.
- When a sandboxed kernel starts another program, such as with `!pip` or `subprocess`, Windows keeps part of that kernel's sandbox in memory after the kernel stops, until Windows restarts ([microsoft/mxc#1840](https://github.com/microsoft/mxc/issues/1840)). In that issue, Windows refused to create more sandboxes after about 3,300 of these leftovers, and no sandboxed kernel could start until Windows restarted.

<details>
<summary>Why the kernel can reach servers on your computer on Windows</summary>

The kernel listens on ports of 127.0.0.1 because the Windows wheels of pyzmq lack ZeroMQ's IPC transport. The wheels have left it out since pyzmq 26.2, after crashes of libzmq 4.3.5 on Windows ([zeromq/libzmq#4730](https://github.com/zeromq/libzmq/issues/4730)), and pyzmq waits for a libzmq release that fixes them before it turns it back on ([zeromq/pyzmq#2026](https://github.com/zeromq/pyzmq/issues/2026)). The Jupyter server can connect to the kernel's ports only when the sandbox opens loopback in both directions, so the kernel can also reach every other server on 127.0.0.1.

</details>

## Security

The sandbox systems used here, bubblewrap and Seatbelt, are battle-tested. They also confine:

- every Flatpak app, on Linux;
- Chromium's renderers, on macOS;
- the commands of AI coding agents: OpenAI's Codex, and Anthropic's [sandbox-runtime](https://github.com/anthropics/sandbox-runtime), which Claude Code uses.

The macOS profile here starts from Codex's Seatbelt profiles, which draw on Chromium's.

The process security environment of Windows 11 is much younger: Windows has it from its updates of August 2026. Microsoft's [MXC](https://github.com/microsoft/mxc) uses it, and OpenAI's Codex and Anthropic's sandbox-runtime can use it.

### Secure does not mean impenetrable

A vulnerability in the operating system's kernel could let code escape this kind of sandbox. Containers and virtual machines are not bullet-proof either: a vulnerability in the Linux kernel, or in a hypervisor and its virtual devices, could let code escape them.

For high-risk work, combine the layers: run JupyterLab with the sandboxed kernel inside a virtual machine, so that an escape needs a vulnerability in both.

### What a Python kernel reads outside the notebook's folder

A Python kernel reads every folder on its import path, and some of them can be outside its environment.
A package installed in editable mode (`pip install -e`) puts its project folder there, so the kernel reads that whole folder, with files such as a `.env` or `.git/config`.
When the kernel starts, the Jupyter server lists these folders in its log.

### Files from the sandbox are untrusted outside it

Files that the sandboxed kernel writes in the notebook's folder are untrusted outside the sandbox. This includes scripts and notebooks that you later run with a plain kernel, and the virtual environment of another kernel, such as a `.venv` that a plain kernel uses: its code runs as soon as that kernel starts.

The sandbox cannot protect a notebook's folder that is itself on the Jupyter server's import path, because protecting it would make the whole folder read-only for the kernel.
A file that the kernel saves there under the name of a module, such as `random.py`, runs in the server, outside the sandbox, the next time the server imports that module.
The folder is on the server's import path when the server is started with `python -m jupyterlab` from that folder, as JupyterLab Desktop does in its working directory, or when `PYTHONPATH` lists the folder.
The Jupyter server then logs a warning.
To avoid it, start the server with `jupyter lab` or `python -P -m jupyterlab` and keep the folder out of `PYTHONPATH`, or keep your notebooks in a subfolder.

<details>
<summary>What the kernel cannot change in the notebook's folder</summary>

Programs outside the sandbox run code from a few places in the notebook's folder, so the kernel gets these places read-only:
the folder's `.git`, the kernel's own environment, and the Jupyter server's environment.

This covers a `.git` that exists when the kernel starts.
In a folder without one, such as a subfolder of a repository, the kernel can create a `.git`, and git then runs the hooks and programs that it names when you use git in that folder.

</details>

### Output runs outside the sandbox

JupyterLab renders the output of a cell in your browser, outside the sandbox.
JavaScript in an output runs in JupyterLab's page with your session, which can open a terminal or start a kernel without the sandbox.
[jupyterlab/jupyterlab#20569](https://github.com/jupyterlab/jupyterlab/issues/20569) proposes sandboxing such scripts.

### Other users of the machine

The sandbox protects your files from the code that the kernel runs, but it does not protect the kernel from other users of the same machine. Keep Jupyter's runtime folder private, as it is by default. Each kernel gets a private folder inside the runtime folder, and the kernel runs code from it, such as IPython's startup files. On Windows, an unpatched Python (3.11 before 3.11.10, or 3.12 before 3.12.4: [CVE-2024-4030](https://www.cve.org/CVERecord?id=CVE-2024-4030)) gives that private folder the permissions of the runtime folder. If other users can write the runtime folder, they can then put code in the kernel's private folder, so run the Jupyter server with a patched Python.

## Future plans

- An option to allow package installs, from a package index only.
- An option to allow network access, to all hosts or to a list of hosts.
- GPU access.
- Interrupts on Windows for kernels that are not Python.
- An indicator in JupyterLab that shows whether a kernel runs in a sandbox.
- A move to a Jupyter organization on GitHub: [jupyter-ai-contrib/team-compass#4](https://github.com/jupyter-ai-contrib/team-compass/issues/4).

## Comparison

Other tools that confine a local kernel:

| Project | Sandbox | Kernels | Files the kernel can reach | Network access |
|--|--|--|--|--|
| This one | bubblewrap or Landlock on Linux, Seatbelt on macOS, a process security environment on Windows 11 | any kernelspec | the notebook's folder; its environment and the folders you list, read-only | none; on Windows, the host's loopback |
| [ipybox](https://github.com/gradion-ai/ipybox) | sandbox-runtime: bubblewrap on Linux, Seatbelt on macOS | IPython | reads all files but `.env`; writes the working folder | domains on an allowlist |
| [agora-workbench](https://github.com/microsoft/agora-workbench), isolated mode | a Linux network namespace | Workbench's own | all of the user's files | none |
| [Gateway Provisioners](https://github.com/jupyter-server/gateway_provisioners) | a Docker container | any kernel in an image | the container's files | the container's network |
| [JupyterLite](https://github.com/jupyterlite/jupyterlite) kernels | the browser | Pyodide and xeus kernels | the browser's storage | the browser's, under CORS |

> Based on each project's documentation.

<details>
<summary>Why not build on MXC?</summary>

Microsoft's [MXC](https://github.com/microsoft/mxc) also runs a program under bubblewrap on Linux, Seatbelt on macOS and a process security environment on Windows 11. This package calls these sandboxes itself, because:

- MXC has SDKs for Rust, .NET and Node but not for Python, so this package would have to ship MXC's native programs for each system and processor instead of one Python wheel.
- MXC's Windows releases send diagnostic data to Microsoft at each run, and neither users nor administrators can turn it off.
- MXC has no Landlock backend, so kernels would not run in containers that refuse mounts, such as those of mybinder.org.

</details>

<details>
<summary>Earlier projects that confined Jupyter kernels</summary>

This sandbox does not use their code.

| Year | Project | Sandbox | Used for |
|--|--|--|--|
| 2011 | [SageMathCell](https://github.com/sagemath/sagecell) | a separate user account | running public Sage code |
| 2017 | [Enterprise Gateway](https://github.com/jupyter-server/enterprise_gateway) | Docker, Kubernetes, YARN | remote kernels on clusters |
| 2018 | [isolate-namespace](https://github.com/AaltoSciComp/isolate-namespace) | Linux namespaces | autograding with nbgrader |
| 2019 | [jupyter-docker-kernel](https://github.com/AaltoSciComp/jupyter-docker-kernel) | Docker | autograding |
| 2020 | [dockernel](https://github.com/MrMino/dockernel) | Docker | kernels from Docker images |
| 2024 | [E2B Code Interpreter](https://github.com/e2b-dev/code-interpreter) | a Firecracker microVM, in E2B's cloud | AI apps |
| 2025 | [Jupyter under firejail](https://bnikolic.co.uk/blog/python/firejail/2025/03/05/python-isolated.html) | firejail, around the whole server | an isolated Python project |
| 2025 | [jupyter_mcp_stdio_guard](https://github.com/agentydragon/ducktape/tree/639663e7114134eac0119f2d115fa802fe021cb4/llm/mcp/jupyter_mcp_stdio_guard) | Seatbelt | a Jupyter MCP server |
| 2025 | [ipybox](https://github.com/gradion-ai/ipybox) | sandbox-runtime | AI agents |
| 2026 | [CellForge](https://github.com/Subbok/CellForge) | bubblewrap | a notebook app |
| 2026 | [grasp-agents](https://github.com/grasp-technologies/grasp-agents) | Seatbelt, sandbox-runtime | AI agents |
| 2026 | [Claudette](https://github.com/kleeorin/Claudette) | bubblewrap | Claude sessions and their kernels |
| 2026 | [mote](https://github.com/bushihelmy-crypto/mote) | bubblewrap | AI agents |
| 2026 | [Tenki Sandbox provisioner](https://github.com/fichie23/jupyter_client/pull/1) | a microVM | a provisioner example |
| 2026 | [dsh-plugins](https://github.com/hy-sde/dsh-plugins) | bubblewrap, Landlock, Seatbelt | AI agents |

</details>

## Development

Install a clone in editable mode, with the test dependencies, and run the tests:

```bash
pip install --editable ".[test]"
python -m pytest
```

pytest skips the tests of a sandbox that the system does not have, such as the macOS and Windows tests when it runs on Linux. CI runs the tests on Linux, macOS and Windows 11 on ARM.

## Acknowledgments

- The developers of OpenAI's Codex wrote the [Seatbelt profiles of Codex](https://github.com/openai/codex/tree/67a709665ac7b50311b93e32612c9a8281684787/codex-rs/sandboxing/src) that the macOS profile starts from, and the two rules at its end. Their base profile draws on the sandbox policy of Chromium's renderers. The profiles are in `kernel_sandbox/codex/` unchanged, with their Apache-2.0 licence and notice.
- The developers of [bubblewrap](https://github.com/containers/bubblewrap), the sandbox of Flatpak, wrote the tool that confines the kernel on Linux.
- Mickaël Salaün and the developers of [Landlock](https://landlock.io/) wrote the module of the Linux kernel that confines the kernel where bubblewrap cannot run.
- Microsoft's [MXC](https://github.com/microsoft/mxc) publishes the format of the policy that the Windows sandbox passes to Windows. The sandbox follows that format, so `kernel_sandbox/mxc/LICENSE` carries MXC's MIT licence.
- Kevin Bates designed the [kernel provisioners](https://jupyter-client.readthedocs.io/en/latest/provisioning.html) of `jupyter-client`, through which the sandbox starts any kernel.
- The sandbox was written for [Whybook](https://github.com/openteams-ai/whybook), a JupyterLab extension for data analysis, in which it runs the kernel "Python 3 (sandboxed)". It was developed in Whybook's repository, and its commits there are part of the history of this one.
