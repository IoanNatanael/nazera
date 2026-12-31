import unittest
from factual_catalog_row import classify_row, RowKind

P = 'a' * 32
S = 'b' * 32


def row(space='legacy', scope='global', source=S, vt='text', vb=10):
    return ('c'*64, space, source, scope, 'text', 100, vt, vb, 1.0)


def change(r, index, value):
    return r[:index] + (value,) + r[index+1:]


class ClassifierTests(unittest.TestCase):
    def check(self, r, expected, projects=(P,)):
        self.assertIs(classify_row(r, projects), expected)

    def test_mixed(self):
        self.check(row(), RowKind.LEGACY)
        self.check(row(scope='d'*12), RowKind.LEGACY)
        self.check(row('fixture:project-vector:v1', 'project:v1:'+P), RowKind.PROJECT_VECTOR)
        for suffix in ('personal', P):
            self.check(row('fixture:factual:v1', 'project:v1:factual:'+suffix, vt='null', vb=None), RowKind.FACTUAL)

    def test_reserved_mismatch(self):
        for r in (row('fixture:factual:v1'), row('fixture:project-vector:v1'),
                  row(scope='project:v1:'+P), row(scope='project:v1:factual:personal'),
                  row('fixture:factual:v1', 'project:v1:factual:personal')):
            self.check(r, RowKind.HOLD)

    def test_unregistered(self):
        self.check(row('fixture:project-vector:v1', 'project:v1:'+P), RowKind.HOLD, ())
        self.check(row('fixture:factual:v1', 'project:v1:factual:'+P, vt='null', vb=None), RowKind.HOLD, ())
        for projects in ([P], (P,P), ('bad',), None):
            self.check(row(), RowKind.HOLD, projects)

    def test_bad_metadata(self):
        for index, values in ((0, ('A'*64, '', None)), (1, ('', 'é'*129)),
                              (2, ('', 'é'*251, '\ud800')), (3, ('bad', 'x'*65)),
                              (4, ('blob', None)), (5, (0, 4097, True, 1.0)),
                              (6, ('null', 'blob')), (7, (None, 0, 1025, True)),
                              (8, (1, True, -1.0, float('nan'), float('inf')))):
            for value in values:
                with self.subTest(index=index, value=value):
                    self.check(change(row(), index, value), RowKind.HOLD)
        for r in (None, list(row()), row()[:-1], row()+(1,)):
            self.check(r, RowKind.HOLD)

    def test_factual_strict(self):
        r = row('fixture:factual:v1', 'project:v1:factual:personal', vt='null', vb=None)
        for index, value in ((2, 'legacy'), (6, None), (6, 'text'), (7, 0), (7, 1)):
            self.check(change(r, index, value), RowKind.HOLD)
        self.check(r, RowKind.FACTUAL, ())

    def test_boundaries(self):
        r = row('é'*128, source='é'*250, vb=1024)
        self.check(change(r, 5, 4096), RowKind.LEGACY)
        self.check(change(row(), 8, 0.0), RowKind.LEGACY)
        self.check(row('fixture:project-vector:v1', 'project:v1:'+P, source='legacy'), RowKind.HOLD)


if __name__ == '__main__':
    unittest.main()
