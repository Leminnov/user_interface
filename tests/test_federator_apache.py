"""Apache snippet of the federator (templates/bluebanquise-webui-federator.conf.j2), rendered with
the role's values: the logged-out page is served next to the packs, without login."""

import os
import posixpath

import jinja2
import pytest

from conftest import REPOSITORY

TEMPLATES = os.path.join(REPOSITORY, 'collections', 'management', 'roles', 'bluebanquise_federator', 'templates')


def render(**values):
    environment = jinja2.Environment(loader=jinja2.FileSystemLoader(TEMPLATES), undefined=jinja2.StrictUndefined)
    environment.filters['dirname'] = posixpath.dirname
    environment.filters['bool'] = bool
    values = dict({'ansible_managed': 'managed', 'bluebanquise_federator_api_socket': '/run/bluebanquise-webui/cluster.sock',
                   'bluebanquise_federator_lib_path': '/usr/lib/bluebanquise/bluebanquise-federator'}, **values)
    return environment.get_template('bluebanquise-webui-federator.conf.j2').render(**values)


@pytest.mark.parametrize('prefix, page', [('/webui/cluster', '/webui/logged-out'), ('/hpc1/webui/cluster', '/hpc1/webui/logged-out')])
def test_logged_out_page_alias(prefix, page):
    text = render(bluebanquise_federator_url_prefix=prefix)
    assert 'Alias "{}" "/usr/lib/bluebanquise/bluebanquise-federator/public/logged-out.html"'.format(page) in text
    assert '<Directory "/usr/lib/bluebanquise/bluebanquise-federator/public">\n  Require all granted\n</Directory>' in text
    # The packs themselves stay behind the daemons (and their login)
    assert 'ProxyPass "{}/"'.format(prefix) in text


def test_logged_out_page_file_exists():
    path = os.path.join(REPOSITORY, 'collections', 'management', 'roles', 'bluebanquise_federator', 'files', 'public', 'logged-out.html')
    with open(path) as f:
        assert 'You are logged out' in f.read()
