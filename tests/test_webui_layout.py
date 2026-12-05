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

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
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
    for control in ('logout', 'theme-toggle', 'icon-moon', 'icon-sun'):
        assert len(page.ids[control]) == 1, control
        chain = page.ids[control][0]
        assert inside(chain, 'header', 'webui-topbar') and inside(chain, 'nav', 'webui-session'), control
        assert not inside(chain, 'aside', 'webui-menu'), control


@pytest.mark.parametrize('user, level', [('op', 'operator'), ('admin', 'admin')])
def test_user_and_level_in_the_session(demo, user, level):
    page = parse(demo, '/webui/slurm/', user)
    session_texts = [text for text, chain in page.texts if inside(chain, 'nav', 'webui-session')]
    assert session_texts[:3] == [user, level, 'Log out']
    menu_texts = [text for text, chain in page.texts if inside(chain, 'aside', 'webui-menu')]
    assert user not in menu_texts and level not in menu_texts and 'Session' not in menu_texts


@pytest.mark.parametrize('path', PAGES)
def test_menu_keeps_packs_and_version(demo, path):
    page = parse(demo, path)
    menu_texts = [text for text, chain in page.texts if inside(chain, 'aside', 'webui-menu')]
    for label in ('Packs', 'Cluster overview', 'Supervision', 'Slurm', 'Operation'):
        assert label in menu_texts, label
    assert any(text.endswith(' demo') for text in menu_texts)
    brand = [(text, chain) for text, chain in page.texts if text == 'BlueBanquise']
    assert len(brand) == 1 and inside(brand[0][1], 'header', 'webui-topbar')


def test_viewer_sees_the_top_bar_on_the_explorer(demo):
    page = parse(demo, '/webui/cluster/api-docs', 'view')
    assert inside(page.ids['logout'][0], 'header', 'webui-topbar')
