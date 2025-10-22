# -*-coding:utf-8 -*-
# pylint: disable=duplicate-code
u"""
:创建时间: 2022/10/22 3:50
:作者: 苍之幻灵
:我的主页: https://cpcgskill.com
:Github: https://github.com/cpcgskill
:QQ: 2921251087
:aboutcg: https://www.aboutcg.org/teacher/54335
:bilibili: https://space.bilibili.com/351598127
:爱发电: https://afdian.net/@Phantom_of_the_Cang

"""
from __future__ import unicode_literals, print_function, division

# pylint: enable=duplicate-code
import os, re, logging, json, csv, hashlib, shutil
from datetime import datetime

try:
    from PyQt6 import QtCore
    from PyQt6.QtWidgets import *
    from PyQt6.QtCore import *
    from PyQt6.QtGui import *
    gui_runtime = 'PyQt6'
except ImportError:
    try:
        from PySide6 import QtCore
        from PySide6.QtGui import *
        from PySide6.QtCore import *
        from PySide6.QtWidgets import *
        gui_runtime = 'PySide6'
    except ImportError:
        try:
            from PyQt5 import QtCore
            from PyQt5.QtWidgets import *
            from PyQt5.QtCore import *
            from PyQt5.QtGui import *
            gui_runtime = 'PyQt5'
        except ImportError:
            from PySide2 import QtCore
            from PySide2.QtGui import *
            from PySide2.QtCore import *
            from PySide2.QtWidgets import *
            gui_runtime = 'PySide2'

import cpform.docker as docker

# 所有功能内置，无外部依赖 batch_cleanup_maya_assets_gui

LOG = logging.getLogger("mss_scan_gui")
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

# 兼容不同 Qt 绑定的信号类型
try:
    SignalType = QtCore.Signal
except AttributeError:
    SignalType = getattr(QtCore, 'pyqtSignal', None)

IOC_TEXT_PATTERNS = [
    re.compile(r'\bcreateNode\s+script[^"\n]*"maya_secure_system_scriptNode"', re.IGNORECASE),
    re.compile(r'\.after"\s+-type\s+"string"\s+"[A-Za-z0-9+/=\s]{200,}"'),
    re.compile(r'\bcreateNode\s+network\s+-n\s+"codeExtractor"', re.IGNORECASE),
    re.compile(r'\bcreateNode\s+network\s+-n\s+"codeChunk\d+"', re.IGNORECASE),
    re.compile(r'\baddAttr\s+-ln\s+"chunkCount"', re.IGNORECASE),
    re.compile(r'\bimport\s+maya_secure_system\b'),
    re.compile(r'maya_secure_system\.MayaSecureSystem\(\)\.startup\(\)'),
]

IOC_BYTES_SUBSTRINGS = [
    b"maya_secure_system_scriptNode",
    b"codeExtractor",
    b"codeChunk",
    b"chunkCount",
    b"maya_secure_system",
]


_NODE_START_RX = re.compile(r'^\s*createNode\s+(?P<type>\w+)\s+-n\s+"(?P<name>[^"]+)"')
_STARTUP_CALL_RX = re.compile(r'maya_secure_system\s*\.\s*MayaSecureSystem\s*\(\s*\)\s*\.\s*startup\s*\(\s*\)')
_IMPORT_RX = re.compile(r'\bimport\s+maya_secure_system\b')
_CHUNKCOUNT_RX = re.compile(r'\baddAttr\s+-ln\s+"chunkCount"\b', re.IGNORECASE)


def _should_remove_node(node_type, node_name):
    try:
        if node_type.lower() == 'script' and node_name == 'maya_secure_system_scriptNode':
            return True
        if node_type.lower() == 'network':
            if node_name == 'codeExtractor':
                return True
            if node_name.startswith('codeChunk') and re.match(r'^codeChunk\d+$', node_name):
                return True
    except Exception:
        pass
    return False


def _unique_backup_path(path):
    base = path + '.bak'
    if not os.path.exists(base):
        return base
    idx = 1
    while True:
        cand = "{}{}".format(base, idx)
        if not os.path.exists(cand):
            return cand
        idx += 1


