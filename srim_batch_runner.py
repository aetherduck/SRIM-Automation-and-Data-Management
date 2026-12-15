import csv, json, os, shutil, subprocess, time, datetime, re
from pathlib import Path

DEFAULT_SRIM = r"C:\Program Files (x86)\SRIM"
DEFAULT_OUTPUT = str(Path.cwd() / "outputs")
ATOMIC = {
    'H': (1, 1.008), 'C': (6, 12.011), 'Al': (13, 26.982), 'Cr': (24, 51.996),
    'Zr': (40, 91.22), 'Nb': (41, 92.906), 'Mo': (42, 95.94), 'Ti': (22, 47.867),
    'O': (8, 15.999), 'Si': (14, 28.0855), 'Fe': (26, 55.845), 'Cu': (29, 63.546),
}

def read_cases(csv_path):
    with open(csv_path, newline='', encoding='utf-8-sig') as f:
        raw = [r for r in csv.DictReader(f) if str(r.get('enabled','1')).strip().lower() not in ('0','false','no')]
    if raw and 'layer1_name' in raw[0]:
        out=[]
        for r in raw:
            for i in range(1, 6):
                q={k:v for k,v in r.items() if not k.startswith('layer')}
                q.update({'layer_name':r.get(f'layer{i}_name',''), 'layer_width_A':r.get(f'layer{i}_width_A',''),
                          'layer_density_g_cm3':r.get(f'layer{i}_density_g_cm3',''), 'layer_elements':r.get(f'layer{i}_elements','')})
                out.append(q)
        return out
    return raw

def read_separate(runs_csv, target_csv):
    runs = read_cases(runs_csv)
    with open(target_csv, newline='', encoding='utf-8-sig') as f:
        layers = sorted(list(csv.DictReader(f)), key=lambda r: int(r.get('layer_order', 0)))
    out=[]
    for r in runs:
        for layer in layers:
            q=dict(r)
            q.update({'layer_name':layer['layer_name'], 'layer_width_A':layer['layer_width_A'],
                      'layer_density_g_cm3':layer['layer_density_g_cm3'], 'layer_elements':layer['layer_elements']})
            out.append(q)
    return out

def validate_rows(rows):
    required = ['case_name','ion_symbol','ion_energy_kev','layer_name','layer_width_A','layer_density_g_cm3','layer_elements']
    for i, r in enumerate(rows, 2):
        missing=[k for k in required if not str(r.get(k,'')).strip()]
        if missing: raise ValueError(f"第{i}行缺少字段: {', '.join(missing)}")
        for k in ('ion_energy_kev','layer_width_A','layer_density_g_cm3'):
            try: float(r[k])
            except ValueError: raise ValueError(f"第{i}行字段 {k} 不是数字: {r[k]}")
        if r['ion_symbol'].strip() not in ATOMIC: raise ValueError(f"未收录元素符号: {r['ion_symbol']}")

def grouped_cases(rows):
    groups={}
    for r in rows: groups.setdefault(r.get('case_name','case').strip() or 'case', []).append(r)
    return groups

def parse_elements(rows):
    names=[]; stoich=[]
    for r in rows:
        parts={}
        for item in r['layer_elements'].split(';'):
            if not item.strip(): continue
            sym, val = item.split(':', 1); parts[sym.strip()] = float(val)
        for sym in parts:
            if sym not in names: names.append(sym)
    for r in rows:
        parts={}
        for item in r['layer_elements'].split(';'):
            if item.strip():
                sym,val=item.split(':',1); parts[sym.strip()]=float(val)
        stoich.append([parts.get(sym,0) for sym in names])
    return names, stoich

