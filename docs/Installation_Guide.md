# Installation Guide

How to install Fair Sail Racing on your own computer.  You don't need any
experience with Python or GitHub, or a GitHub account.

You need:

* a computer with Windows 10 or 11, macOS or Linux
* an internet connection
* a spreadsheet program that can save `.xlsx` files, such as Excel or
  [LibreOffice](https://www.libreoffice.org/) (free).

You install two things, by copying commands from this page:

1. **uv**, a free tool that installs Python programs.  It also gets the right
   version of Python for you, so you don't need to install Python yourself.  If
   you already have Python, it is left alone.
2. **Fair Sail Racing**, which uv downloads from GitHub, the website where the
   program is kept.

## 1. Open a Terminal

A terminal is a window where you type commands.

* **Windows:** click *Start*, type `powershell`, then click *Windows
  PowerShell*.
* **macOS:** press `Command` + `Space`, type `terminal`, then press `Enter`.
* **Linux:** open *Terminal* from your list of applications.

To run a command from this page, copy it, paste it into the terminal and press
`Enter`.  To paste, press `Ctrl` + `V` on Windows, `Command` + `V` on macOS or
`Ctrl` + `Shift` + `V` on Linux.

Wait for each command to finish before you type the next one.  It has finished
when you see a new line waiting for you to type.

## 2. Install uv

**Windows:**

```
winget install --id=astral-sh.uv -e
```

If you are asked to agree to any terms, read them, then type `Y` and press
`Enter` to accept.

**macOS and Linux:**

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Now close the terminal and open a new one.**  The new command isn't found
until you do.  Then check that it worked:

```
uv --version
```

You should see `uv` and a version number.

## 3. Install Fair Sail Racing

Copy the whole line, which is the same for all computers:

```
uv tool install --python 3.14 https://github.com/neiltemperley/fair-sail-racing/archive/refs/heads/main.zip
```

This can take a few minutes.  It has worked when you see `Installed 1
executable: fair-sail-racing`.

Next, make sure that your computer can find the program:

```
uv tool update-shell
```

**Close the terminal and open a new one** again, then check the program:

```
fair-sail-racing --version
```

You should see a version number, such as `0.1.0`.  The program is installed.

## 4. Try It

The program has no window or icon of its own.  You type commands in a terminal
that is open in the folder for your series.

1. Make a new folder for your series, e.g. `My_Series` in your *Documents*.
2. Open a terminal in that folder:
   * **Windows 11:** open the folder, right-click an empty part of it, then
     click *Open in Terminal*.
   * **Windows 10:** open the folder, hold `Shift` and right-click an empty part
     of it, then click *Open PowerShell window here*.
   * **macOS:** open a terminal and type `cd` and a space.  Drag the folder from
     *Finder* onto the terminal, then press `Enter`.
   * **Linux:** right-click an empty part of the folder, then click *Open in
     Terminal*.
3. Make a workbook, which contains an example series:

   ```
   fair-sail-racing make-template --output My_Series.xlsx
   ```

4. Calculate the results:

   ```
   fair-sail-racing calc-series My_Series.xlsx
   ```

   The example runs without any warnings.  To see how the program reports a
   mistake, change a **Boat Number** in *Race 1*, e.g. `1234` to `1243`, save the
   workbook and calculate the results again.  Then change it back.
5. Open the new `Results` folder and double-click any of the files that begin
   with `Fleet_All`.  The results open in your web browser.

To enter your own series, see the [README](../README.md#4-enter-your-own-series)
and the [Scorer's Guide](Scorers_Guide.md).

## Updating

To get the latest version:

```
uv tool install --python 3.14 --reinstall-package fair-sail-racing https://github.com/neiltemperley/fair-sail-racing/archive/refs/heads/main.zip
```

Your workbooks and results aren't changed.

## Uninstalling

```
uv tool uninstall fair-sail-racing
```

Your workbooks and results are kept.

## If Something Goes Wrong

**The terminal says that `uv` or `fair-sail-racing` isn't found or recognised.**
Close every terminal window and open a new one.  If `uv` works but
`fair-sail-racing` doesn't, run `uv tool update-shell`, then open a new terminal.

**The terminal says that `winget` isn't recognised (Windows).**
Install *App Installer* from the Microsoft Store, then open a new terminal.  Or
use another method from the [uv
website](https://docs.astral.sh/uv/getting-started/installation/).

**The download fails.**
Check your internet connection, and that you copied the whole line.  Some work
and school computers block downloads, so try another computer or network.

**The program can't find your workbook.**
The terminal is probably open in a different folder.  Open it in the folder that
contains the workbook, as in [Try It](#4-try-it).

**Something else.**
[Report the problem](https://github.com/neiltemperley/fair-sail-racing/issues)
(you need a free GitHub account for this).  Copy the messages from the terminal,
but remove any sailors' names, because anyone can read the report.

## If You Already Use Python

You can use [pipx](https://pipx.pypa.io/) instead of uv.  The program needs
Python 3.11 to 3.14:

```
pipx install https://github.com/neiltemperley/fair-sail-racing/archive/refs/heads/main.zip
```
