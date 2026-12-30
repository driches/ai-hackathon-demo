# Set up the tutorial on Windows

You can read the [field guide](README.md) without installing anything.
To run the examples, choose **one** route below. Both give you a Linux
terminal, so you can paste the later commands exactly as printed, including
`.venv/bin/python` and blocks that end in `PY`.

- **[Use a browser](#use-a-browser)** if you have a GitHub account
  and want to try the demo without installing software.
- **[Use Ubuntu on your PC](#use-ubuntu-on-your-pc)** if you want
  to keep the project locally or use it offline after setup.

You won't need a separate Windows installation of Python, Docker, a model
or an AI account for the core exercises.

## Use a browser

[GitHub Codespaces](https://docs.github.com/en/codespaces/quickstart)
gives you a computer in the cloud with a code editor and terminal. Check
[your usage allowance](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)
first. Compute and storage can cost money. Choose Ubuntu below if you
prefer to avoid cloud usage.

1. Sign in to GitHub and [open the demo in Codespaces](https://codespaces.new/driches/ai-hackathon-demo).
2. Keep the `main` branch, select **Create codespace** and wait for the
   editor to open. GitHub has already copied the project for you.
3. In the editor, choose **Terminal → New Terminal** if the bottom panel
   isn't open. Click inside the terminal. Keep this tab open beside the guide.

[Skip to the shared setup](#install-the-tools-and-try-one-question).
There is no need to clone the project again.

## Use Ubuntu on your PC

The **Windows Subsystem for Linux (WSL)** lets you open a Linux terminal
from the Start menu. These steps assume Windows 11 or Windows 10 version
2004 or later, build 19041 or higher. If you already have Ubuntu in WSL,
skip the PowerShell step.

1. Open Start, search for **PowerShell** and choose **Run as administrator**.
   Run this one command in PowerShell.

```powershell
wsl --install -d Ubuntu
```

2. Restart Windows if prompted, then open **Ubuntu** from Start. On first
   launch, choose a Linux username and password. The password stays invisible
   as you type. Press Enter when done.
3. Use the **Ubuntu window** for every remaining command. Install Git to
   download the code, Make to run project tasks and curl to fetch the installer.
   Enter your Linux password if asked.

```sh
sudo apt update && sudo apt install -y ca-certificates curl git make
```

4. Download the project into your Linux home folder. If you've already cloned
   it here, use just `cd ~/ai-hackathon-demo`.

```sh
cd ~
git clone https://github.com/driches/ai-hackathon-demo.git
cd ai-hackathon-demo
```

If Windows blocks installation, see [Microsoft's WSL instructions](https://learn.microsoft.com/en-us/windows/wsl/install)
or switch to the browser route. A managed PC may require help from IT.

## Install the tools and try one question

Both routes meet here. In the **Codespaces terminal** or **Ubuntu**,
paste this block. It checks your folder and uses the
[official uv installer](https://docs.astral.sh/uv/getting-started/installation/)
if needed. uv downloads a compatible Python when necessary.

```sh
ls Makefile main.py
if ! command -v uv >/dev/null; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="$HOME/.local/bin:$PATH"
uv --version
```

Look for both filenames and a uv version. If either file is missing,
[check your folder](terminal.md#check-your-location). Now run the following
block. The first run needs internet access.

```sh
make setup
make check
.venv/bin/python main.py "How many CubeSats?"
```

Look for **Ready**, a passing test summary, then **Artemis I mission
objectives** and a plan to deploy **10 CubeSats**. You have completed
setup. If you came from a lesson, return to it with this terminal still
open. Otherwise, **[continue with Part 1, step 2](../tutorial.md#2-ask-two-questions)**.

## Keep going in the same terminal

- **Pasting commands.** Try Ctrl+Shift+V or right-click to paste. If you
  see `PS C:`, switch back to Ubuntu or the browser terminal. If you see
  `Ask >`, type `quit` before running another command.
- **Opening files.** In Ubuntu, run `explorer.exe .` to open the current
  folder in Windows, including the practice folder in
  [Part 2](../tutorial-build.md#2-start-a-new-program). In Codespaces,
  run `code desk.py` after creating that file. Save changes with Ctrl+S.
  Copy your work out of the temporary practice folder before you finish.
- **Optional exercises.** For a first pass, skip Docker and live models.
  A server running on your Windows PC is separate from your codespace.
  The simulated answers work in either route.
- **Coming back.** Reopen Ubuntu and run `cd ~/ai-hackathon-demo`, or
  resume your environment from [Your codespaces](https://github.com/codespaces).
  If you closed a terminal, repeat the block that sets variables such as
  `NOTES_ONLY` before using them.

When you finish in the browser, use the **…** menu in
[Your codespaces](https://github.com/codespaces) to
[stop the codespace](https://docs.github.com/en/codespaces/developing-in-a-codespace/stopping-and-starting-a-codespace).
Storage still counts while stopped. Delete the codespace only after saving
anything you want to keep elsewhere.