def build_trim_in(rows):
    first=rows[0]; ion=first['ion_symbol'].strip(); z,mass=ATOMIC[ion]
    nions=int(float(first.get('total_ions') or 9999)); autosave=int(float(first.get('auto_save_ions') or 1000))
    energy=float(first['ion_energy_kev']); angle=float(first.get('ion_angle_deg') or 0)
    names, stoich=parse_elements(rows)
    layers=len(rows); width_total=sum(float(r['layer_width_A']) for r in rows)
    layer_desc='+'.join(r['layer_name'] for r in rows)
    lines=[]
    lines.append('==> SRIM-2008.04 This file controls TRIM Calculations.')
    lines.append('Ion: Z1 ,  M1,  Energy (keV), Angle,Number,Bragg Corr,AutoSave Number.')
    lines.append(f'{z:6d}{mass:11.3f}{energy:12.5g}{angle:8.3g}{nions:8d}{0:8d}{autosave:9d}')
    lines.append('Cascades(1=No;2=Full;3=Sputt;4-5=Ions;6-7=Neutrons), Random Number Seed, Reminders')
    lines.append(f'{2:24d}{0:51d}{0:8d}')
    lines.append('Diskfiles (0=no,1=yes): Ranges, Backscatt, Transmit, Sputtered, Collisions(1=Ion;2=Ion+Recoils), Special EXYZ.txt file')
    lines.append(f'{1:27d}{0:8d}{1:12d}{0:8d}{0:16d}{0:32d}')
    lines.append('Target material : Number of Elements & Layers')
    lines.append(f'"{ion} ({energy:g}) into {layer_desc:<35}"{len(names):8d}{layers:15d}')
    lines.append('PlotType (0-5); Plot Depths: Xmin, Xmax(Ang.) [=0 0 for Viewing Full Target]')
    # PlotType 0 matches the normal TRIM setup and produces the text data
    # files (IONIZ, PHONON, RANGE, etc.). PlotType 5 suppresses these files.
    lines.append(f'{0:8d}{0:25d}{width_total:12.5g}')
    lines.append('Target Elements:    Z   Mass(amu)')
    for i,sym in enumerate(names,1):
        z2,m2=ATOMIC[sym]; lines.append(f'Atom {i} = {sym:<2} = {z2:8d} {m2:10.3f}')
    lines.append('Layer   Layer Name /               Width Density    ' + '  '.join(f'{s}({ATOMIC[s][0]})' for s in names))
    lines.append('Numb.   Description                (Ang) (g/cm3)    ' + '  '.join('Stoich' for _ in names))
    for i,r in enumerate(rows,1):
        vals=stoich[i-1]
        lines.append(f'{i:2d}      "{r["layer_name"]:<20}" {float(r["layer_width_A"]):8.3f} {float(r["layer_density_g_cm3"]):8.4f}    ' + ' '.join(f'{v:g}' for v in vals))
    lines += [f'0  Target layer phases (0=Solid, 1=Gas)', ' '.join('0' for _ in names), 'Target Compound Corrections (Bragg)', '  '.join('1' for _ in names), 'Individual target atom displacement energies (eV)', ' '.join('25' for _ in names), 'Individual target atom lattice binding energies (eV)', ' '.join('3' for _ in names), 'Individual target atom surface binding energies (eV)', ' '.join('5' for _ in names), 'Stopping Power Version (1=2008, 0=2008)', ' 0']
    return '\n'.join(lines)+'\n'

def snapshot(root):
    return {p: p.stat().st_mtime_ns for p in Path(root).rglob('*') if p.is_file()}

def archive_results(root, dest, before):
    dest.mkdir(parents=True, exist_ok=True); copied=[]
    result_names={'IONIZ','PHONON','RANGE','VACANCY','E2RECOIL','NOVAC','LATERAL','TDATA','TP0','TRIM.IN','TRIMAUTO','PARAMETERS.JSON','COPIED_FILES.TXT'}
    # TRIM may place results in SRIM Outputs subfolders. Copy only files that
    # are new/updated during this run, so old calculations are not included.
    for p in Path(root).rglob('*'):
        if not p.is_file(): continue
        upper=p.name.upper()
        stem=p.stem.upper()
        # Keep only calculation outputs, not the SRIM installation/help folders.
        keep=(upper in result_names or stem in result_names or upper.endswith('.SAV') or upper.startswith('YZRADIAL') or upper.startswith('YZRANGE'))
        if not keep: continue
        if before and p in before and p.stat().st_mtime_ns <= before[p]: continue
        target=dest/p.name
        if target.exists():
            target=dest/(p.parent.name+'_'+p.name)
        try: shutil.copy2(p, target); copied.append(str(target))
        except OSError: pass
    return copied

