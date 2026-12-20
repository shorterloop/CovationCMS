"""What the Sites screen can do, one method per address of its API. The control panel (panel.py) and the CMS itself (feature.py)
answer with it. They give it: sites, who, body, query, json(data), file(path, name).
"""
import jobs


class Denied(Exception):
    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


class Actions:
    def text(self, name):
        return str(self.body.get(name) or '')

    def sid(self):
        return self.sites.reg.site(int(self.body.get('id') or self.query.get('id') or 0))['id']

    def job(self, title, fn):
        self.json({'job': jobs.start(title, fn, self.who).id})

    def overview(self):
        rows = [self.sites.show(s) for s in self.sites.reg.sites() if s['state'] != 'making']
        return {'me': self.who, 'sites': [r for r in rows if r['state'] != 'trash'], 'trash': [r for r in rows if r['state'] == 'trash'],
                'needsDatabase': self.sites.needs_mysql(), 'templates': self.sites.templates(), 'version': self.sites.describe_version(self.sites.version),
                'base': self.sites.base()}

    # ---- sites
    def get_site(self):
        self.json(self.sites.show(self.sites.reg.site(self.sid()), full=True))

    def get_job(self):
        j = jobs.get(self.query.get('id', ''))
        if not j:
            raise Denied('It was interrupted by a restart. Look at the site to see how far it came.', 404)
        self.json({k: v for k, v in j.public().items() if k != 'log'})

    def post_sites_create(self):
        who, name, template = self.who, self.text('name'), self.text('template')
        self.job('Creating the site', lambda job: self.sites.create(job, who, name, template))

    def post_sites_bring_in(self):
        who, name, folder = self.who, self.text('name'), self.text('folder').strip()
        db = None if folder else {'name': self.text('database'), **{k: self.text(k) for k in ('host', 'user', 'password', 'prefix')}}
        self.job('Bringing the site in', lambda job: self.sites.bring_in(job, who, name, folder, db))

    def post_site_restore(self):
        who, sid, backup, name = self.who, self.sid(), self.text('backup'), self.text('name')
        self.sites.backup_path(sid, backup)
        self.job('Restoring the backup', lambda job: self.sites.copy_backup(job, who, sid, backup, name))

    def post_site_backup(self):
        who, sid = self.who, self.sid()

        def run(job):
            job.step('Making a backup')
            name = self.sites.backup(sid, 'manual')
            self.sites.reg.log(who, sid, 'Made a backup')
            return {'backup': name}
        self.job('Backing up', run)

    def _simple(self, title, fn):
        who, sid = self.who, self.sid()

        def run(job):
            job.step('This takes a few seconds')
            fn(who, sid)
        self.job(title, run)

    def post_site_pause(self):
        self._simple('Pausing the site', self.sites.pause)

    def post_site_start(self):
        self._simple('Starting the site', self.sites.resume)

    def post_site_restart(self):
        self._simple('Restarting the site', self.sites.restart)

    def post_site_main(self):
        self._simple('Making it the main site', self.sites.make_main)

    def post_site_undelete(self):
        self._simple('Bringing the site back', self.sites.undelete)

    def post_site_update(self):
        who, sid, back = self.who, self.sid(), bool(self.body.get('back'))
        self.job('Going back' if back else 'Updating the site', lambda job: self.sites.update(job, who, sid, back))

    def post_sites_update(self):
        who = self.who
        self.job('Updating all sites', lambda job: self.sites.update_all(job, who))

    def post_site_rename(self):
        self.sites.rename(self.who, self.sid(), self.text('name'))
        self.json({})

    def typed(self):
        sid = self.sid()
        if self.text('name').strip() != self.sites.reg.site(sid)['name']:
            raise ValueError('Type the name of the site exactly')
        return sid

    def post_site_delete(self):
        who, sid = self.who, self.typed()
        self.job('Deleting the site', lambda job: self.sites.delete(job, who, sid))

    def post_site_purge(self):
        self.typed()
        self._simple('Removing the site for good', self.sites.purge)

    def post_backup_delete(self):
        self.sites.delete_backup(self.who, self.sid(), self.text('backup'))
        self.json({})

    def get_backup_download(self):
        sid, name = self.sid(), self.query.get('backup', '')
        path = self.sites.backup_path(sid, name)
        self.sites.reg.log(self.who, sid, f'Downloaded the backup {name}')
        self.file(path, f'{self.sites.reg.site(sid)["slug"]}-{name}')

    # ---- settings
    def settings_shown(self):
        m = self.sites.mysql_settings()
        db = {'host': m.get('socket') or f'{m["host"]}:{m["port"]}', 'user': m['user'], 'own': bool(self.sites.reg.get('mysql').get('own'))} if m else None
        return {'base': self.sites.base(), 'apart': self.sites.apart(), 'mysql': db, 'home': str(self.sites.home), 'me': self.who, 'events': self.sites.reg.events(limit=100)}

    def post_settings_address(self):
        self.sites.set_base(self.text('base'))
        who = self.who
        self.sites.reg.log(who, None, f'Changed the address to {self.sites.base()}')
        self.addresses_changed(who)

    def post_settings_apart(self):
        if not self.sites.main:
            raise ValueError('Here each site always has its own address')
        who, apart = self.who, bool(self.body.get('apart'))
        self.sites.reg.put('apart', apart)
        self.sites.reg.log(who, None, 'Gave each site an address of its own' if apart else 'Opened every site at the address of the CMS')
        self.addresses_changed(who)

    def addresses_changed(self, who):
        def run(job):                                       # each site knows its own public address
            for s in self.sites.reg.sites():
                if s['state'] == 'running':
                    job.step(f'Restarting {s["name"]}')
                    self.sites.restart(who, s['id'])
        self.job('Changing the address', run)

    def post_settings_database(self):
        self.sites.set_mysql({k: self.text(k) for k in ('host', 'user', 'password')})
        self.sites.reg.log(self.who, None, 'Connected the database server')
        self.json({})
