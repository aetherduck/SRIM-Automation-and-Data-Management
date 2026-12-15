# SRIM-2008 TRIM 批量运行说明

## 一、文件作用

- `target_layers.csv`：靶结构。每一行是一层靶，按 `layer_order` 从上到下排列。
- `srim_runs.csv`：计算任务。每一行是一种离子和一个能量；同一个靶结构会自动套用到所有行。
- `srim_batch_runner.py`：主程序，不需要修改。
- `run_srim_batch.bat`：双击运行文件。
- `outputs`：计算结果目录。

## 二、修改靶结构

用 Excel 打开 `target_layers.csv`，不要删除第一行表头。字段如下：

| 字段 | 含义 | 示例 |
|---|---|---|
| `target_id` | 靶结构名称 | `MoNbCrZrAl` |
| `layer_order` | 层顺序，从上到下 | `1` |
| `layer_name` | 材料名称 | `Mo` |
| `layer_width_A` | 厚度，单位 Å | `1000`（即 100 nm） |
| `layer_density_g_cm3` | 密度，单位 g/cm³ | `10.206` |
| `layer_elements` | 元素和化学计量比 | `Mo:1.0` |

例如五层靶应为：

```text
1,Mo,1000,10.206,Mo:1.0
2,Nb,1000,8.57,Nb:1.0
3,Cr,1000,7.2,Cr:1.0
4,Zr,1000,6.49,Zr:1.0
5,Al,1000,2.702,Al:1.0
```

厚度换算：1 nm = 10 Å，因此 100 nm 要填写 1000。

## 三、增加离子和能量

用 Excel 打开 `srim_runs.csv`，每一行代表一次计算：

| 字段 | 含义 |
|---|---|
| `enabled` | `1` 运行，`0` 跳过 |
| `case_name` | 本组结果文件夹名称，建议每行唯一 |
| `ion_symbol` | 离子符号，例如 `H`、`C`、`He` |
| `ion_energy_kev` | 能量，单位 keV |
| `ion_angle_deg` | 入射角，单位度 |
| `total_ions` | 总离子数，填写 `9999` |
| `auto_save_ions` | 自动保存间隔，例如 `1000` |
| `save_ion_ranges` | 保存射程，`1` 是，`0` 否 |
| `save_transmitted` | 保存透射离子，`1` 是，`0` 否 |
| `save_collision_details` | 保存碰撞细节，`1` 是，`0` 否 |

例如增加一组 20 keV 的 H：

```text
1,H_20keV,H,20,0,9999,1000,1,1,0
```

如果要计算 3 种离子、每种 5 个能量，就填写 15 行。程序会自动使用同一个五层靶运行这 15 组计算。

## 四、运行

先关闭所有 SRIM/TRIM 窗口，然后双击 `run_srim_batch.bat`。也可以在文件夹中打开终端运行：

```powershell
python srim_batch_runner.py --runs-csv srim_runs.csv --target-csv target_layers.csv --srim-dir "C:\Program Files (x86)\SRIM" --output-dir outputs
```

程序会在系统临时目录建立纯英文的 `SRIM_BATCH_RUNTIME`，不会修改 Program Files 中的原始 SRIM 文件。每组结果保存在 `outputs` 下的独立文件夹中。

## 五、部署到另一台电脑

1. 在另一台电脑安装 SRIM-2008 和 Python 3。安装 Python 时勾选 `Add Python to PATH`。
2. 复制整个 `SRIM_batch` 文件夹，包含程序、两个 CSV 表格和 BAT 文件。
3. 把文件夹放在纯英文路径，例如 `C:\SRIM_batch`。
4. 打开 `run_srim_batch.bat`，把其中的 SRIM 路径改成新电脑的实际路径，例如：

```text
--srim-dir "D:\SRIM"
```

5. 保存后双击 BAT 文件运行。

程序只使用 Python 自带库，不需要额外安装 pip 包。

---

## English Summary

This is a Python script that runs batch SRIM-2008 TRIM calculations on Windows. You describe the multilayer target once in `target_layers.csv` and list ion species and energies in `srim_runs.csv`, one row per calculation. The script then writes `TRIM.IN` for each run, runs TRIM unattended in "Detailed full damage cascades" mode, and saves the output files of each run to their own folder under `outputs/`.

**Requirements:** Windows, SRIM-2008, and Python 3 (standard library only).

**Usage:** Close all SRIM/TRIM windows, then double-click `run_srim_batch.bat`, or run:

```powershell
python srim_batch_runner.py --runs-csv srim_runs.csv --target-csv target_layers.csv --srim-dir "C:\Program Files (x86)\SRIM" --output-dir outputs
```

Change `--srim-dir` to match your SRIM installation. The script copies SRIM into a temporary folder with an ASCII-only path (`%TEMP%\SRIM_BATCH_RUNTIME`) and runs it from there, so the original SRIM installation is never modified. Layer thickness is given in Å and density in g/cm³. Element symbols must be listed in the `ATOMIC` table in `srim_batch_runner.py`. To use other elements, add them there with their atomic number and mass.

SRIM is software by J. F. Ziegler (http://www.srim.org). It is not included in this repository and must be installed separately.

Released under the MIT License.