def clean_ma_ascii(path, apply_changes=False, backup=True):
    """
    内置 .ma 清理器：移除 maya_secure_system 相关节点与语句。

    参数:
      - path: .ma 文件路径
      - apply_changes: 是否写回修改
      - backup: 写回前是否创建 .bak 备份

    返回:
      dict: {
        'backup': str|None,
        'removed_blocks': int,
        'removed_lines': int,
        'error': str|None,
      }
    """
    result = {
        'backup': None,
        'removed_blocks': 0,
        'removed_lines': 0,
        'error': None,
    }
    try:
        if not os.path.isfile(path):
            result['error'] = 'file_not_found'
            return result
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
        n = len(lines)
        remove_ranges = []
        removed_names = set()
        i = 0
        while i < n:
            m = _NODE_START_RX.match(lines[i])
            if m:
                node_type = m.group('type')
                node_name = m.group('name')
                j = i + 1
                while j < n and not _NODE_START_RX.match(lines[j]):
                    j += 1
                if _should_remove_node(node_type, node_name):
                    remove_ranges.append((i, j))
                    removed_names.add(node_name)
                i = j
                continue
            i += 1
        to_delete = [False] * n
        for a, b in remove_ranges:
            for k in range(a, min(b, n)):
                to_delete[k] = True
        removed_blocks = len(remove_ranges)
        removed_lines = 0
        out_lines = []
        for idx, line in enumerate(lines):
            if to_delete[idx]:
                continue
            if _IMPORT_RX.search(line) or _STARTUP_CALL_RX.search(line):
                removed_lines += 1
                continue
            if _CHUNKCOUNT_RX.search(line):
                removed_lines += 1
                continue
            if removed_names:
                lowered = line
                hit = False
                for name in removed_names:
                    if name in lowered:
                        hit = True
                        break
                if hit and (line.strip().startswith(('connectAttr', 'disconnectAttr', 'select', 'lockNode', 'rename', 'delete'))):
                    removed_lines += 1
                    continue
            out_lines.append(line)
        changed = removed_blocks > 0 or removed_lines > 0
        if changed and apply_changes:
            if backup:
                try:
                    bak = _unique_backup_path(path)
                    shutil.copy2(path, bak)
                    result['backup'] = bak
                except Exception as be:
                    LOG.warning('备份失败 %s: %s', path, be)
            with open(path, 'w', encoding='utf-8', errors='ignore') as f:
                f.writelines(out_lines)
        result['removed_blocks'] = removed_blocks
        result['removed_lines'] = removed_lines
        return result
    except Exception as e:
        result['error'] = str(e)
        return result


