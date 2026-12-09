"""Offline pilot coverage: python -m unittest discover -s .github/docs -p test_docs_paperclip_sync.py"""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import docs_paperclip_sync as sync

REPO = 'test/repo'
SECRET = 'private-fixture-canary'


class PreviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.docs = self.root / 'docs'
        self.docs.mkdir()
        (self.docs / 'meta.json').write_text(json.dumps({'title': SECRET, 'pages': ['...', SECRET]}))
        for name in ('adopt', 'new', 'edit', 'moved'):
            (self.docs / f'{name}.md').write_text(f'# {SECRET}-{name}\n\n{SECRET} body\n')
        p = patch.object(sync, 'PaperclipPagesClient', autospec=True)
        self.client = p.start().return_value
        self.addCleanup(p.stop)
        self.rows = {}
        self.client.list_pages.side_effect = lambda: list(self.rows.values())
        self.client.get_page.side_effect = self.rows.__getitem__
        self.client.create_page.side_effect = self.client.update_page.side_effect = AssertionError('unexpected write')

    def row(self, pid, title, ext=None, parent='root', edited=False, repo=REPO):
        body = SECRET
        if ext:
            body, _ = sync.stamp_body(SECRET, repo, f'{repo}:{ext}')
            if edited:
                body += 'addition after the stamp'
        self.rows[pid] = dict(id=pid, parentId=parent, title=title, body=body)

    def preview(self):
        args = ['sync', 'docs', '--repo', REPO, '--ref', 'main', '--dry-run', '--json-output', 'report.json',
                '--api-key', SECRET, '--project-id', 'project']
        cwd = Path.cwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.root)
        with patch.object(sys, 'argv', args), contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(sync.main(), 0)
        raw = Path('report.json').read_text()
        self.assertNotIn(SECRET, out.getvalue() + err.getvalue() + raw)
        self.client.create_page.assert_not_called()
        self.client.update_page.assert_not_called()
        return json.loads(raw), out.getvalue()

    def test_mixed_preview(self):
        self.row('root', SECRET, '#root', parent=None)
        self.row('adopt-id', SECRET + '-adopt')
        self.row('edit-id', SECRET + '-edit', 'docs/edit.md', edited=True)
        self.row('move-id', SECRET + '-moved', 'docs/old/moved.md')
        self.row('stale-id', SECRET, 'docs/stale.md', edited=True)
        self.row('foreign-id', SECRET + '-new', 'docs/new.md', repo='other/repo')
        self.row('already-archived', '[Archived] ' + SECRET, 'docs/gone.md')
        report, log = self.preview()
        rows = {r['page_id']: (r['action'], r['flags']) for r in report['actions']}
        self.assertEqual(rows, {'root': ('update', []), 'adopt-id': ('update', ['title-only-adoption']),
                                'edit-id': ('update', ['possible-human-edit']), 'move-id': ('update', ['source-moved']),
                                'stale-id': ('archive', ['possible-human-edit']), None: ('create', [])})
        self.assertEqual([report['pages_' + k] for k in ('created', 'updated', 'archived')], [1, 4, 1])
        self.assertIn('create source=`test/repo:docs/new.md`', log)
        self.assertIn('archive page_id=`stale-id` [possible-human-edit]', log)
        self.assertIn('[title-only-adoption]', log)

    def test_legacy_absolute_markers_match_exactly_before_title_and_move(self):
        self.row('root', SECRET, '#root', parent=None)
        # An earlier sibling shares this target's title, but cannot steal its exact ID.
        self.row('edit-id', SECRET + '-adopt', rf'C:\{SECRET}\repo\docs/edit.md')
        self.row('orphan-id', SECRET, rf'C:\{SECRET}\repo\docs/old/edit.md')
        report, log = self.preview()
        rows = {r['page_id']: r for r in report['actions']}
        self.assertEqual(rows['edit-id']['source'], REPO + ':docs/edit.md')
        self.assertEqual(rows['edit-id']['flags'], ['legacy-source-id', 'title-differs'])
        self.assertEqual(rows['orphan-id']['action'], 'archive')
        self.assertNotIn('source-moved', log)
        self.assertEqual(report['pages_created'], 3)

    def test_duplicate_legacy_and_canonical_marker_aborts_before_writes(self):
        self.row('legacy', SECRET, rf'C:\{SECRET}\repo\docs/edit.md')
        self.row('canonical', SECRET, 'docs/edit.md')
        with self.assertRaisesRegex(sync.DocsPaperclipSyncError, 'Duplicate') as caught:
            sync.sync_docs_to_paperclip(docs_dir_path=self.docs, docs_dir_label='docs', repo=REPO,
                                        ref='main', base_url='unused', api_key=SECRET, project_id='p')
        self.assertNotIn(SECRET, str(caught.exception))
        self.client.create_page.assert_not_called()
        self.client.update_page.assert_not_called()

    def test_unanchored_legacy_path_fails_without_disclosing_location(self):
        with self.assertRaises(sync.DocsPaperclipSyncError) as caught:
            sync.canonical_marker_id(rf'{REPO}:C:\{SECRET}\other\docs/edit.md', REPO, 'docs')
        self.assertNotIn(SECRET, str(caught.exception))

    def test_new_root_has_no_target_and_ambiguous_titles_are_not_adopted(self):
        self.row('root-a', SECRET, parent=None)
        self.row('root-b', SECRET, parent=None)
        report, log = self.preview()
        self.assertIsNone(report['root_page_url'])
        self.assertIsNone(report['root_page_id'])
        self.assertEqual(report['pages_created'], 5)
        self.assertTrue(all(row['page_id'] is None for row in report['actions']))
        self.assertNotIn('dry-run-', log)

    def test_human_only_edit_on_otherwise_unchanged_page(self):
        (self.docs / 'meta.json').write_text(json.dumps({'title': SECRET, 'pages': []}))
        (self.docs / 'index.md').write_text(f'# {SECRET}\n\n{SECRET} body')
        node = sync.build_tree(self.docs, [], 'repo')
        rendered = sync.convert_mdx_to_markdown(node, self.docs, REPO, 'main', 'docs', {}, [])
        self.row('root', SECRET, '#root', parent=None)
        stamped, _ = sync.stamp_body(rendered, REPO, REPO + ':#root')
        self.rows['root']['body'] = stamped.replace(SECRET + ' body', 'remote-only change')
        report, log = self.preview()
        self.assertEqual(report['pages_unchanged'], 1)
        self.assertEqual(report['pages_updated'], 0)
        self.assertIn('unchanged source=`test/repo:#root` page_id=`root` [possible-human-edit]', log)
        self.rows['root']['body'] = stamped
        self.assertEqual(self.preview()[0]['actions'], [])


class ApiTests(unittest.TestCase):
    def test_error_body_is_not_echoed(self):
        err = HTTPError('https://example.invalid', 409, SECRET, {}, io.BytesIO(SECRET.encode()))
        with patch.object(sync.urllib.request, 'urlopen', side_effect=err):
            with self.assertRaises(sync.DocsPaperclipSyncError) as caught:
                sync.PaperclipPagesClient('https://example.invalid', SECRET, 'project').get_page('page')
        self.assertEqual(str(caught.exception), 'Paperclip API GET -> HTTP 409')
