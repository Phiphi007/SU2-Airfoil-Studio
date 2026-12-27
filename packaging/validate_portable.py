"""Exercise the actual EXEs after relocation with no Python/SU2 paths available."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    import pefile
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=ROOT / 'portable_release' / 'SU2_Airfoil_Studio_Qt')
    parser.add_argument('--validation-root', type=Path, default=ROOT / 'build' / 'portable' / 'validation')
    parser.add_argument('--external-mesh', type=Path, help='Pointwise NACA2412 test mesh.')
    args = parser.parse_args()
    source = args.source.resolve()
    target = args.validation_root.resolve() / (uuid.uuid4().hex[:8] + ' 中文路径 with spaces')
    app = target / 'Copied App'
    app.mkdir(parents=True)
    for name in ('AutoFoilCLI.exe', 'SU2_Airfoil_Studio_Qt.exe'):
        shutil.copy2(source / name, app / name)
    for name in ('_internal', 'solvers'):
        shutil.copytree(source / name, app / name)
    windir = os.environ.get('SystemRoot', r'C:\Windows')
    env = {key: os.environ[key] for key in ('SystemRoot', 'WINDIR', 'TEMP', 'TMP', 'USERPROFILE') if key in os.environ}
    env['PATH'] = str(Path(windir) / 'System32') + os.pathsep + windir
    env['LOCALAPPDATA'] = str(target / 'LocalAppData')
    env['SU2AUTOFOIL_DATA_DIR'] = str(target / 'Data')
    env['SU2AUTOFOIL_SETTINGS_INI'] = str(target / 'test-settings.ini')
    env['QT_QPA_PLATFORM'] = 'offscreen'
    env['SU2AUTOFOIL_SMOKE_OUTPUT'] = str(target / 'GUI Cases')
    results = {'relocated_app': str(app), 'clean_path': env['PATH'], 'checks': []}

    def invoke(args, payload=None, executable='AutoFoilCLI.exe'):
        print('Checking:', executable, ' '.join(args), flush=True)
        run = subprocess.run([str(app / executable), *args],
                             input=json.dumps(payload, ensure_ascii=False) if payload is not None else None,
                             capture_output=True, text=True, encoding='utf-8', errors='replace',
                             env=env, cwd=target, timeout=360)
        if run.returncode:
            raise RuntimeError(f'{args}: exit={run.returncode}\n{run.stdout}\n{run.stderr[-6000:]}')
        return run

    info = json.loads(invoke(['info']).stdout)
    assert info['frozen'] and str(app) in info['su2_executable']
    results['checks'].append('frozen info resolves the relocated bundled solver')
    doctor = json.loads(invoke(['doctor']).stdout)
    assert doctor['ok'] and doctor['gui'] == 'qt-passed'
    results['doctor'] = doctor
    results['checks'].append('Qt workspace, Gmsh DLL and SU2 startup')
    parsed_schema = json.loads(invoke(['schema']).stdout)
    assert 'global_refinement' in parsed_schema['parameters']
    invalid = subprocess.run([str(app / 'AutoFoilCLI.exe'), 'run'], input='{"parameters":{"mach":-1}}',
                             capture_output=True, text=True, encoding='utf-8', env=env, cwd=target, timeout=30)
    assert invalid.returncode == 2 and not json.loads(invalid.stdout)['ok']
    results['checks'].append('schema and structured invalid-request response')
    invoke(['--smoke-test'], executable='SU2_Airfoil_Studio_Qt.exe')
    results['checks'].append('windowed Qt/VTK EXE initializes and closes cleanly')
    case = target / 'API 算例'
    solved = json.loads(invoke(['run'], {'mode': 'solve', 'output_dir': str(case),
                                       'parameters': {'global_refinement': 0.5, 'iterations': 2,
                                                      'threads': 2, 'language': 'en'}}).stdout)
    assert solved['ok'] and solved['last_values'] and (case / 'flow.vtu').is_file()
    assert len(list((case / 'Aerodynamic_Report').glob('*.png'))) == 4
    assert solved['residual_target_met'] is False
    results['api_last_values'] = solved['last_values']
    results['checks'].append('JSON API: real C-H mesh, 2-iteration SU2 solve, CSV/VTU, four report PNGs')
    original_result = (case / 'api_result.json').read_bytes()
    report = json.loads(invoke(['run'], {'mode': 'report', 'output_dir': str(case),
                                       'parameters': {'language': 'zh'}}).stdout)
    assert report['ok'] and report['residual_target_met'] is None
    assert (case / 'api_result.json').read_bytes() == original_result
    assert json.loads((case / 'report_result.json').read_text(encoding='utf-8')) == report
    results['checks'].append('report-only mode regenerates Chinese report without altering the solver verdict')
    blocked_dir = target / 'blocked'
    rejected = subprocess.run(
        [str(app / 'AutoFoilCLI.exe'), 'run'],
        input=json.dumps({'mode': 'optimize', 'case_dir': str(case),
                          'output_dir': str(blocked_dir), 'method': 'bce', 'steps': 1}),
        capture_output=True, text=True, encoding='utf-8', env=env, cwd=target, timeout=30)
    assert rejected.returncode == 2 and 'force-stability' in json.loads(rejected.stdout)['error']['message']
    assert not blocked_dir.exists()
    results['checks'].append('unconverged CFD case blocked before adjoint optimization')
    if args.external_mesh:
        mesh = args.external_mesh.resolve()
        external = target / 'Pointwise case'
        solved = json.loads(invoke(['run'], {
            'mode': 'solve', 'output_dir': str(external),
            'external_mesh': {'path': str(mesh), 'wall_marker': 'airfoil', 'farfield_markers': ['farfield']},
            'parameters': {'solver': 'EULER', 'mach': .3, 'aoa': 2., 'iterations': 4, 'language': 'en'},
        }).stdout)
        assert solved['ok'] and solved['last_values']
        assert solved['result_quality']['trusted_for_comparison'] is False
        assert (external / 'flow.vtu').is_file() and (external / 'surface_flow.csv').is_file()
        original = hashlib.sha256(mesh.read_bytes()).hexdigest()
        assert original == hashlib.sha256((external / 'mesh.su2').read_bytes()).hexdigest()
        config = (external / 'run.cfg').read_text(encoding='utf-8')
        assert 'MARKER_EULER= ( airfoil )' in config and 'MARKER_FAR= ( farfield )' in config
        assert 'Generating multi-block' not in (external / 'api_run.log').read_text(encoding='utf-8')
        quality = json.loads((external / 'mesh_quality.json').read_text(encoding='utf-8'))
        assert quality['total_nodes'] == 27500 and quality['total_cells'] == 27200
        results['external_mesh_sha256'] = original
        results['checks'].append('Pointwise NACA2412: exact mesh copy, marker mapping, real SU2 and VTU')
    solver = app / 'solvers' / 'SU2' / 'bin' / 'SU2_CFD.exe'
    pe = pefile.PE(str(solver))
    imports = [item.dll.decode() for item in pe.DIRECTORY_ENTRY_IMPORT]
    assert not any('mpi' in name.lower() for name in imports)
    assert pe.FILE_HEADER.Machine == 0x8664
    assert pefile.PE(str(app / 'SU2_Airfoil_Studio_Qt.exe')).OPTIONAL_HEADER.Subsystem == 2
    assert pefile.PE(str(app / 'AutoFoilCLI.exe')).OPTIONAL_HEADER.Subsystem == 3
    results['solver_dll_imports'] = imports
    results['checks'].append('x64 solver has no MPI imports; GUI and console PE subsystems correct')
    sys.path.insert(0, str(ROOT / 'python_api'))
    from autofoil_client import AutoFoilClient
    client = AutoFoilClient(app / 'AutoFoilCLI.exe')
    assert client.info()['frozen']
    # Client test uses a real existing-result request; no numerical dependency on host Python.
    assert client.run(mode='report', output_dir=case, parameters={'language': 'en'})['ok']
    results['checks'].append('standard-library Python client reads EXE info and executes report request')
    results['status'] = 'passed'
    summary = ROOT / 'build' / 'portable' / 'validation_summary.json'
    summary.parent.mkdir(parents=True, exist_ok=True)
    summary.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    print('PASS:', summary, flush=True)


if __name__ == '__main__':
    main()