def ensure_no_srim_process():
    try:
        out=subprocess.check_output(['tasklist','/FO','CSV'], text=True, errors='ignore')
        active=[line for line in out.splitlines() if any(n in line.upper() for n in ('TRIM.EXE','SRIM 2008.EXE'))]
        if active:
            raise RuntimeError('检测到已有 SRIM/TRIM 窗口。请先关闭所有 SRIM/TRIM，再重新运行。')
    except FileNotFoundError:
        pass

def run(rows, srim_dir=DEFAULT_SRIM, output_dir=DEFAULT_OUTPUT, timeout_s=86400):
    validate_rows(rows); groups=grouped_cases(rows); source_root=Path(srim_dir)
    # Each calculation gets a fresh ASCII-only runtime copy.
    temp_root=Path(os.environ.get('TEMP') or os.environ.get('TMP') or r'C:\Windows\Temp')
    runtime_base=temp_root/'SRIM_BATCH_RUNTIME'; runtime_base.mkdir(parents=True, exist_ok=True)
    if not (source_root/'TRIM.exe').exists(): raise FileNotFoundError(f'找不到 {source_root / "TRIM.exe"}')
    if not (source_root/'TRIM.IN').exists(): raise FileNotFoundError(f'找不到 {source_root / "TRIM.IN"}')
    ensure_no_srim_process()
    for index,(name,case_rows) in enumerate(groups.items(),1):
        stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        folder=Path(output_dir)/f'{name}_{stamp}'; folder.mkdir(parents=True,exist_ok=True)
        safe=re.sub(r'[^A-Za-z0-9_-]+','_',name).strip('_') or f'job_{index:03d}'
        root=runtime_base/f'{safe}_{stamp}_{index:03d}'; shutil.copytree(source_root, root)
        exe=root/'TRIM.exe'; trim_in=root/'TRIM.IN'; auto=root/'TRIMAUTO'
        trim_text=build_trim_in(case_rows)
        (folder/'TRIM.IN').write_text(trim_text,encoding='ascii',errors='replace')
        (folder/'parameters.json').write_text(json.dumps({'rows':case_rows,'total_ions':case_rows[0].get('total_ions','9999'),'mode':'Detailed full damage cascades'},ensure_ascii=False,indent=2),encoding='utf-8')
        before=snapshot(root)
        trim_in.write_text(trim_text,encoding='ascii'); auto.write_text('1\n\n',encoding='ascii')
        print(f'[{name}] 自动运行 TRIM，离子数={case_rows[0].get("total_ions",9999)}')
        proc=subprocess.Popen([str(exe)],cwd=str(root))
        try: proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired: proc.kill(); raise TimeoutError(f'[{name}] TRIM 计算超时')
        copied=archive_results(root,folder,before); (folder/'copied_files.txt').write_text('\n'.join(copied),encoding='utf-8')
        print(f'[{name}] 完成，归档 {len(copied)} 个结果文件：{folder}')
def main():
    import argparse
    ap=argparse.ArgumentParser(description='SRIM-2008 TRIM 自动批处理')
    ap.add_argument('--csv',default='srim_cases.csv'); ap.add_argument('--runs-csv'); ap.add_argument('--target-csv',default='target_layers.csv'); ap.add_argument('--srim-dir',default=DEFAULT_SRIM); ap.add_argument('--output-dir',default=DEFAULT_OUTPUT)
    a=ap.parse_args(); rows=read_separate(a.runs_csv,a.target_csv) if a.runs_csv else read_cases(a.csv); run(rows,a.srim_dir,a.output_dir)
if __name__=='__main__': main()

