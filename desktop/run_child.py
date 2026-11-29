"""The work process of the desktop window (open_gate_window.py): runs one of this kit's own scripts, unchanged, and talks to the window.

    python -I -B -X utf8 desktop/run_child.py <kit script> [its arguments]
    (the packaged window: <the app> --child <kit script> [its arguments])

The kit script runs exactly as from its launcher (same file, same arguments, same checks), with two differences only:
  input()    each question the script asks goes to the window as one line, "\\x1e?" + the question, and the answer comes back on standard
             input as one line (the window's dialog). No answer (window closed): end of input, so the script stops as at a console.
  Stop       the window sends "\\x1ecancel": that is Ctrl+C for the script (KeyboardInterrupt), which ends a wait for the camera with
             nothing sent. The window offers it for waits only.
Everything else (the log, the sessions) is the script's own.
"""
import _thread
import builtins
import queue
import runpy
import sys
import threading

MARK = "\x1e"


def main(argv):
    if not argv:
        print("usage: run_child.py <kit script> [arguments]")
        return 2
    script = argv[0]
    try:
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    answers = queue.Queue()

    def read_stdin():
        for line in sys.stdin:
            line = line.rstrip("\r\n")
            if line == MARK + "cancel":
                _thread.interrupt_main()
                continue
            answers.put(line)
        answers.put(None)
    threading.Thread(target=read_stdin, daemon=True).start()

    def ask(prompt=""):
        sys.stdout.write("%s?%s\n" % (MARK, str(prompt).replace("\n", " ")))
        sys.stdout.flush()
        while True:
            try:
                answer = answers.get(timeout=0.5)       # in short waits, so Ctrl+C from the window gets through
                break
            except queue.Empty:
                continue
        if answer is None:
            raise EOFError("no answer from the window")
        print("%s%s" % (prompt, answer))                 # as a console would show it
        return answer
    builtins.input = ask
    sys.argv = [script] + list(argv[1:])
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as exc:
        code = exc.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        print(code)
        return 1
    except KeyboardInterrupt:
        print("Stopped (Ctrl+C from the window).")
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