def sha256sum(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def scan_ma_ascii(path, max_read_mb=50):
    res = {"path": path, "type": "ma", "size": os.path.getsize(path), "sha256": None, "hits": [], "score": 0}
    try:
        size_mb = max(1, int((res["size"] + 1024 * 1024 - 1) / (1024 * 1024)))
        if size_mb > max_read_mb:
            LOG.warning("Skipping %s (size %d MB > limit %d MB)", path, size_mb, max_read_mb)
            return res
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            data = f.read()
        for rx in IOC_TEXT_PATTERNS:
            if rx.search(data):
                res["hits"].append(rx.pattern)
        res["score"] = len(res["hits"])
        res["sha256"] = sha256sum(path)
    except Exception as e:
        LOG.warning("Failed to scan %s: %s", path, e)
    return res


def scan_mb_binary(path, sample_bytes=2 * 1024 * 1024):
    res = {"path": path, "type": "mb", "size": os.path.getsize(path), "sha256": None, "hits": [], "score": 0}
    try:
        sz = res["size"]
        with open(path, "rb") as f:
            head = f.read(sample_bytes)
            tail = b""
            if sz > sample_bytes:
                f.seek(max(0, sz - sample_bytes))
                tail = f.read(sample_bytes)
        data = head + tail
        for sub in IOC_BYTES_SUBSTRINGS:
            if sub in data:
                res["hits"].append(sub.decode("latin-1", "ignore"))
        res["score"] = len(res["hits"])
        res["sha256"] = sha256sum(path)
    except Exception as e:
        LOG.warning("Failed to scan %s: %s", path, e)
    return res


def walk_and_scan(roots, exts=(".ma", ".mb"), max_read_mb=50, progress_cb=None, stop_flag=None):
    if stop_flag is None:
        stop_flag = [False]
    results = []
    total_files = 0
    for r in roots:
        for dirpath, dirnames, filenames in os.walk(r):
            for fn in filenames:
                if fn.lower().endswith(exts):
                    total_files += 1
    scanned = 0
    for r in roots:
        for dirpath, dirnames, filenames in os.walk(r):
            for fn in filenames:
                if stop_flag[0]:
                    return results
                if not fn.lower().endswith(exts):
                    continue
                path = os.path.join(dirpath, fn)
                try:
                    if fn.lower().endswith(".ma"):
                        results.append(scan_ma_ascii(path, max_read_mb=max_read_mb))
                    else:
                        results.append(scan_mb_binary(path))
                except Exception as e:
                    LOG.warning("Error scanning %s: %s", path, e)
                scanned += 1
                if progress_cb is not None and total_files > 0:
                    progress_cb(int(scanned * 100.0 / total_files), path)
    return results


def write_reports(results, out_prefix="scan_report"):
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = "{}_{}.json".format(out_prefix, ts)
    csv_path = "{}_{}.csv".format(out_prefix, ts)
    try:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        LOG.warning("JSON report written: %s", json_path)
    except Exception as e:
        LOG.warning("Failed writing JSON: %s", e)
    try:
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["path", "type", "size", "sha256", "score", "hits"])
            for r in results:
                w.writerow([r.get("path"), r.get("type"), r.get("size"), r.get("sha256"), r.get("score"),
                            "; ".join(r.get("hits", []))])
        LOG.warning("CSV report written: %s", csv_path)
    except Exception as e:
        LOG.warning("Failed writing CSV: %s", e)
    return json_path, csv_path


def write_cleanup_report(results, out_prefix="cleanup_report"):
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = "{}_{}.json".format(out_prefix, ts)
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    LOG.warning("Cleanup report written: %s", json_path)
    return json_path


class CleanWorker(QThread):
    if SignalType:
        progress = SignalType(int, str)
        finished = SignalType(list)
    else:
        progress = None
        finished = None

    def __init__(self, targets, apply_changes, backup):
        super(CleanWorker, self).__init__()
        self.targets = [p for p in targets if p.lower().endswith('.ma')]
        self.apply_changes = apply_changes
        self.backup = backup
        self._stop = False
        self.results = []

    def run(self):
        out = []
        total = len(self.targets)
        for idx, p in enumerate(self.targets):
            if self._stop:
                break
            try:
                res = clean_ma_ascii(p, apply_changes=self.apply_changes, backup=self.backup)
                meta = {
                    "path": p,
                    "action": "cleaned" if (
                                res.get("removed_blocks", 0) or res.get("removed_lines", 0)) else "unchanged",
                    "apply": self.apply_changes,
                    "backup": res.get("backup"),
                    "removed_blocks": res.get("removed_blocks"),
                    "removed_lines": res.get("removed_lines"),
                    "error": res.get("error"),
                }
                out.append(meta)
            except Exception as e:
                out.append({"path": p, "action": "error", "error": str(e)})
            if self.progress and total:
                self.progress.emit(int((idx + 1) * 100.0 / total), p)
        self.results = out
        if self.finished:
            self.finished.emit(out)

    def stop(self):
        self._stop = True


