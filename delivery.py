"""Whether this CMS may put the site on other servers. A copy of a site holds the same hosting, GitHub and storage keys as
the original, so its first publish would replace the original's live site. CMS_DELIVERY=off (set by the Sites control
panel for a copy) keeps every publish on this server until someone turns it on there."""
import os

WHY = 'This site is a copy, so it only publishes on this server. Make it the main site in the Sites screen to change that.'


def off():
    return os.environ.get('CMS_DELIVERY', '').strip().lower() == 'off'


def check():
    if off():
        raise ValueError(WHY)
