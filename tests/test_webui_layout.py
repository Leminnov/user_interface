"""Layout of every WebUI page (specs/webui-page-layout): the session controls in the top bar, not
in the left menu, the same in every pack."""

import importlib.util
import os
from html.parser import HTMLParser

import pytest
from werkzeug.test import Client

from conftest import REPOSITORY, basic

spec = importlib.util.spec_from_file_location('webui_demo', os.path.join(REPOSITORY, 'resources', 'workflow', 'webui_demo.py'))
webui_demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(webui_demo)

PAGES = ['/webui/cluster/', '/webui/cluster/api-docs', '/webui/supervision/', '/webui/supervision/hosts/c007',
         '/webui/slurm/', '/webui/operation/', '/webui/operation/hosts/c001']
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr',
        'path', 'circle'}


class Page(HTMLParser):
    """For each element with an id, and for some texts: the chain of (tag, class) it is in."""

    def __init__(self):
        super().__init__()
        self.stack = []
        self.ids = {}
        self.texts = []
        self.elements = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elements.append((tag, attrs, list(self.stack)))
        if attrs.get('id'):
            self.ids.setdefault(attrs['id'], []).append(list(self.stack) + [(tag, attrs.get('class', ''))])
        if tag not in VOID:
            self.stack.append((tag, attrs.get('class', '')))

    def handle_startendtag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id'):
            self.ids.setdefault(attrs['id'], []).append(list(self.stack) + [(tag, attrs.get('class', ''))])

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        while self.stack:
            if self.stack.pop()[0] == tag:
                break

    def handle_data(self, data):
        if data.strip():
            self.texts.append((data.strip(), list(self.stack)))


def inside(chain, tag, css_class):
    return any(t == tag and css_class in c.split() for t, c in chain)


@pytest.fixture(scope='module')
def demo(tmp_path_factory):
    cwd = os.getcwd()
    os.chdir(REPOSITORY)
    try:
        yield Client(webui_demo.build_app(str(tmp_path_factory.mktemp('demo'))))
    finally:
        os.chdir(cwd)


def parse(demo, path, user='op'):
    response = demo.get(path, headers=basic(user))
    assert response.status_code == 200
    page = Page()
    page.feed(response.get_data(as_text=True))
    return page


@pytest.mark.parametrize('path', PAGES)
def test_session_controls_in_the_top_bar(demo, path):
    page = parse(demo, path)
    for control in ('display-settings', 'user-menu', 'switch-user', 'about-open', 'logout'):
        assert len(page.ids[control]) == 1, control
        chain = page.ids[control][0]
        assert inside(chain, 'header', 'webui-topbar') and inside(chain, 'nav', 'webui-session'), control
        assert not inside(chain, 'aside', 'webui-menu'), control


@pytest.mark.parametrize('user, level', [('op', 'operator'), ('admin', 'admin')])
def test_user_and_roles_in_the_session(demo, user, level):
    page = parse(demo, '/webui/slurm/', user)
    session_texts = [text for text, chain in page.texts
                     if inside(chain, 'nav', 'webui-session') and not inside(chain, 'details', 'webui-settings')]
    # The user menu button shows the user and roles; its panel repeats them, then the actions
    assert session_texts == [user, level, user, level, 'My access', 'Switch user', 'About', 'Log out']
    menu_texts = [text for text, chain in page.texts if inside(chain, 'aside', 'webui-menu')]
    assert user not in menu_texts and level not in menu_texts and 'Session' not in menu_texts


@pytest.mark.parametrize('path', PAGES)
def test_menu_keeps_packs_and_version(demo, path):
    page = parse(demo, path)
    menu_texts = [text for text, chain in page.texts if inside(chain, 'aside', 'webui-menu')]
    for label in ('Packs', 'Cluster overview', 'Supervision', 'Operation', 'Slurm'):
        assert label in menu_texts, label
    # The recommended order of the demo: supervision, operation, then Slurm
    packs = [text for text in menu_texts if text in ('Supervision', 'Operation', 'Slurm')]
    assert packs == ['Supervision', 'Operation', 'Slurm']
    assert any(text.endswith(' demo') for text in menu_texts)
    brand = [(text, chain) for text, chain in page.texts if inside(chain, 'span', 'webui-brand-text')]
    assert ''.join(text for text, chain in brand) == 'BlueBanquise'
    assert all(inside(chain, 'header', 'webui-topbar') for text, chain in brand)


