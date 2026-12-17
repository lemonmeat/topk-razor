"""Gate-level protocol checks, independent of Spectre timing and device models."""
import importlib.util
from pathlib import Path
import re
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / (name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


generator = load('gen_recovery')


class GateController:
    """Evaluate the generated gate connectivity, with simultaneous DFF updates."""
    def __init__(self, nprot, npen):
        body = generator.controller(nprot, npen).split('subckt recovery_ref (')[1]
        self.parts = [(nodes.split(), cell) for nodes, cell in
                      re.findall(r'^  X\S+ \(([^)]+)\) (\w+)$', body, re.M)]
        self.flops = [nodes for nodes, cell in self.parts if cell == 'tg_dff']
        self.q = {nodes[2]: 1 for nodes in self.flops}
        self.nprot = nprot

    def settle(self, errors, reset):
        values = dict(self.q, reset=int(reset), vdd=1, vss=0)
        values.update({f'e{i}': int(i in errors) for i in range(self.nprot)})
        for _ in range(100):
            changed = False
            for nodes, cell in self.parts:
                if cell == 'tg_dff':
                    continue
                nin = 2 if cell in ('nand2', 'recovery_or2') else 1
                if not all(n in values for n in nodes[:nin]):
                    continue
                x = [values[n] for n in nodes[:nin]]
                val = {'inv': lambda: 1-x[0], 'padbuf': lambda: x[0],
                       'nand2': lambda: int(not all(x)),
                       'recovery_or2': lambda: int(any(x))}[cell]()
                if values.get(nodes[nin]) != val:
                    values[nodes[nin]] = val
                    changed = True
            if not changed:
                return values
        raise AssertionError('combinational circuit did not settle')

    def edge(self, errors=(), reset=False):
        before = self.settle(errors, reset)
        self.q = {q: before[d] for d, clk, q, vdd, vss in self.flops}
        return self.settle(errors, reset)


class RecoveryTests(unittest.TestCase):
    def test_single_event_has_exact_length_and_order(self):
        for nprot in (1, 3, 17):
            for npen in (1, 2, 5):
                for bit in (0, nprot-1):
                    with self.subTest(nprot=nprot, npen=npen, bit=bit):
                        c = GateController(nprot, npen)
                        c.edge(reset=True)
                        for cycle in range(1, npen+7):
                            r = c.edge({bit} if cycle == 3 else ())
                            self.assertEqual(r['stall'], int(3 <= cycle < 3+npen))
                            self.assertEqual(r['restore'], int(cycle == 3))
                            self.assertEqual(r['replay'], int(cycle == 2+npen))
                            self.assertEqual(r['ready'], 1-r['stall'])

    def test_multiple_errors_coalesce_and_busy_errors_do_not_extend(self):
        c = GateController(17, 5)
        c.edge(reset=True)
        for cycle in range(1, 11):
            r = c.edge({0, 8, 16} if 2 <= cycle <= 6 else ())
            self.assertEqual(r['stall'], int(2 <= cycle <= 6))
            self.assertEqual(r['restore'], int(cycle == 2))
            self.assertEqual(r['replay'], int(cycle == 6))

    def test_reset_aborts_pending_recovery_and_allows_new_event(self):
        c = GateController(3, 5)
        c.edge(reset=True)
        c.edge({1})
        r = c.edge({0, 2}, reset=True)
        self.assertEqual([r[n] for n in ('stall', 'restore', 'replay', 'ready')], [0]*4)
        r = c.edge()
        self.assertEqual(r['ready'], 1)
        r = c.edge({2})
        self.assertEqual((r['stall'], r['restore']), (1, 1))

    def test_reference_razor_restores_both_data_polarities(self):
        # Main captures before a late D transition; shadow captures after it.
        for npen in (1, 2, 5):
            c = GateController(17, npen)
            q = qs = data = restore = 0
            for cycle in range(1, 2*npen+11):
                q = qs if restore else data
                if cycle in (3, npen+6):
                    data = 1-data
                qs = data
                r = c.edge({0} if q != qs else (), reset=(cycle == 1))
                restore = r['restore']
                self.assertEqual(q, int(4 <= cycle < npen+7))
                self.assertEqual(qs, int(3 <= cycle < npen+6))

    def test_bench_expectations_and_mapped_custom_interface(self):
        api = load('gen_netlists')
        with tempfile.TemporaryDirectory() as tmp:
            api.OUT = Path(tmp)
            generator.generate_benches(api, 3, 2,
                roles='vss,d,clk,clkd,restore,q,qs,err,vdd'.split(','))
            net = (api.OUT / 'tb_recovery_razor/netlist').read_text()
            self.assertIn('XRZ (0 d clk clkd restore q qs e0 vdd_rz)', net)
            for case in ('idle', 'first', 'last', 'multi', 'busy', 'reset'):
                errs, resets, _ = generator.test_plan(3, 2, case)
                c = GateController(3, 2)
                rows = (api.OUT / f'tb_recovery_{case}/checks.txt').read_text().splitlines()
                for cycle, line in enumerate(rows, 1):
                    r = c.edge(errs[cycle], cycle in resets)
                    expected = list(map(int, line.split()[1:5]))
                    self.assertEqual([r[n] for n in ('stall','restore','replay','ready')], expected)

    def test_parameter_bounds(self):
        for nprot, npen in ((0, 1), (18, 1), (1, 0), (1, 17)):
            with self.assertRaises(ValueError):
                generator.controller(nprot, npen)


if __name__ == '__main__':
    unittest.main()
