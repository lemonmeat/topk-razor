"""Local regression checks; no Cadence or Slurm service needed."""
import importlib.util
import os
import shutil
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ExecutionTests(unittest.TestCase):
    def test_razor_positional_mapping(self):
        spec = importlib.util.spec_from_file_location('gen', ROOT / 'tools/gen_netlists.py')
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        with tempfile.TemporaryDirectory() as tmp:
            gen.OUT = Path(tmp)
            roles = 'vss,d,clk,clkd,restore,q,qs,err,vdd'.split(',')
            gen.seq_bench('tb_razor', 'razor', razor_pins=roles)
            gen.seq_energy_bench('tb_razor_energy', 'razor', razor_pins=roles)
            self.assertIn('XDUT (0 d clk clkd restore q qs err vdd_x)',
                          (gen.OUT / 'tb_razor/netlist').read_text())
            self.assertIn('XDUT3 (0 d clk clkd restore q3 qs3 err3 vdd_x)',
                          (gen.OUT / 'tb_razor_energy/netlist').read_text())
            self.assertNotIn('Vrbar', (gen.OUT / 'tb_razor/netlist').read_text())

    def test_razor_reset_and_unconnected_roles(self):
        spec = importlib.util.spec_from_file_location('gen', ROOT / 'tools/gen_netlists.py')
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        roles = 'clk,clkd,d,err,nc,vss,q,nc,rbar,restore,qs,vdd'.split(',')
        self.assertTrue(gen.check_roles(roles))
        self.assertFalse(gen.check_roles(roles + ['rbar']))
        self.assertFalse(gen.check_roles([r for r in roles if r != 'qs']))
        with tempfile.TemporaryDirectory() as tmp:
            gen.OUT = Path(tmp)
            gen.seq_bench('tb_razor', 'razor', razor_pins=roles)
            gen.seq_energy_bench('tb_razor_energy', 'razor', razor_pins=roles)
            text = (gen.OUT / 'tb_razor/netlist').read_text()
            self.assertIn('XDUT (clk clkd d err nc_4 0 q nc_7 rbar restore qs vdd_x)', text)
            self.assertIn('Vrbar (rbar 0)', text)
            text = (gen.OUT / 'tb_razor_energy/netlist').read_text()
            self.assertIn('XDUT2 (clk clkd d err2 nc2_4 0 q2 nc2_7 rbar restore qs2 vdd_x)', text)
            self.assertEqual(text.count('Vrbar'), 1)

    def launcher(self, ocean_body):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'profile').write_text('export PATH="' + tmp + ':$PATH"\n')
            (base / 'model.scs').touch()
            ocean = base / 'ocean'
            ocean.write_text('#!/bin/bash\n' + ocean_body + '\n')
            ocean.chmod(0o755)
            env = dict(os.environ, CADENCE_PROFILE=str(base / 'profile'),
                       GPDK045_MODEL=str(base / 'model.scs'), TOPK_ROOT=str(base))
            return subprocess.run(['bash', str(ROOT / 'tools/ocean_run.sh'), 'unused.ocn'],
                                  env=env, capture_output=True).returncode

    def test_success_requires_marker(self):
        self.assertEqual(self.launcher('echo "TOPK SUCCESS"'), 0)
        self.assertNotEqual(self.launcher('echo "*Error* parse failed"; exit 0'), 0)

    def test_nonzero_exit_is_preserved(self):
        self.assertNotEqual(self.launcher('echo "TOPK SUCCESS"; exit 7'), 0)

    def test_worker_preserves_spaces_through_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run with spaces'
            (run / 'src/tools').mkdir(parents=True)
            (run / 'logs').mkdir()
            (run / 'vdds.txt').write_text('1.10\n')
            (run / 'script.txt').write_text('smoke\n')
            shutil.copy2(ROOT / 'tools/ocean_run.sh', run / 'src/tools/ocean_run.sh')
            profile = run / 'profile'
            profile.write_text('export PATH="' + str(run) + ':$PATH"\n')
            (run / 'model').touch()
            ocean = run / 'ocean'
            ocean.write_text('#!/bin/bash\n[[ $VDD_ONLY == 1.10 ]] || exit 3\necho "TOPK SUCCESS"\n')
            ocean.chmod(0o755)
            container = run / 'container'
            container.write_text('#!/bin/bash\nexec $@\n')
            container.chmod(0o755)
            import shlex
            settings = dict(CADENCE_PROFILE=str(profile), GPDK045_MODEL=str(run / 'model'),
                            TOPK_CONTAINER=str(container), NADD='4')
            (run / 'job.env').write_text(''.join('export ' + k + '=' + shlex.quote(v) + '\n'
                                                for k, v in settings.items()))
            env = dict(os.environ, SLURM_ARRAY_TASK_ID='0', SLURM_ARRAY_JOB_ID='123')
            subprocess.run(['bash', str(ROOT / 'tools/slurm_job.sh'), str(run)],
                           env=env, check=True, capture_output=True)
            self.assertTrue((run / 'logs/0.ok').exists())

    def test_submission_rejects_whitespace_before_sbatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'profile').touch()
            (base / 'model').touch()
            env = dict(os.environ, TOPK_CONFIG='', TOPK_RUNS=str(base / 'run space'),
                       CADENCE_PROFILE=str(base / 'profile'), GPDK045_MODEL=str(base / 'model'))
            result = subprocess.run(['bash', str(ROOT / 'tools/run_sweep.sh'), 'smoke', '1'],
                                    env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn('without whitespace', result.stderr)

    def test_collection_rejects_partial_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'
            run.mkdir()
            (run / 'vdds.txt').write_text('1.00\n1.10\n')
            result = subprocess.run(['python3', str(ROOT / 'tools/collect_run.py'),
                                     '--output', str(Path(tmp) / 'output'), str(run)],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((Path(tmp) / 'output').exists())

    def test_collection_and_manual_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'
            (run / 'data').mkdir(parents=True)
            (run / 'logs').mkdir()
            (run / 'vdds.txt').write_text('1.00\n')
            (run / 'logs/0.ok').touch()
            (run / 'data/scalars_cells_1.000.csv').write_text(
                'vdd,name,value,unit\n1.0,e_reg,5,fJ\n')
            output = Path(tmp) / 'output'
            subprocess.run(['python3', str(ROOT / 'tools/collect_run.py'), '--output',
                            str(output), str(run)], check=True, capture_output=True)
            (output / 'scalars_manual.csv').write_text('vdd,name,value,unit\n1.0,e_reg,6,fJ\n')
            subprocess.run(['python3', str(ROOT / 'tools/merge_data.py'), '--data-dir',
                            str(output)], check=True, capture_output=True)
            self.assertIn('1,e_reg,6,fJ', (output / 'scalars.csv').read_text())


if __name__ == '__main__':
    unittest.main()