class ScanWorker(QThread):
    if SignalType:
        progress = SignalType(int, str)
        finished = SignalType(list)
    else:
        progress = None
        finished = None

    def __init__(self, roots, max_ma_mb, only_positive):
        super(ScanWorker, self).__init__()
        self.roots = roots
        self.max_ma_mb = max_ma_mb
        self.only_positive = only_positive
        self._stop = False
        self.results = []

    def run(self):
        def cb(pct, path):
            if self.progress:
                self.progress.emit(pct, path)

        stop_flag = [False]
        self.results = walk_and_scan(self.roots, max_read_mb=self.max_ma_mb, progress_cb=cb, stop_flag=stop_flag)
        if self.only_positive:
            self.results = [r for r in self.results if r.get("score", 0) > 0]
        if self.finished:
            self.finished.emit(self.results)

    def stop(self):
        self._stop = True


class ScanWidget(QDialog):
    def __init__(self, parent=None):
        super(ScanWidget, self).__init__(parent)

        self.dir_edit = QLineEdit()
        self.add_btn = QPushButton("添加目录")
        self.dir_list = QListWidget()
        self.del_btn = QPushButton("移除所选")

        self.max_mb_spin = QSpinBox()
        self.max_mb_spin.setRange(1, 1024)
        self.max_mb_spin.setValue(50)
        self.only_pos_chk = QCheckBox("仅输出命中文件")
        self.clean_only_pos_chk = QCheckBox("仅清理命中文件")
        self.clean_only_pos_chk.setChecked(True)
        self.apply_chk = QCheckBox("实际修改（取消=演练）")
        self.apply_chk.setChecked(False)
        self.backup_chk = QCheckBox("写入前备份 .bak")
        self.backup_chk.setChecked(True)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)

        self.run_btn = QPushButton("开始扫描")
        self.stop_btn = QPushButton("停止")
        self.export_btn = QPushButton("导出扫描报告")
        self.clean_btn = QPushButton("开始清理 .ma")
        self.export_clean_btn = QPushButton("导出清理报告")

        self.log_edit = QPlainTextEdit()
        self.log_edit.setReadOnly(True)

        form = QGridLayout()
        form.addWidget(QLabel("根目录（可多选）："), 0, 0, 1, 3)
        form.addWidget(self.dir_edit, 1, 0, 1, 2)
        form.addWidget(self.add_btn, 1, 2, 1, 1)
        form.addWidget(self.dir_list, 2, 0, 1, 2)
        form.addWidget(self.del_btn, 2, 2, 1, 1)

        form.addWidget(QLabel(".ma读取上限(MB)："), 3, 0, 1, 1)
        form.addWidget(self.max_mb_spin, 3, 1, 1, 1)
        form.addWidget(self.only_pos_chk, 3, 2, 1, 1)

        form.addWidget(self.clean_only_pos_chk, 4, 0, 1, 1)
        form.addWidget(self.apply_chk, 4, 1, 1, 1)
        form.addWidget(self.backup_chk, 4, 2, 1, 1)

        form.addWidget(self.progress, 5, 0, 1, 3)

        form.addWidget(self.run_btn, 6, 0, 1, 1)
        form.addWidget(self.stop_btn, 6, 1, 1, 1)
        form.addWidget(self.export_btn, 6, 2, 1, 1)
        form.addWidget(self.clean_btn, 7, 0, 1, 1)
        form.addWidget(self.export_clean_btn, 7, 1, 1, 1)

        form.addWidget(QLabel("日志 / 输出："), 8, 0, 1, 3)
        form.addWidget(self.log_edit, 9, 0, 1, 3)
        self.setLayout(form)

        self.add_btn.clicked.connect(self.add_dir)
        self.del_btn.clicked.connect(self.del_dir)
        self.run_btn.clicked.connect(self.start_scan)
        self.stop_btn.clicked.connect(self.stop_scan)
        self.export_btn.clicked.connect(self.export_report)
        self.clean_btn.clicked.connect(self.start_clean)
        self.export_clean_btn.clicked.connect(self.export_clean_report)

        self._worker = None
        self._results = []
        self._clean_worker = None
        self._clean_results = []

    def add_dir(self):
        dlg = QFileDialog(self, "选择目录")
        dlg.setFileMode(QFileDialog.Directory)
        if dlg.exec_():
            for p in dlg.selectedFiles():
                if os.path.isdir(p):
                    self.dir_list.addItem(p)

    def del_dir(self):
        for item in self.dir_list.selectedItems():
            self.dir_list.takeItem(self.dir_list.row(item))

    def append_log(self, msg):
        cur = self.log_edit.toPlainText()
        cur += msg + "\n"
        self.log_edit.setPlainText(cur)
        self.log_edit.verticalScrollBar().setValue(self.log_edit.verticalScrollBar().maximum())

    def start_scan(self):
        roots = [self.dir_list.item(i).text() for i in range(self.dir_list.count())]
        if not roots:
            self.append_log("请选择至少一个目录。")
            return
        self.progress.setValue(0)
        self.append_log("开始扫描：{} 个根目录".format(len(roots)))
        self._worker = ScanWorker(roots, self.max_mb_spin.value(), self.only_pos_chk.isChecked())
        if self._worker.progress:
            self._worker.progress.connect(self.on_progress)
        if self._worker.finished:
            self._worker.finished.connect(self.on_finished)
        self._worker.start()

    def stop_scan(self):
        if self._worker:
            try:
                self._worker.stop()
            except Exception:
                pass
        self.append_log("停止请求已发送。")

    def on_progress(self, pct, path):
        self.progress.setValue(pct)
        self.append_log("扫描进度 {}% ：{}".format(pct, path))

    def on_finished(self, results):
        self._results = results
        positives = sum(1 for r in results if r.get("score", 0) > 0)
        self.append_log("扫描完成。总文件：{}，命中：{}".format(len(results), positives))
        self.progress.setValue(100)

    def export_report(self):
        if not self._results:
            self.append_log("暂无结果可导出。请先扫描。")
            return
        json_path, csv_path = write_reports(self._results)
        self.append_log("报告已导出：\n - {}\n - {}".format(json_path, csv_path))

    def start_clean(self):
        roots = [self.dir_list.item(i).text() for i in range(self.dir_list.count())]
        if not roots:
            self.append_log("请选择至少一个目录。")
            return
        targets = []
        if self._results and self.clean_only_pos_chk.isChecked():
            for r in self._results:
                if r.get('type') == 'ma' and r.get('score', 0) > 0:
                    targets.append(r.get('path'))
        else:
            for r in roots:
                for dirpath, dirnames, filenames in os.walk(r):
                    for fn in filenames:
                        if fn.lower().endswith('.ma'):
                            targets.append(os.path.join(dirpath, fn))
        if not targets:
            self.append_log("没有可清理的 .ma 文件。")
            return
        self.append_log("开始清理 .ma：{} 个文件".format(len(targets)))
        self.progress.setValue(0)
        self._clean_worker = CleanWorker(targets, self.apply_chk.isChecked(), self.backup_chk.isChecked())
        if self._clean_worker.progress:
            self._clean_worker.progress.connect(self.on_clean_progress)
        if self._clean_worker.finished:
            self._clean_worker.finished.connect(self.on_clean_finished)
        self._clean_worker.start()

    def on_clean_progress(self, pct, path):
        self.progress.setValue(pct)
        self.append_log("清理进度 {}% ：{}".format(pct, path))

    def on_clean_finished(self, results):
        self._clean_results = results
        cleaned = sum(1 for r in results if r.get("action") == "cleaned")
        self.append_log("清理完成。实际修改：{} 个文件".format(cleaned))
        self.progress.setValue(100)

    def export_clean_report(self):
        if not self._clean_results:
            self.append_log("暂无清理结果可导出。")
            return
        try:
            path = write_cleanup_report(self._clean_results)
        except Exception as e:
            self.append_log("写入清理报告失败：{}".format(e))
            return
        self.append_log("清理报告已导出：{}".format(path))


def show():
    docker.default_docker(
        form=ScanWidget(),
        name='VirusKiller_251022_scan_maya_assets_ioc_gui',
        title='VirusKiller 场景批量清理工具',
    )


if __name__ == '__main__':
    show()