@pytest.mark.parametrize('path', PAGES)
def test_logo_and_favicon(demo, path):
    """specs/webui-branding: the iceberg before the wordmark, hidden from screen readers (the text
    is the name), and a favicon that needs no request"""
    page = parse(demo, path)
    logos = [(attrs, chain) for tag, attrs, chain in page.elements if tag == 'svg' and 'webui-logo' in attrs.get('class', '').split()]
    assert len(logos) == 1
    attrs, chain = logos[0]
    assert attrs.get('aria-hidden') == 'true' and inside(chain, 'a', 'webui-brand') and inside(chain, 'header', 'webui-topbar')
    icons = [attrs for tag, attrs, chain in page.elements if tag == 'link' and attrs.get('rel') == 'icon']
    assert len(icons) == 1 and icons[0]['href'].startswith('data:image/svg+xml,')
    assert 'prefers-color-scheme' in icons[0]['href'] and len(icons[0]['href']) < 4096


def test_viewer_sees_the_top_bar_on_the_explorer(demo):
    page = parse(demo, '/webui/cluster/api-docs', 'view')
    assert inside(page.ids['logout'][0], 'header', 'webui-topbar')


@pytest.mark.parametrize('path', PAGES)
def test_display_settings(demo, path):
    """specs/webui-display-settings and webui-dark-styles: the theme (System, Light, Dark), the dark
    style and the state colors (Standard, Colour-blind safe) are radio buttons of the Display panel,
    in the top bar"""
    page = parse(demo, path)
    radios = [(attrs['name'], attrs['value']) for tag, attrs, chain in page.elements
              if tag == 'input' and attrs.get('type') == 'radio' and inside(chain, 'details', 'webui-settings')]
    assert radios == [('webui-theme', 'system'), ('webui-theme', 'light'), ('webui-theme', 'dark'),
                      ('webui-light-style', 'default'), ('webui-light-style', 'catppuccin-latte'), ('webui-light-style', 'github-light'),
                      ('webui-light-style', 'nord-light'), ('webui-light-style', 'solarized-light'),
                      ('webui-dark-style', 'default'), ('webui-dark-style', 'catppuccin-mocha'), ('webui-dark-style', 'github-dark'),
                      ('webui-dark-style', 'nord'), ('webui-dark-style', 'dracula'),
                      ('webui-palette', 'standard'), ('webui-palette', 'colorblind')]
    summary = [attrs for tag, attrs, chain in page.elements if tag == 'summary' and inside(chain, 'details', 'webui-settings')]
    assert len(summary) == 1 and summary[0].get('aria-label') == 'Display settings'


@pytest.mark.parametrize('path', PAGES)
def test_logo_links_to_the_cluster_overview(demo, path):
    """specs/webui-user-menu: the logo and wordmark are one link to the federator"""
    page = parse(demo, path)
    links = [attrs for tag, attrs, chain in page.elements if tag == 'a' and 'webui-brand' in attrs.get('class', '').split()]
    assert len(links) == 1
    assert links[0]['href'] == '../cluster/' and links[0]['aria-label'] == 'BlueBanquise, cluster overview'


def test_no_cluster_list_without_other_clusters(demo):
    """specs/webui-cluster-switcher: a single cluster shows no cluster button"""
    for path in PAGES:
        assert 'cluster-switch' not in parse(demo, path).ids, path


@pytest.mark.parametrize('path', PAGES)
def test_cluster_list_in_the_top_bar(tmp_path, monkeypatch, path):
    """specs/webui-cluster-switcher: this cluster, current, then the other clusters' overviews"""
    monkeypatch.chdir(REPOSITORY)
    client = Client(webui_demo.build_app(str(tmp_path), peer='https://mgmt2.example.com/webui', cluster_label='HPC 1'))
    page = Page()
    page.feed(client.get(path, headers=basic('op')).get_data(as_text=True))
    chain = page.ids['cluster-switch'][0]
    assert inside(chain, 'header', 'webui-topbar') and inside(chain, 'nav', 'webui-session')
    links = [attrs for tag, attrs, chain in page.elements if tag == 'a' and inside(chain, 'ul', 'webui-cluster-list')]
    assert [link['href'] for link in links] == ['../cluster/', 'https://mgmt2.example.com/webui/cluster/']
    assert links[0].get('aria-current') == 'page'
    texts = [text for text, chain in page.texts if inside(chain, 'ul', 'webui-cluster-list')]
    assert texts == ['HPC 1', '(this cluster)', 'Peer cluster (mgmt2.example.com)', 'Connect']
    # Each other cluster: its state (read when the list opens) and a Connect button, hidden until needed
    items = [attrs for tag, attrs, chain in page.elements if tag == 'li' and 'webui-cluster-item' in attrs.get('class', '')]
    assert [item['data-url'] for item in items] == ['https://mgmt2.example.com/webui/']
    # The cluster button comes before Display
    ids = [attrs.get('id') for tag, attrs, chain in page.elements if tag == 'details']
    assert ids == ['cluster-switch', 'display-settings', 'user-menu']
