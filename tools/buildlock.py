"""Run tools/preview.py (or tools/build.py) while holding one lock, so builds started by different people or
sessions run one after another and never write the same pages at once.

    python3 tools/buildlock.py preview capabilities/deliver capabilities/roadmap
    python3 tools/buildlock.py build

Waits for the lock (printing once that it waits), then runs the tool with the remaining arguments and passes on
its exit code. The lock is released when the tool ends, even if it fails."""
import fcntl
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LOCK = os.path.join(HERE, '.build.lock')


def main(argv):
    if not argv or argv[0] not in ('preview', 'build'):
        raise SystemExit(__doc__)
    tool = os.path.join(HERE, argv[0] + '.py')
    with open(LOCK, 'w') as fh:
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('buildlock: another build is running, waiting…', flush=True)
            t = time.time()
            fcntl.flock(fh, fcntl.LOCK_EX)
            print('buildlock: got the lock after %ds' % (time.time() - t), flush=True)
        fh.write('%d %s\n' % (os.getpid(), ' '.join(argv)))
        fh.flush()
        return subprocess.call([sys.executable, tool] + argv[1:])


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
