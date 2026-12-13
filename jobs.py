"""Background jobs with progress the admin can show: theme imports, R2 uploads, publishing.

    job = jobs.start('Uploading to R2', fn, user)        fn(job) runs in a thread
    job.step('Converting pictures', done=3, total=40)    what is happening now
    job.log('Converted hero.jpg to WebP')                a line in the job's log
    GET /api/jobs?id=<id>  ->  job.public()
"""
import secrets
import threading
import time
import traceback

_jobs = {}
_lock = threading.Lock()


class Job:
    def __init__(self, title, user):
        self.id = secrets.token_hex(8)
        self.title, self.user = title, user
        self.state = 'running'          # running, done, failed
        self.message, self.done, self.total = 'Starting…', 0, 0
        self.lines, self.result, self.error = [], None, ''
        self.started, self.finished = time.time(), None

    def step(self, message, done=None, total=None):
        self.message = message
        if done is not None:
            self.done = done
        if total is not None:
            self.total = total

    def log(self, line):
        self.lines.append(line)
        del self.lines[:-300]

    def public(self):
        return {'id': self.id, 'title': self.title, 'state': self.state, 'message': self.message, 'done': self.done,
                'total': self.total, 'log': self.lines[-80:], 'result': self.result, 'error': self.error,
                'seconds': round((self.finished or time.time()) - self.started, 1)}


def start(title, fn, user=''):
    job = Job(title, user)
    with _lock:
        _jobs[job.id] = job
        for k in [k for k, j in _jobs.items() if j.finished and time.time() - j.finished > 3600]:
            _jobs.pop(k)

    def run():
        try:
            job.result = fn(job)
            job.state = 'done'
            if job.message == 'Starting…':
                job.message = 'Done'
        except Exception as e:
            job.state, job.error = 'failed', str(e) or e.__class__.__name__
            job.message = 'Failed'
            job.log(traceback.format_exc(limit=4))
        job.finished = time.time()

    threading.Thread(target=run, daemon=True, name=f'job-{job.id}').start()
    return job


def get(job_id):
    return _jobs.get(job_id)


def running():
    return [j.public() for j in _jobs.values() if j.state == 'running']
